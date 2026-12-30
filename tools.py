import subprocess
from pathlib import Path

GH_TIMEOUT_SECONDS = 60

TOOL_DEFINITIONS = [
    {
        "name": "get_pr_diff",
        "description": (
            "Get the unified diff of a GitHub pull request in the current repository. "
            "Call this first to see what the pull request changes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pr": {"type": "integer", "description": "Pull request number"},
            },
            "required": ["pr"],
        },
    },
    {
        "name": "read_file",
        "description": (
            "Read the full content of one file in the current repository. "
            "Call this when the diff does not show enough surrounding code to judge a change."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "File path relative to the repository root, for example src/app.py",
                },
            },
            "required": ["path"],
        },
    },
]


def get_pr_diff(pr):
    result = subprocess.run(
        ["gh", "pr", "diff", str(pr)],
        capture_output=True,
        text=True,
        timeout=GH_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result.stdout


def read_file(path):
    return Path(path).read_text(encoding="utf-8")


TOOL_FUNCTIONS = {
    "get_pr_diff": get_pr_diff,
    "read_file": read_file,
}


def run_tool(tool_use):
    tool_result = {"type": "tool_result", "tool_use_id": tool_use["id"]}
    try:
        tool_function = TOOL_FUNCTIONS[tool_use["name"]]
        tool_result["content"] = tool_function(**tool_use["input"])
    except Exception as error:
        tool_result["content"] = f"{type(error).__name__}: {error}"
        tool_result["is_error"] = True
    return tool_result
