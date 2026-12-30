# Step 3: Context

**In one sentence:** the context has a fixed size, so our code must choose what to leave out and say what is missing.

Files: [tools.py](../tools.py), [agent.py](../agent.py), [guidelines.md](../guidelines.md), [3-main.py](../3-main.py)

Run the commands from the repository root.

```bash
GH_REPO=psf/requests .venv/bin/python 3-main.py 7272
```

## Diagram: who does the cutting?

```mermaid
flowchart TD
    D["PR 7272 diff: 150,697 characters"] --> Q{Who cuts it?}
    Q -->|Nobody in our code| O["Ollama cuts silently"]
    O --> O1["Diff lost, then the PR number too"]
    O1 --> O2["No error, no review"]
    Q -->|truncate_output| C["Keep the first 20,000 characters"]
    C --> C1["Add a note that names the unseen files"]
    C1 --> C2["Model can review what it saw"]
    C1 --> C3["Note is printed for you"]
```

## Diagram: what shares the context

```mermaid
flowchart LR
    subgraph W["Context: 32,768 tokens"]
        direction LR
        S["System prompt and guidelines"] --- T["Tool definitions"]
        T --- H["History: every message and tool result"]
        H --- R["Room for the reply"]
    end
```

The history grows on every turn. The reply needs space too.

## Mindmap

```mermaid
mindmap
  root((Context))
    Limit
      32768 tokens
      Prompt and reply share it
      Ollama cuts silently
    Measure
      Print tokens every turn
      Input includes cached tokens
      Falling input is a warning
    Cut
      20000 characters per tool result
      Cut at the end of a line
      Name the unseen files
    Read less
      start_line
      end_line
    Prompt or code
      Prompt for judgement
        What is a good comment
      Code for guarantees
        Report what was not seen
        Stop after 20 turns
```

## What was added

| Part | Where | Why |
|---|---|---|
| Token counts for each turn and in total | `run_agent` | You can't manage what you don't measure |
| `start_line` and `end_line` | `read_file` | Read only the part that is needed |
| Cutting and the note | `truncate_output` | Our code chooses what is lost |
| Review rules | `guidelines.md` | Change the rules without changing code |

## Experiment: before and after, on PR 7272

| | Before | After, run 1 | After, run 2 |
|---|---|---|---|
| Input on turn 2 | 537 tokens | 7,233 | 7,300 |
| Finished a review? | No, forgot the PR | Yes | Yes |
| "Not reviewed" section | None | "Nothing" (false) | All 15 files |

- Before cutting, the input **fell** after a huge diff was added. That is the sign of silent cutting.
- In run 1 the model ignored the note, so the code now prints the note as well.
- Several comments were wrong. Cutting shows what was missed, but it doesn't make the model smarter.

## Prompt or code?

Ask: **what happens if this rule is ignored once?**

| Rule | Where |
|---|---|
| Skip style problems | Prompt |
| Say what was not reviewed | Prompt and code |
| Stop after 20 turns | Code |
| Never read private keys ([step 4](4-README.md)) | Code |

A prompt is a request. Code is a guarantee.

## Known limits

- Only the start of a diff is kept, so files late in the alphabet, often the tests, are cut first.
- The limit is per tool result. Many long results can still fill the context.
- `read_file` needs a local checkout of the PR to read the missing files.
- When this step was written, `read_file` could open any file on the Mac. Step 4 fixes that.

## Check yourself

<details>
<summary>Ollama already cuts long prompts. Why should our code do it?</summary>

Our code knows what matters. It keeps the task and the start of the diff, and it tells both the model and you what is missing. Ollama lost the task itself and told nobody.
</details>

<details>
<summary>The model had the list of unseen files but wrote "Not reviewed: nothing". What does that teach us?</summary>

The model usually follows instructions, but not always. Anything that must always happen belongs in code.
</details>

<details>
<summary>Turn 1 used 551 input tokens and turn 2 used 537, after a big tool result. What happened?</summary>

The prompt was too long and was cut silently. Input should grow every turn, because the history only gets longer.
</details>

Previous: [Step 2, the agent loop](2-README.md). Next: [Step 4, permissions and safety](4-README.md). Back to the [overview](../README.md)
