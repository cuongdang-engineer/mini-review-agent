import re
import subprocess
import sys
from pathlib import Path

GH_TIMEOUT_SECONDS = 60
MAX_OUTPUT_CHARS = 20_000
DIFF_HEADER_PATTERN = re.compile(r"^diff --git a/.+ b/(.+)$", re.MULTILINE)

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
            "Read one file in the current repository, or only a range of its lines. "
            "Call this when the diff does not show enough surrounding code to judge a change."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "File path relative to the repository root, for example src/app.py",
                },
                "start_line": {
                    "type": "integer",
                    "description": "First line to read, counting from 1. Defaults to the first line.",
                },
                "end_line": {
                    "type": "integer",
                    "description": "Last line to read, included. Defaults to the last line.",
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


def read_file(path, start_line=1, end_line=None):
    lines = Path(path).read_text(encoding="utf-8").splitlines(keepends=True)
    last_line = max(len(lines), 1)
    if not 1 <= start_line <= last_line:
        raise ValueError(f"start_line must be between 1 and {last_line}")
    return "".join(lines[start_line - 1:end_line])


TOOL_FUNCTIONS = {
    "get_pr_diff": get_pr_diff,
    "read_file": read_file,
}


def list_unseen_files(shown_text, cut_text):
    shown_files = DIFF_HEADER_PATTERN.findall(shown_text)
    unseen_files = DIFF_HEADER_PATTERN.findall(cut_text)
    if shown_files and not cut_text.startswith("diff --git "):
        unseen_files.insert(0, f"{shown_files[-1]} (only partly seen)")
    return unseen_files


def truncate_output(text):
    if len(text) <= MAX_OUTPUT_CHARS:
        return text

    cut_position = text.rfind("\n", 0, MAX_OUTPUT_CHARS) + 1 or MAX_OUTPUT_CHARS
    shown_text = text[:cut_position]
    cut_text = text[cut_position:]

    note = (
        f"\n[OUTPUT CUT: you have seen only the first {len(shown_text)} of {len(text)} characters, "
        f"up to line {len(shown_text.splitlines())} of {len(text.splitlines())}. "
        "Do not say you reviewed everything."
    )
    unseen_files = list_unseen_files(shown_text, cut_text)
    if unseen_files:
        note += " List these files under \"Not reviewed\" unless you read them with read_file:\n- "
        note += "\n- ".join(unseen_files)
    note += "]"

    print(f"Note sent to the model: {note}", file=sys.stderr)
    return f"{shown_text}{note}"


def run_tool(tool_use):
    tool_result = {"type": "tool_result", "tool_use_id": tool_use["id"]}
    try:
        tool_function = TOOL_FUNCTIONS[tool_use["name"]]
        tool_output = tool_function(**tool_use["input"])
        tool_result["content"] = truncate_output(tool_output)
    except Exception as error:
        tool_result["content"] = f"{type(error).__name__}: {error}"
        tool_result["is_error"] = True
    return tool_result
