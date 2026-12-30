import sys
from fnmatch import fnmatch
from pathlib import Path

GIT_FOLDER = ".git"
SECRET_NAME_PATTERNS = [
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
]


class NotAllowedError(Exception):
    pass


def is_secret_path(path):
    names = [part.lower() for part in path.parts]
    if GIT_FOLDER in names:
        return True
    return any(fnmatch(name, pattern) for name in names for pattern in SECRET_NAME_PATTERNS)


def require_safe_path(path):
    requested_path = Path(path)
    if requested_path.is_absolute() or ".." in requested_path.parts:
        raise NotAllowedError("path must be relative to the repository root, without '..'")
    if is_secret_path(requested_path):
        raise NotAllowedError("this file may hold secrets and cannot be read")
    return requested_path


def resolve_repo_path(path):
    requested_path = require_safe_path(path)
    repo_root = Path.cwd().resolve()
    real_path = (repo_root / requested_path).resolve()
    if not real_path.is_relative_to(repo_root):
        raise NotAllowedError("path leads outside the repository")

    if is_secret_path(real_path.relative_to(repo_root)):
        raise NotAllowedError("this file may hold secrets and cannot be read")

    return real_path


def show_hidden_characters(text):
    return "".join(
        character if character.isprintable() or character == "\n" else repr(character)[1:-1]
        for character in text
    )


def ask_to_post(pr, body):
    print(f"\nThe agent wants to post this comment on pull request {pr}:\n", file=sys.stderr)
    for line in show_hidden_characters(body).split("\n"):
        print(f"  | {line}", file=sys.stderr)
    print("\nType y to post it, anything else to refuse: ", end="", file=sys.stderr, flush=True)

    try:
        answer = input()
    except EOFError:
        return False
    return answer.strip() == "y"
