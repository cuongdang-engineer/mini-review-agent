# Step 5: Trace and eval

**In one sentence:** a trace shows what happened in one run, and an eval shows whether a change made the agent better.

Files: [tracing.py](../tracing.py), [agent.py](../agent.py), [5-main.py](../5-main.py), [evals/cases/](../evals/cases), `evals/results/` (created by the first run)

Run the commands from the repository root.

```bash
.venv/bin/python 5-main.py run my-version --runs 3
.venv/bin/python 5-main.py score baseline my-version
```

The first command takes about 20 minutes here. If you stop it, run it again: it continues where it stopped.

## Diagram: from a guess to a decision

```mermaid
flowchart TD
    A["10 pull requests with known problems"] --> B["5-main.py run baseline"]
    G["guidelines.md"] --> B
    B --> C["30 reviews and traces"]
    C --> D["You grade each review in grades.csv"]
    D --> E["5-main.py score"]
    E --> F["Change ONE sentence in guidelines.md"]
    F --> H["5-main.py run new-version"]
    H --> I["Grade in the same way"]
    I --> J{"Better by more than the difference between runs?"}
    J -->|Yes| K["Keep the change"]
    J -->|No| L["Undo it"]
```

## Diagram: where the data comes from

```mermaid
flowchart LR
    subgraph Live["4-main.py"]
        A1["get_pr_diff"] --> A2["GitHub, now"]
        A3["read_file"] --> A4["Your checkout"]
    end
    subgraph Eval["5-main.py"]
        B1["get_pr_diff"] --> B2["Stored pr.diff"]
        B3["read_file"] --> B4["GitHub, at the stored commit"]
    end
```

The model sees the same tools in both. Only the source changes, so an eval gives the same input today and next month. `post_comment` is left out: an eval must have no side effects.

## Mindmap

```mermaid
mindmap
  root((Trace and eval))
    Trace
      One JSON line per turn
      Tool and input
      Output length
      Tokens and stop_reason
      Answers: what happened?
    Eval set
      Fixed diffs and commits
      Known problems
      Good PRs too
      Answers: is it better?
    Metrics
      Problems caught
      Wrong comments
      Tokens per PR
    Fair comparison
      Change one thing
      3 runs per version
      Same grading rule
      Prompt saved with results
```

## What was added

| Part | Where | Why |
|---|---|---|
| One trace line per turn | `run_agent`, `tracing.py` | See each decision after the run, including failed tools |
| 10 cases | `evals/cases/` | Repo, commit SHA, diff and expected problems |
| `run` | `5-main.py` | Reviews every case and writes a grading sheet |
| `score` | `5-main.py` | Adds up your grades. Refuses if one is missing |
| Tools as parameters | `run_agent` | An eval can swap the data source without changing the loop |
| `prompt.txt` per version | `evals/results/` | Shows which prompt gave which score, and blocks mixing two prompts |

A trace line looks like this:

```json
{"turn": 1, "started_at": 1798633140.02, "seconds": 2.99, "stop_reason": "tool_use", "input_tokens": 551, "output_tokens": 87, "tool_calls": [{"name": "get_pr_diff", "input": {"pr": 4136}, "output_chars": 3547, "is_error": false}]}
```

Normal runs write to `traces/`, which git ignores. Eval runs write next to their results.

## The 10 pull requests

| Group | Count | Expected problems |
|---|---|---|
| Messy structure | 4 | 6 |
| Changed behaviour without a test | 4 | 6 |
| Good, already merged | 2 | 0 |

All are public. The expected problems are **one reviewer's opinion** and were drafted by Claude. Check each `case.json` and change what you don't agree with. They judge code, not people.

The two good PRs matter as much as the others. Without them, an agent that complains about everything would get a perfect score.

## How to grade

Open each `evals/results/<version>/<case>-<run>.md`, then fill in two columns in `grades.csv`:

- `caught`: how many expected problems the review names. The cause must be right, not only the file.
- `wrong_comments`: how many problems it reports that are false, or that the author could not act on.

## Results

**Not measured yet.** No version has been run in full and graded, so there is no baseline score.

The first planned experiment changes one sentence in `guidelines.md`, from:

> Changed behaviour that has no test.

to:

> Changed behaviour that has no test: if the diff changes source code but no test file, report the missing test as should-fix.

## Known limits

- 10 pull requests are few. A small difference between two versions can be luck.
- Grading is done by a person, so the same person should grade both versions with the same rule.
- The expected problems are opinions. A review can find a real problem that isn't on the list.
- `read_file` needs the network and the stored commit must still exist on GitHub.

## Check yourself

<details>
<summary>Version B catches 2 more problems than version A in one run. Do you keep B?</summary>

Not yet. The same prompt gives different answers each time. First look at how much the three runs of A differ from each other. B must win by more than that.
</details>

<details>
<summary>Why does the eval set need good pull requests?</summary>

They measure false alarms. A prompt that makes the model complain more can catch more problems and still be worse to use.
</details>

<details>
<summary>What is the difference between a trace and an eval?</summary>

A trace explains one run: which tools were called, with what input, at what cost. An eval compares many runs and gives a score. The eval tells you that something is wrong, and the trace helps you find out why.
</details>

Previous: [Step 4, permissions and safety](4-README.md). Next: [Step 6, MCP](6-README.md). Back to the [overview](../README.md)
