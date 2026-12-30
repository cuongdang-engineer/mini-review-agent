import sys

from llm import call_llm
from tools import READ_ONLY_TOOL_DEFINITIONS, run_tool

MAX_TURNS = 20


class AgentError(Exception):
    pass


def extract_text(content):
    return "\n".join(block["text"] for block in content if block["type"] == "text")


def count_input_tokens(usage):
    return usage["input_tokens"] + usage.get("cache_read_input_tokens", 0)


def run_agent(system, user_prompt, tool_definitions=READ_ONLY_TOOL_DEFINITIONS, run_tool=run_tool):
    messages = [{"role": "user", "content": user_prompt}]
    total_input_tokens = 0
    total_output_tokens = 0

    for turn in range(1, MAX_TURNS + 1):
        response = call_llm(system, messages, tool_definitions)
        content = response["content"]
        stop_reason = response["stop_reason"]

        usage = response["usage"]
        input_tokens = count_input_tokens(usage)
        output_tokens = usage["output_tokens"]
        total_input_tokens += input_tokens
        total_output_tokens += output_tokens
        print(
            f"turn {turn}: in {input_tokens}, out {output_tokens}"
            f" | total: in {total_input_tokens}, out {total_output_tokens}",
            file=sys.stderr,
        )

        messages.append({"role": "assistant", "content": content})

        if stop_reason == "max_tokens":
            raise AgentError(f"review was cut off by max_tokens, partial text: {extract_text(content)}")

        if stop_reason != "tool_use":
            return extract_text(content)

        tool_results = [run_tool(block) for block in content if block["type"] == "tool_use"]
        messages.append({"role": "user", "content": tool_results})

    raise AgentError(f"no final answer after {MAX_TURNS} turns")
