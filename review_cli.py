import argparse
import sys

from tools import get_pr_diff, read_file


def build_parser():
    parser = argparse.ArgumentParser(prog="review_cli", description="Read a GitHub pull request and its repository")
    commands = parser.add_subparsers(dest="command", required=True)

    diff_command = commands.add_parser("diff", help="print the diff of a pull request")
    diff_command.add_argument("pr", type=int, help="pull request number")

    read_command = commands.add_parser("read", help="print one file, or a range of its lines")
    read_command.add_argument("path", help="file path relative to the repository root")
    read_command.add_argument("--start-line", type=int, default=1)
    read_command.add_argument("--end-line", type=int)
    return parser


def main():
    arguments = build_parser().parse_args()
    try:
        if arguments.command == "diff":
            output = get_pr_diff(arguments.pr)
        else:
            output = read_file(arguments.path, arguments.start_line, arguments.end_line)
    except Exception as error:
        sys.exit(f"{type(error).__name__}: {error}")
    print(output, end="")


if __name__ == "__main__":
    main()
