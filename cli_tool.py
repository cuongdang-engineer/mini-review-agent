import shlex
import subprocess
import sys
from pathlib import Path

from tools import run_tool

CLI_PATH = Path(__file__).parent / "review_cli.py"
CLI_TIMEOUT_SECONDS = 90
CLI_TOOL_DEFINITIONS = [
    {
        "name": "run_review_cli",
        "description": (
            "Run the review_cli program, which reads GitHub pull requests and files of the current repository. "
            "Pass only the arguments. Pass --help to see the commands, or '<command> --help' for one command."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "arguments": {"type": "string", "description": "Command line arguments, for example --help"},
            },
            "required": ["arguments"],
        },
    },
]


def run_review_cli(arguments):
    result = subprocess.run(
        [sys.executable, str(CLI_PATH), *shlex.split(arguments)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=CLI_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result.stdout


def run_cli_tool(tool_use):
    return run_tool(tool_use, {"run_review_cli": run_review_cli})
