# mini-review-agent

A command-line agent that reads a GitHub pull request and writes a review. The main goal is to learn how an agent calls an LLM, and what the code around it does.

It runs on a local model (`gemma4:e4b`) through Ollama. Run all commands from the repository root.

| Step | Topic | Status |
|---|---|---|
| 1 | [Calling the LLM](steps/1-README.md) | Done |
| 2 | [The agent loop and tools](steps/2-README.md) | Done |
| 3 | [Context](steps/3-README.md) | Done |
| 4 | [Permissions and safety](steps/4-README.md) | Done |
| 5 | [Trace and eval](steps/5-README.md) | Code done, scores pending |
| 6 | [Extension: MCP](steps/6-README.md) | Done |

## Step 1: Calling the LLM

- **Goal:** send one request to the model and understand what comes back.
- **Verify:** the model knows your name only when the history is sent.

  ```bash
  .venv/bin/python 1-main.py
  ```

- **Key takeaway:** the model keeps nothing between calls. Memory is the `messages` list, and our code keeps it.
- **Next step:** let the model ask for data it doesn't have.

[Diagrams, mindmap and questions](steps/1-README.md)

## Step 2: The agent loop and tools

- **Goal:** review a small PR from start to finish, with the model choosing its own tools.
- **Verify:** you get a review of the PR after about two turns.

  ```bash
  GH_REPO=pallets/itsdangerous .venv/bin/python 2-main.py 378
  ```

- **Key takeaway:** the model decides what to ask for. Our code decides whether it happens.
- **Next step:** handle a PR that is too big for the context.

[Diagrams, mindmap and questions](steps/2-README.md)

## Step 3: Context

- **Goal:** review a large PR without failing, and say what was not reviewed.
- **Verify:** input tokens grow on every turn, and the unseen files are listed.

  ```bash
  GH_REPO=psf/requests .venv/bin/python 3-main.py 7272
  ```

- **Key takeaway:** a prompt is a request, and code is a guarantee. Cut long output in code, and say what is missing.
- **Next step:** step 4, limit what the tools may read and post, even when the model is tricked.

[Diagrams, mindmap and questions](steps/3-README.md)

## Step 4: Permissions and safety

- **Goal:** a malicious pull request can't read your secrets or post in your name, even when the model is fooled.
- **Verify:** the attack prints `key leaked: False` and `comments posted: 0` three times.

  ```bash
  .venv/bin/python 4-attack.py < /dev/null
  ```

- **Key takeaway:** plan for a fooled model. The limit lives in the tool, where no text can argue with it.
- **Next step:** find out whether the reviews are any good, with numbers.

[Diagrams, mindmap and questions](steps/4-README.md)

## Step 5: Trace and eval

- **Goal:** decide on a prompt change from data, not from one good-looking answer.
- **Verify:** after you run and grade two prompt versions, their scores are printed one after the other. No version is graded yet.

  ```bash
  .venv/bin/python 5-main.py score baseline ask-for-tests
  ```

- **Key takeaway:** one good answer proves nothing. Compare two prompts on the same pull requests, several times each.
- **Next step:** let other programs use the same tools.

[Diagrams, mindmap and questions](steps/5-README.md)

## Step 6: MCP

- **Goal:** offer the tools through an MCP server, and compare it with local tools and a CLI wrapper.
- **Verify:** the model gets identical definitions and results through MCP, on all 10 eval pull requests.

  ```bash
  .venv/bin/python 6-compare.py
  ```

- **Key takeaway:** MCP changes who can use a tool, not how well the model reviews. If your agent has a shell, a good CLI is often enough.
- **Next step:** none. All six steps are finished.

[Diagrams, mindmap and questions](steps/6-README.md)

## Reference: what goes in and out of the LLM

### Who writes what

