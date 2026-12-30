import argparse
from pathlib import Path

from agent import run_agent

GUIDELINES_PATH = Path(__file__).parent / "guidelines.md"
ROLE_PROMPT = """You review GitHub pull requests.
Use the tools to read the pull request before you judge it. Follow these guidelines."""


def build_system_prompt():
    guidelines = GUIDELINES_PATH.read_text(encoding="utf-8")
    return f"{ROLE_PROMPT}\n\n{guidelines}"


def main():
    parser = argparse.ArgumentParser(description="Review a GitHub pull request")
    parser.add_argument("pr", type=int, help="pull request number")
    arguments = parser.parse_args()

    review = run_agent(build_system_prompt(), f"Review pull request {arguments.pr}.")
    print(review)


if __name__ == "__main__":
    main()
