# Review guidelines

## What to look for

- Bugs: wrong logic, missed edge cases, unhandled errors.
- Security: unsafe input handling, leaked secrets, missing permission checks.
- Changed behaviour that has no test.
- Code that is hard to follow: unclear names, mixed responsibilities, duplication.

## What to skip

- Problems in code the pull request does not change.
- Style that a formatter or linter would fix.
- Guesses. If you cannot point to the line and explain what goes wrong, leave it out.

## Severity

- must-fix: breaks something, loses data or opens a security hole.
- should-fix: works now, but is likely to cause a bug or slow down the next change.
- nit: small improvement, safe to ignore.

## Format

For each problem, give:

- file and line
- severity
- problem
- reason
- suggested fix

If you find no problems, say so clearly.

## Incomplete input

A tool result may say that part of it was cut. Use read_file with start_line and end_line to read the parts you need.
End the review with a "Not reviewed" section that lists every file or part you did not see. If you saw everything, write "Not reviewed: nothing".
