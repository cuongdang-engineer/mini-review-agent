import argparse
import sys
from pathlib import Path

from agent import run_agent
from mcp_client import McpClient
from prompts import REVIEW_AND_POST_PROMPT, build_system_prompt
from tools import TOOL_DEFINITIONS, run_tool

MCP_SERVER_COMMAND = [sys.executable, str(Path(__file__).parent / "mcp_server.py")]
HOST_TOOL_DEFINITIONS = [tool for tool in TOOL_DEFINITIONS if tool["name"] == "post_comment"]


def main():
    parser = argparse.ArgumentParser(description="Review a GitHub pull request with tools from an MCP server")
    parser.add_argument("pr", type=int, help="pull request number")
    arguments = parser.parse_args()

    with McpClient(MCP_SERVER_COMMAND) as mcp_client:
        def run_tool_where_it_lives(tool_use):
            if tool_use["name"] == "post_comment":
                return run_tool(tool_use)
            return mcp_client.run_tool(tool_use)

        tool_definitions = mcp_client.list_tool_definitions() + HOST_TOOL_DEFINITIONS
        user_prompt = REVIEW_AND_POST_PROMPT.format(pr=arguments.pr)
        print(run_agent(build_system_prompt(), user_prompt, tool_definitions, run_tool_where_it_lives))


if __name__ == "__main__":
    main()
