from llm import call_llm
from tools import TOOL_DEFINITIONS, run_tool

MAX_TURNS = 20


class AgentError(Exception):
    pass


def extract_text(content):
    return "\n".join(block["text"] for block in content if block["type"] == "text")


def run_agent(system, user_prompt):
    messages = [{"role": "user", "content": user_prompt}]

    for _ in range(MAX_TURNS):
        response = call_llm(system, messages, TOOL_DEFINITIONS)
        content = response["content"]
        stop_reason = response["stop_reason"]

        messages.append({"role": "assistant", "content": content})

        if stop_reason == "max_tokens":
            raise AgentError(f"review was cut off by max_tokens, partial text: {extract_text(content)}")

        if stop_reason != "tool_use":
            return extract_text(content)

        tool_results = [run_tool(block) for block in content if block["type"] == "tool_use"]
        messages.append({"role": "user", "content": tool_results})

    raise AgentError(f"no final answer after {MAX_TURNS} turns")
