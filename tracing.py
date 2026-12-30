import json
from datetime import datetime
from pathlib import Path

TRACES_FOLDER = Path(__file__).parent / "traces"


def create_trace_file():
    TRACES_FOLDER.mkdir(exist_ok=True)
    return TRACES_FOLDER / f"{datetime.now():%Y%m%d-%H%M%S-%f}.jsonl"


def describe_tool_call(tool_use, tool_result):
    return {
        "name": tool_use["name"],
        "input": tool_use["input"],
        "output_chars": len(tool_result["content"]),
        "is_error": tool_result.get("is_error", False),
    }


def write_trace_line(trace_file, trace_line):
    with trace_file.open("a", encoding="utf-8") as file:
        file.write(json.dumps(trace_line, ensure_ascii=False) + "\n")


def read_trace(trace_file):
    return [json.loads(line) for line in trace_file.read_text(encoding="utf-8").split("\n") if line]
