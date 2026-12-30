# Step 2: The agent loop and tools

**In one sentence:** the model asks for a tool, our code runs it, and the result goes into the next request, until the model stops asking.

Files: [agent.py](../agent.py), [tools.py](../tools.py), [2-main.py](../2-main.py)

Run the commands from the repository root.

```bash
GH_REPO=pallets/itsdangerous .venv/bin/python 2-main.py 378
```

`agent.py` and `tools.py` are shared, so this command also shows the token counts added in step 3.

## Diagram: reviewing PR 378

```mermaid
sequenceDiagram
    participant A as agent.py
    participant L as Model
    participant T as tools.py
    participant G as gh CLI

    A->>L: Review pull request 378 + tool list
    L-->>A: tool_use: get_pr_diff, pr 378
    A->>T: run_tool(block)
    T->>G: gh pr diff 378
    G-->>T: diff
    T-->>A: tool_result
    Note over A: Add the request and the result to messages
    A->>L: Full history, now with the diff
    L-->>A: end_turn: the review
```

The model never touches the Mac. It only writes a request, and our code does the work.

## Diagram: the loop in `run_agent`

```mermaid
flowchart TD
    S[messages = user prompt] --> C[Call the model with all messages]
    C --> R[Add the whole reply to messages]
    R --> Q{stop_reason?}
    Q -->|max_tokens| X[Error: review was cut off]
    Q -->|tool_use| T[Run every requested tool]
    T --> U[Add all results in one user message]
    U --> N{20 turns used?}
    N -->|No| C
    N -->|Yes| Y[Error: no final answer]
    Q -->|Anything else| F[Return the text]
```

## Diagram: from a name to a function

```mermaid
flowchart LR
    A["Model writes: get_pr_diff, pr 378"] --> B["Ollama turns it into a tool_use block"]
    B --> C["run_tool looks up the name in TOOL_FUNCTIONS"]
    C --> D["get_pr_diff(pr=378) runs"]
    D --> E["tool_result with the same id"]
    C -->|Unknown name or any error| F["tool_result with is_error: true"]
```

`TOOL_FUNCTIONS` works like a Java `Map<String, Function>`. The model can run only what is in it.

## Mindmap

```mermaid
mindmap
  root((Agent loop))
    Roles
      Model decides what to ask for
      Code decides whether it happens
    Tool definition
      name
      description
        What it does
        When to call it
      input_schema
    Messages
      assistant holds tool_use
      user holds tool_result
      Matched by id
      All results in one message
    Stopping
      end_turn returns the review
      max_tokens is an error
      20 turns is an error
    Tool errors
      is_error true
      Program keeps running
      Model reads the error
```

## Experiment: vague tool descriptions

First tool choice, 6 tries for each version:

| Version | What the model saw | Chose only the right tool | Average output tokens |
|---|---|---|---|
| Clear | `get_pr_diff`, full description | 6 of 6 | 88 |
| Vague | `get_pr_diff`, "Gets data." | 6 of 6 | 97 |
| Nameless | `tool_a` and `tool_b`, "Gets data." | 4 of 6 | 354 |

- A good name was enough here. Without names or descriptions, the model had to guess.
- After one wrong guess, the model read the error and gave up without trying the other tool.
- This is a small sample: one model and two tools.

## Common mistakes

- Saving only the text of the reply. The `tool_use` blocks must stay in the history so the results have something to match.
- Sending each result in its own message. Put them all in one `user` message.
- Running tools when `stop_reason` is `max_tokens`. The request may be incomplete.

## Check yourself

<details>
<summary>Who runs the gh command, and how does the model see the diff?</summary>

Our Python code runs it. The diff is added to `messages` as a `tool_result`, and the model sees it in the next request.
</details>

<details>
<summary>How does the model know that get_pr_diff exists?</summary>

We send the tool definitions with every request, and Ollama puts them into the prompt. The model sees the name, description and input schema, never the Python code.
</details>

<details>
<summary>What would you write in the description of a search_code tool?</summary>

What it does and when to use it: "Search for text across all files and return the matching paths and lines. Call this when you don't know which file contains something. If you already know the path, use read_file instead."
</details>

Previous: [Step 1, calling the LLM](1-README.md). Next: [Step 3, context](3-README.md). Back to the [overview](../README.md)
