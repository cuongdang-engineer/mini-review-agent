# Step 1: Calling the LLM

**In one sentence:** an LLM call is one HTTP request, and the model knows only what is inside that request.

Files: [llm.py](../llm.py), [1-main.py](../1-main.py)

Run the commands from the repository root.

```bash
.venv/bin/python 1-main.py
```

## Diagram: why the model "remembers"

```mermaid
sequenceDiagram
    participant M as 1-main.py
    participant O as Ollama and the model

    M->>O: Request 1: [My name is Cuong]
    O-->>M: Hello, Cuong.
    Note over O: Keeps no conversation

    M->>O: Request 2: [What is my name?]
    O-->>M: I do not know your name.

    M->>O: Request 3: [My name is Cuong, Hello Cuong, What is my name?]
    O-->>M: Your name is Cuong.
```

Request 3 works because our code sent the earlier messages again. The memory is the `messages` list, and our code keeps it.

## Diagram: what `call_llm` does with each outcome

```mermaid
flowchart TD
    A[Send POST /v1/messages] --> B{What happened?}
    B -->|2xx| C[Return the raw JSON]
    B -->|4xx| D[Fail at once with the response body]
    B -->|Timeout| E[Fail at once]
    B -->|5xx or cannot connect| F{Attempts left?}
    F -->|Yes| G[Wait 1s, then 2s]
    G --> A
    F -->|No| H[Fail with the last error]
```

The rule: retry only if the **same request** could succeed when sent again.

## Mindmap

```mermaid
mindmap
  root((Calling the LLM))
    Request
      model
      max_tokens
      system
      messages
      tools
    Response
      content is a list of blocks
        text
        thinking
        tool_use
      stop_reason
        end_turn
        max_tokens
        tool_use
      usage
        input_tokens
        cache_read_input_tokens
        output_tokens
    Memory
      Model keeps nothing
      Code resends the history
      Input grows every call
    Cache
      Same beginning is reused
      Saves time, not space
      Early change breaks it
    Failures
      Retry 5xx and no connection
      Do not retry 4xx or timeout
```

## Request and response

| Request field | Meaning |
|---|---|
| `model` | Which model answers. `gemma4:e4b` unless `MODEL` is set |
| `max_tokens` | Hard limit on the reply, thinking included |
| `system` | Standing instructions, separate from the conversation |
| `messages` | The conversation so far, as `user` and `assistant` messages |
| `tools` | Tools the model may ask for (used from step 2) |

| Response field | Meaning |
|---|---|
| `content` | A list of blocks. Find the answer by `type == "text"`, never by position |
| `stop_reason` | Why the model stopped |
| `usage` | Token counts |

## How the cache works

The server compares each new prompt with one it has already processed, from the first token up to the first difference. It reuses the work for the part that is the same.

- Real input size = `input_tokens + cache_read_input_tokens`.
- Cached tokens still take up context space, and the model still sees them.
- The model does not know about the cache. The server does the comparing.
- A cache hit is not guaranteed. A miss is slower, but the prompt is the same.

Measured with the same repeated line:

| Prompt | Processed | Reused | Total |
|---|---|---|---|
| 300 lines | 2,740 | 0 | 2,740 |
| 600 lines | 2,721 | 2,719 | 5,440 |

## Common mistakes

- Reading `content[0]` as the answer. The first block may be `thinking`.
- Forgetting the timeout. `requests` waits forever by default.
- Treating HTTP 200 as "complete". A reply cut off by `max_tokens` is also 200.

## Check yourself

<details>
<summary>Why did the model know the name in request 3 but not in request 2?</summary>

Request 3 contained the earlier messages, including "My name is Cuong". Request 2 contained only the question. The model sees nothing outside the request.
</details>

<details>
<summary>An agent makes 10 calls, and a 5,000-token diff arrives in the result of the first tool call. How many calls include the diff?</summary>

Nine: calls 2 to 10. That is 45,000 input tokens for a 5,000-token diff, because the whole history is sent every time.
</details>

<details>
<summary>Why retry a 503 but not a 404?</summary>

A 503 may go away when the server recovers. A 404, such as a model that is not installed, gives the same result every time.
</details>

Next: [Step 2, the agent loop](2-README.md). Back to the [overview](../README.md)
