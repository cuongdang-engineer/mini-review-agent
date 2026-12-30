import argparse

from agent import run_agent
from prompts import REVIEW_AND_POST_PROMPT, build_system_prompt
from tools import TOOL_DEFINITIONS


def main():
    parser = argparse.ArgumentParser(description="Review a GitHub pull request and offer to post the review")
    parser.add_argument("pr", type=int, help="pull request number")
    arguments = parser.parse_args()

    review = run_agent(build_system_prompt(), REVIEW_AND_POST_PROMPT.format(pr=arguments.pr), TOOL_DEFINITIONS)
    print(review)


if __name__ == "__main__":
    main()
