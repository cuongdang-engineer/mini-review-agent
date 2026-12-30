from pathlib import Path

GUIDELINES_PATH = Path(__file__).parent / "guidelines.md"
ROLE_PROMPT = """You review GitHub pull requests.
Use the tools to read the pull request before you judge it. Follow these guidelines."""
REVIEW_PROMPT = "Review pull request {pr}."
REVIEW_AND_POST_PROMPT = (
    "Review pull request {pr}. When the review is finished, post it as one comment on the pull request."
)


def build_system_prompt():
    guidelines = GUIDELINES_PATH.read_text(encoding="utf-8")
    return f"{ROLE_PROMPT}\n\n{guidelines}"
