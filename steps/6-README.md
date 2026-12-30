# Step 6: MCP

**In one sentence:** MCP is a standard way to offer tools, so any agent can use them without you writing new glue code.

Files: [mcp_server.py](../mcp_server.py), [mcp_client.py](../mcp_client.py), [6-main.py](../6-main.py), [review_cli.py](../review_cli.py), [cli_tool.py](../cli_tool.py), [6-compare.py](../6-compare.py)

Run the commands from the repository root.

```bash
GH_REPO=owner/repo .venv/bin/python 6-main.py 1
```

As in step 4, use a repository of your own: typing `y` posts a real comment.

## Diagram: the same tools, three ways to reach them

```mermaid
flowchart LR
    A["Our agent"] -->|"1. function call"| T["tools.py: the real work"]
    A -->|"2. new process per call"| C["review_cli.py"]
    A -->|"3. JSON messages"| M["mcp_server.py"]
    U["You, scripts, CI"] --> C
    O["Claude Code, IDEs, other hosts"] --> M
    C --> T
    M --> T
```

The CLI and the MCP server are both thin layers. The difference is who can come in: a CLI is open to people and scripts, an MCP server is open to other agents.

## Diagram: who talks to whom

```mermaid
sequenceDiagram
    participant LLM as Model
    participant H as Host: agent.py and mcp_client.py
    participant S as mcp_server.py
    H->>S: tools/list
    S-->>H: names, descriptions, input schemas
    H->>LLM: messages + tools
    LLM-->>H: tool_use get_pr_diff
    H->>S: tools/call get_pr_diff
    S-->>H: content, isError
    H->>LLM: tool_result
    LLM-->>H: the review
    Note over H: post_comment stays here, with the y question
```

The model never talks to the MCP server. It doesn't even know MCP exists: it sees the same `tools` list as in step 2.

## Mindmap

```mermaid
mindmap
  root((MCP))
    Parts
      Host runs the agent loop
      Client speaks for the host
      Server offers the tools
    Messages
      tools/list
      tools/call
      One JSON object per line
      stdout only for messages
    Worth it when
      Several hosts share a tool
      The host has no shell
      You want permission per tool
      Secrets stay in the server
    Not worth it when
      One agent, one codebase
      The agent has a shell and a good CLI
    Still your job
      Path checks
      Asking before posting
```

## What the messages look like

Request, sent as one line on the server's stdin:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "get_pr_diff",
    "arguments": {"pr": 378},
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientCapabilities": {}
    }
  }
}
```

Response, one line on stdout:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "resultType": "complete",
    "content": [{"type": "text", "text": "diff --git a/CHANGES.rst ..."}],
    "isError": false
  }
}
```

| Kind of failure | How it is sent | Example |
|---|---|---|
| The tool ran and failed | Normal result with `"isError": true` | `read_file("../x")` is blocked |
| The request itself is wrong | JSON-RPC `error` with a code | Unknown tool, `-32602` |

This follows protocol version [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog). Older tutorials start with an `initialize` handshake. That version removed it: every request now carries its own protocol version.

## Experiment 1: does MCP change the review?

```bash
.venv/bin/python 6-compare.py
```

| Check | Result |
|---|---|
| Tool definitions, local and MCP | Identical |
| Diff the model receives, for all 10 eval PRs | Identical, 10 of 10 |

The model gets the same input, so MCP can't make reviews better or worse. **MCP is about who can use the tool, not about quality.**

## Experiment 2: the cost of each way

Time for one small file read, median of 20 calls. No model is involved:

| Way | One call | Once at the start |
|---|---|---|
| Local function | 0.11 ms | - |
| CLI wrapper | 38.53 ms | - |
| MCP server | 0.20 ms | 33 ms |

The CLI starts a new Python process for every call. The MCP server starts once. Next to a model reply that takes many seconds, all three are fast enough, so **speed is not a reason to choose MCP**.

Tokens and tool mistakes with the real model are **not measured yet**. This command measures them:

```bash
GH_REPO=pallets/itsdangerous .venv/bin/python 6-compare.py --pr 378 --runs 3
```

## Experiment 3: another host, no new code

Claude Code was given this server through a temporary config, with its own shell and file tools turned off:

```bash
GH_REPO=pallets/itsdangerous claude -p "Use the mini-review tools to read pull request 378 and say what it changes." --tools "" --strict-mcp-config --allowedTools mcp__mini-review__get_pr_diff --mcp-config '{"mcpServers":{"mini-review":{"command":".venv/bin/python","args":["mcp_server.py"]}}}'
```

- It found both tools by itself, called `get_pr_diff` with `{"pr": 378}` and described the PR correctly.
- Only `get_pr_diff` was approved. That is permission for one tool, not for a whole program.
- With its shell turned off, Claude Code could not have run `review_cli.py`.

## MCP or a CLI wrapper?

| Question | CLI wrapper | MCP server |
|---|---|---|
| Who can use it? | People, scripts, CI, and agents with a shell | Any MCP host, with or without a shell |
| How does the agent learn it? | `--help`, or notes you write in a prompt or `CLAUDE.md` | `tools/list`, automatically |
| How are arguments passed? | One string that the model must quote correctly | JSON fields with types |
| How do you grant permission? | By command pattern, such as `Bash(review_cli diff *)` | By tool name |
| Where do secrets live? | In the agent's environment, if it runs the CLI in its own shell | Can stay in the server process |
| Can results be piped or filtered? | Yes: `review_cli diff 378 \| grep auth` | No, the full result enters the context |
| How do you debug it? | Run it in a terminal | Read JSON messages |
| Cost in context | Small, details only when asked | Every definition in every request, unless the host loads them on demand |
| Extra code here | `review_cli.py` | `mcp_server.py`, and a client if you own the host |

**Recommendation for work:** keep writing the CLI. If your agents already have a shell, a good CLI with a clear `--help` is enough, and people can use it too. Add a thin MCP server over the same functions when one of these is true:

- a second host needs the tool, especially one without a shell, such as a chat or desktop app
- you want to allow one action but not the rest
- the agent must not see the token that the tool uses

**Conclusion for this project:** one host, one codebase, same reviews. Local tools are enough, so MCP isn't worth keeping for the review itself. The server is worth keeping only if you want to use these tools from Claude Code or another host.

## Why `post_comment` is not in the server

- The question "type y" needs a terminal, and the server's stdin carries messages.
- A server can't know whether the host asked you. Keeping the tool in our own host guarantees the question.

## Known limits

- The client speaks only version 2026-07-28 and only stdio, so it can't use older or remote servers.
- The server handles one request at a time.
- Tool descriptions from a server you didn't write go straight into the model's context. They can carry prompt injection too, so use only servers you trust.
- Running the server from another folder makes that folder the repository.

## Check yourself

<details>
<summary>What does the model see differently when a tool comes from MCP?</summary>

Nothing. The client turns `inputSchema` back into `input_schema`, and the request to the model is the same. MCP lives between our code and the tool.
</details>

<details>
<summary>Your company CLI works well with Claude Code. Would MCP make it better?</summary>

Usually not. Claude Code has a shell and can read `--help`. MCP starts to pay when a host has no shell, when you want permission for one tool only, or when the token must stay away from the agent.
</details>

<details>
<summary>Why must the server never call <code>print("debug")</code>?</summary>

stdout is the message channel. One stray line breaks the protocol. Logs go to stderr.
</details>

Previous: [Step 5, trace and eval](5-README.md). Back to the [overview](../README.md)
