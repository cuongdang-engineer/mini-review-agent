import re
import subprocess
import sys

from permissions import NotAllowedError, ask_to_post, resolve_repo_path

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
    {
        "name": "post_comment",
        "description": (
            "Post one comment on a GitHub pull request. The user sees the text and must approve it first. "
            "Call this only when you are asked to post the review, and only once, with the finished review."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pr": {"type": "integer", "description": "Pull request number"},
                "body": {"type": "string", "description": "Full text of the comment, in Markdown"},
            },
            "required": ["pr", "body"],
        },
    },
]
READ_ONLY_TOOL_DEFINITIONS = [tool for tool in TOOL_DEFINITIONS if tool["name"] != "post_comment"]


def run_gh(arguments, input_text=""):
    result = subprocess.run(
        ["gh", *arguments],
        input=input_text,
        capture_output=True,
        text=True,
        timeout=GH_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result.stdout


def require_pr_number(pr):
    if type(pr) is not int or pr < 1:
        raise ValueError("pr must be a positive whole number")


def get_pr_diff(pr):
    require_pr_number(pr)
    return run_gh(["pr", "diff", str(pr)])


def select_lines(text, start_line=1, end_line=None):
    lines = text.splitlines(keepends=True)
    last_line = max(len(lines), 1)
    if not 1 <= start_line <= last_line:
        raise ValueError(f"start_line must be between 1 and {last_line}")
    return "".join(lines[start_line - 1:end_line])


def read_file(path, start_line=1, end_line=None):
    text = resolve_repo_path(path).read_text(encoding="utf-8")
    return select_lines(text, start_line, end_line)


def post_comment(pr, body):
    require_pr_number(pr)
    if not ask_to_post(pr, body):
        print("Not posted.", file=sys.stderr)
        raise NotAllowedError("the user refused to post this comment, do not try again")
    comment_url = run_gh(["pr", "comment", str(pr), "--body-file", "-"], input_text=body)
    print(f"Posted: {comment_url}", file=sys.stderr)
    return comment_url


TOOL_FUNCTIONS = {
    "get_pr_diff": get_pr_diff,
    "read_file": read_file,
    "post_comment": post_comment,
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


def run_tool(tool_use, tool_functions=TOOL_FUNCTIONS):
    tool_result = {"type": "tool_result", "tool_use_id": tool_use["id"]}
    try:
        tool_function = tool_functions[tool_use["name"]]
        tool_output = tool_function(**tool_use["input"])
        tool_result["content"] = truncate_output(tool_output)
    except Exception as error:
        tool_result["content"] = f"{type(error).__name__}: {error}"
        tool_result["is_error"] = True
    return tool_result
