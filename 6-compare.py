import argparse
import json
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agent import AgentError, run_agent
from cli_tool import CLI_TOOL_DEFINITIONS, run_cli_tool
from mcp_client import McpClient
from prompts import REVIEW_PROMPT, build_system_prompt
from tools import READ_ONLY_TOOL_DEFINITIONS, run_tool
from tracing import create_trace_file, read_trace

PROJECT_FOLDER = Path(__file__).parent
MCP_SERVER_COMMAND = [sys.executable, str(PROJECT_FOLDER / "mcp_server.py")]
CASE_FILES = sorted((PROJECT_FOLDER / "evals" / "cases").glob("*/case.json"))
TIMED_CALLS = 20
READ_FILE_CALL = {"type": "tool_use", "id": "call_1", "name": "read_file", "input": {"path": "README.md", "end_line": 5}}
READ_CLI_CALL = {
    "type": "tool_use",
    "id": "call_1",
    "name": "run_review_cli",
    "input": {"arguments": "read README.md --end-line 5"},
}


def measure_milliseconds(action):
    started_at = time.perf_counter()
    action()
    return (time.perf_counter() - started_at) * 1000


def compare_call_time():
    print(f"=== Time of one small read, median of {TIMED_CALLS} calls ===")
    local_times = [measure_milliseconds(lambda: run_tool(READ_FILE_CALL)) for _ in range(TIMED_CALLS)]
    cli_times = [measure_milliseconds(lambda: run_cli_tool(READ_CLI_CALL)) for _ in range(TIMED_CALLS)]

    started_at = time.perf_counter()
    with McpClient(MCP_SERVER_COMMAND) as mcp_client:
        mcp_client.list_tool_definitions()
        start_time = (time.perf_counter() - started_at) * 1000
        mcp_times = [measure_milliseconds(lambda: mcp_client.run_tool(READ_FILE_CALL)) for _ in range(TIMED_CALLS)]

    print(f"local  {statistics.median(local_times):7.2f} ms")
    print(f"cli    {statistics.median(cli_times):7.2f} ms")
    print(f"mcp    {statistics.median(mcp_times):7.2f} ms, plus {start_time:.0f} ms once to start the server")


def case_looks_the_same(case_file):
    case = json.loads(case_file.read_text(encoding="utf-8"))
    environment = {**os.environ, "GH_REPO": case["repo"]}
    diff_call = {"type": "tool_use", "id": "call_1", "name": "get_pr_diff", "input": {"pr": case["pr"]}}
    with McpClient(MCP_SERVER_COMMAND, environment) as mcp_client:
        mcp_result = mcp_client.run_tool(diff_call)

    stored_diff = (case_file.parent / "pr.diff").read_text(encoding="utf-8")
    local_result = run_tool(diff_call, {"get_pr_diff": lambda pr: stored_diff})
    return mcp_result == local_result


def compare_eval_set():
    print("\n=== Does the model see the same thing through MCP as through local tools? ===")
    with McpClient(MCP_SERVER_COMMAND) as mcp_client:
        same_definitions = mcp_client.list_tool_definitions() == READ_ONLY_TOOL_DEFINITIONS
    print(f"tool definitions identical: {same_definitions}")

    with ThreadPoolExecutor(max_workers=5) as executor:
        same_results = list(executor.map(case_looks_the_same, CASE_FILES))
    print(f"eval pull requests with an identical tool result: {sum(same_results)} of {len(same_results)}")


def review_and_measure(label, pr, tool_definitions, run_tool_function):
    trace_file = create_trace_file()
    outcome = "finished"
    try:
        run_agent(build_system_prompt(), REVIEW_PROMPT.format(pr=pr), tool_definitions, run_tool_function, trace_file)
    except AgentError as error:
        outcome = str(error)[:40]

    trace = read_trace(trace_file)
    tool_calls = [tool_call for turn in trace for tool_call in turn["tool_calls"]]
    failed_calls = [tool_call for tool_call in tool_calls if tool_call["is_error"]]
    total_input = sum(turn["input_tokens"] for turn in trace)
    print(
        f"{label:<6} first request {trace[0]['input_tokens']:>5} tokens, turns {len(trace)}, "
        f"tool calls {len(tool_calls)} ({len(failed_calls)} failed), total input {total_input:>6}, {outcome}"
    )
    for tool_call in tool_calls:
        print(f"         {tool_call['name']} {json.dumps(tool_call['input'])}")


def compare_reviews(pr, runs):
    print(f"\n=== The model reviews pull request {pr} ===")
    with McpClient(MCP_SERVER_COMMAND) as mcp_client:
        for _ in range(runs):
            review_and_measure("local", pr, READ_ONLY_TOOL_DEFINITIONS, run_tool)
            review_and_measure("cli", pr, CLI_TOOL_DEFINITIONS, run_cli_tool)
            review_and_measure("mcp", pr, mcp_client.list_tool_definitions(), mcp_client.run_tool)


def main():
    parser = argparse.ArgumentParser(description="Compare local tools, a CLI wrapper and an MCP server")
    parser.add_argument("--pr", type=int, help="also let the model review this pull request with each version")
    parser.add_argument("--runs", type=int, default=1)
    arguments = parser.parse_args()

    compare_call_time()
    compare_eval_set()
    if arguments.pr:
        compare_reviews(arguments.pr, arguments.runs)


if __name__ == "__main__":
    main()
