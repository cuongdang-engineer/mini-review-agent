import argparse

from agent import run_agent

SYSTEM_PROMPT = """You review GitHub pull requests.

Use the tools to read the pull request before you judge it. Report only real problems in the changed code.

For each problem, give:
- file and line
- severity: must-fix, should-fix or nit
- problem
- reason
- suggested fix

If you find no problems, say so clearly."""


def main():
    parser = argparse.ArgumentParser(description="Review a GitHub pull request")
    parser.add_argument("pr", type=int, help="pull request number")
    arguments = parser.parse_args()

    review = run_agent(SYSTEM_PROMPT, f"Review pull request {arguments.pr}.")
    print(review)


if __name__ == "__main__":
    main()
