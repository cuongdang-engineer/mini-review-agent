import argparse
import csv
import json
import os
from pathlib import Path
from urllib.parse import quote

from agent import AgentError, run_agent
from llm import DEFAULT_MODEL, LlmError
from permissions import require_safe_path
from prompts import REVIEW_PROMPT, build_system_prompt
from tools import READ_ONLY_TOOL_DEFINITIONS, run_gh, run_tool, select_lines
from tracing import read_trace

EVALS_FOLDER = Path(__file__).parent / "evals"
CASES_FOLDER = EVALS_FOLDER / "cases"
RESULTS_FOLDER = EVALS_FOLDER / "results"
GRADE_COLUMNS = ["case", "run", "expected", "caught", "wrong_comments", "input_tokens", "output_tokens"]


def load_cases():
    cases = []
    for case_file in sorted(CASES_FOLDER.glob("*/case.json")):
        case = json.loads(case_file.read_text(encoding="utf-8"))
        case["name"] = case_file.parent.name
        case["diff"] = (case_file.parent / "pr.diff").read_text(encoding="utf-8")
        cases.append(case)
    return cases


def build_case_tools(case):
    def get_pr_diff(pr):
        return case["diff"]

    def read_file(path, start_line=1, end_line=None):
        safe_path = quote(str(require_safe_path(path)))
        endpoint = f"repos/{case['repo']}/contents/{safe_path}?ref={case['head_sha']}"
        text = run_gh(["api", endpoint, "-H", "Accept: application/vnd.github.raw+json"])
        return select_lines(text, start_line, end_line)

    return {"get_pr_diff": get_pr_diff, "read_file": read_file}


def review_case(case, trace_file):
    case_tools = build_case_tools(case)
    trace_file.unlink(missing_ok=True)
    try:
        return run_agent(
            build_system_prompt(),
            REVIEW_PROMPT.format(pr=case["pr"]),
            READ_ONLY_TOOL_DEFINITIONS,
            lambda tool_use: run_tool(tool_use, case_tools),
            trace_file,
        )
    except (AgentError, LlmError) as error:
        return f"RUN FAILED: {error}"


def build_grading_sheet(case, run, review):
    expected = "\n".join(f"- [ ] {problem}" for problem in case["expected"]) or "- None. This is a good PR."
    return (
        f"# {case['name']}, run {run}\n\n{case['url']}\n\n"
        f"## Expected problems\n\n{expected}\n\n## Review\n\n{review}\n"
    )


def read_grades(grades_file):
    if not grades_file.exists():
        return []
    with grades_file.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def append_grade(grades_file, grade):
    is_new_file = not grades_file.exists()
    with grades_file.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, GRADE_COLUMNS)
        if is_new_file:
            writer.writeheader()
        writer.writerow(grade)


def run_evals(version, runs):
    version_folder = RESULTS_FOLDER / version
    version_folder.mkdir(parents=True, exist_ok=True)
    prompt_file = version_folder / "prompt.txt"
    prompt = f"model: {os.environ.get('MODEL', DEFAULT_MODEL)}\n\n{build_system_prompt()}"
    if prompt_file.exists() and prompt_file.read_text(encoding="utf-8") != prompt:
        raise SystemExit(f"The prompt or model changed since version '{version}' started. Use a new version name.")
    prompt_file.write_text(prompt, encoding="utf-8")

    grades_file = version_folder / "grades.csv"
    finished = {(grade["case"], int(grade["run"])) for grade in read_grades(grades_file)}
    for run in range(1, runs + 1):
        for case in load_cases():
            if (case["name"], run) in finished:
                continue
            print(f"{version}: run {run}, {case['name']}", flush=True)
            sheet_file = version_folder / f"{case['name']}-{run}.md"
            trace_file = sheet_file.with_suffix(".jsonl")
            review = review_case(case, trace_file)
            sheet_file.write_text(build_grading_sheet(case, run, review), encoding="utf-8")

            trace = read_trace(trace_file) if trace_file.exists() else []
            append_grade(grades_file, {
                "case": case["name"],
                "run": run,
                "expected": len(case["expected"]),
                "input_tokens": sum(turn["input_tokens"] for turn in trace),
                "output_tokens": sum(turn["output_tokens"] for turn in trace),
            })


def print_score(label, grades):
    caught = sum(int(grade["caught"]) for grade in grades)
    expected = sum(int(grade["expected"]) for grade in grades)
    wrong_comments = sum(int(grade["wrong_comments"]) for grade in grades)
    tokens = sum(int(grade["input_tokens"]) + int(grade["output_tokens"]) for grade in grades)
    print(
        f"{label:<8} caught {caught}/{expected} ({caught / expected:.0%})"
        f"   wrong comments {wrong_comments}   tokens per PR {tokens / len(grades):.0f}"
    )


def score_version(version):
    grades = read_grades(RESULTS_FOLDER / version / "grades.csv")
    ungraded = [grade for grade in grades if not grade["caught"] or not grade["wrong_comments"]]
    if not grades or ungraded:
        raise SystemExit(f"{version}: {len(ungraded)} of {len(grades)} reviews still need a grade in grades.csv")

    print(f"=== {version} ===")
    for run in sorted({int(grade["run"]) for grade in grades}):
        print_score(f"run {run}", [grade for grade in grades if int(grade["run"]) == run])
    print_score("all", grades)


def main():
    parser = argparse.ArgumentParser(description="Measure the review agent on a fixed set of pull requests")
    commands = parser.add_subparsers(dest="command", required=True)
    run_command = commands.add_parser("run", help="review every case and write the grading sheets")
    run_command.add_argument("version", help="name of this prompt version, for example baseline")
    run_command.add_argument("--runs", type=int, default=3)
    score_command = commands.add_parser("score", help="print the scores after grades.csv is filled in")
    score_command.add_argument("versions", nargs="+")
    arguments = parser.parse_args()

    if arguments.command == "run":
        run_evals(arguments.version, arguments.runs)
    else:
        for version in arguments.versions:
            score_version(version)


if __name__ == "__main__":
    main()