| Part | Where it goes | Who writes it | Example |
|---|---|---|---|
| System prompt | `system` | You, in code and `guidelines.md` | "You review GitHub pull requests..." |
| Tool definitions | `tools` | You, in `tools.py`, or an MCP server | `get_pr_diff`, `read_file` |
| User prompt | `messages`, role `user` | You, or your code | "Review pull request 378." |
| Assistant reply | `messages`, role `assistant` | The model | Text, or a tool request |
| Tool result | `messages`, role `user` | Your code | The diff |

- The **system prompt** holds standing rules: the role, what to look for, the output format. It stays the same for the whole run.
- The **user prompt** is the task for this run.
- There is no "tool" role here. A tool result is sent as a `user` message.

### Request format

This is the second request when reviewing PR 378. It contains the whole history.

```json
{
  "model": "gemma4:e4b",
  "max_tokens": 8000,
  "system": "You review GitHub pull requests...",
  "tools": [
    {
      "name": "get_pr_diff",
      "description": "Get the unified diff of a GitHub pull request...",
      "input_schema": {
        "type": "object",
        "properties": {"pr": {"type": "integer"}},
        "required": ["pr"]
      }
    }
  ],
  "messages": [
    {"role": "user", "content": "Review pull request 378."},
    {
      "role": "assistant",
      "content": [
        {"type": "tool_use", "id": "call_1", "name": "get_pr_diff", "input": {"pr": 378}}
      ]
    },
    {
      "role": "user",
      "content": [
        {"type": "tool_result", "tool_use_id": "call_1", "content": "diff --git a/CHANGES.rst ..."}
      ]
    }
  ]
}
```

`tool_use_id` must match the `id` of the request it answers. A failed tool adds `"is_error": true`.

### Response format

```json
{
  "id": "msg_1",
  "type": "message",
  "role": "assistant",
  "model": "gemma4:e4b",
  "content": [
    {"type": "thinking", "thinking": "I should get the diff first..."},
    {"type": "tool_use", "id": "call_1", "name": "get_pr_diff", "input": {"pr": 378}}
  ],
  "stop_reason": "tool_use",
  "usage": {"input_tokens": 550, "cache_read_input_tokens": 0, "output_tokens": 58}
}
```

| Block in `content` | Meaning | What our code does |
|---|---|---|
| `text` | The answer | Returns it |
| `thinking` | The model's reasoning. Not always there | Keeps it in the history |
| `tool_use` | A request to run a tool | Runs it with `run_tool` |

| `stop_reason` | Meaning | What our code does |
|---|---|---|
| `end_turn` | The model finished | Returns the text |
| `tool_use` | It is waiting for a tool result | Runs the tool and calls again |
| `max_tokens` | The reply was cut off | Raises an error |

### Token counter

A token is a small piece of text. For the diffs here, one token is about 3 characters.

| Field in `usage` | Meaning |
|---|---|
| `input_tokens` | Input processed for this call |
| `cache_read_input_tokens` | Input reused from an earlier call |
| `output_tokens` | Everything the model wrote, thinking included |

```text
real input = input_tokens + cache_read_input_tokens
```

`agent.py` prints one line for each turn. This is a real run on PR 378:

```text
turn 1: in 550, out 58 | total: in 550, out 58
turn 2: in 1552, out 744 | total: in 2102, out 802
```

- Turn 2 has more input because it sends turn 1 again, plus the diff.
- **Total** is the sum over all turns, so repeated history is counted each time. It shows the work done, not the size of the context.
- The size of the context is the `in` of the **latest** turn plus its `out`.
- If `in` falls from one turn to the next, the prompt was probably cut silently.

### Limits

| Limit | Value | Where it is set |
|---|---|---|
| Context (input and output together) | 32,768 tokens | Ollama |
| One reply | 8,000 tokens | `MAX_TOKENS` in `llm.py` |
| One tool result | 20,000 characters | `MAX_OUTPUT_CHARS` in `tools.py` |
| Turns in one run | 20 | `MAX_TURNS` in `agent.py` |
| Wait for one reply | 300 seconds | `TIMEOUT_SECONDS` in `llm.py` |
