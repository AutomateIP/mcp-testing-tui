# mcp-testing-tui

A LangGraph ReAct agent with a Textual TUI that connects to one or more MCP
servers (spawned via stdio, e.g. `npx mcp-remote`) as tool sources. Supports
per-server and per-tool enable/disable, an interactive chat mode, a manual
tool-test console, and a scripted batch testing mode.

## Setup

### Option A: uv

```bash
cd projects/mcp-testing-tui
cp mcp_servers.example.json mcp_servers.json   # then edit in your real token
cp .env.example .env                            # then add your ANTHROPIC_API_KEY
uv run mcp-testing-tui --help
```

### Option B: venv + pip

```bash
cd projects/mcp-testing-tui
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp mcp_servers.example.json mcp_servers.json
cp .env.example .env
mcp-testing-tui --help
```

## Configuration

`mcp_servers.json` (gitignored — copy from `mcp_servers.example.json`) uses the
same shape as Claude Desktop's MCP config:

```json
{
  "mcpServers": {
    "mcp-gateway": {
      "command": "npx",
      "args": ["-y", "mcp-remote@latest", "http://HOST:PORT", "--transport", "sse-only", "--allow-http", "--header", "Authorization: Bearer ${AUTH_TOKEN}"],
      "env": { "AUTH_TOKEN": "REPLACE_ME" },
      "enabled": true
    }
  }
}
```

`${VAR}` references inside a server's `env` block are substituted from the
process environment at config-load time; if the OS environment doesn't define
the variable, the literal value already in the JSON's `env` block is used
(same semantics as Claude Desktop).

`.env` (gitignored — copy from `.env.example`) provides:

```
ANTHROPIC_API_KEY=sk-ant-...
```

## Usage

```bash
# Launch the TUI (server/tool toggle tree + test console, no chat pane)
mcp-testing-tui

# Launch the TUI with a live chat pane bound to the agent
mcp-testing-tui --chat

# Run a scripted batch of prompts against the agent, no TUI
mcp-testing-tui --prompt-file prompts.txt

# Same, but fail with exit code 1 if any tool call errored (useful in CI)
mcp-testing-tui --prompt-file prompts.txt --strict

# Reset conversation state between each prompt in the file
mcp-testing-tui --prompt-file prompts.txt --fresh-per-prompt

# Choose a model
mcp-testing-tui --chat --model claude-opus-4-8
```

### `--prompt-file` format

Prompts are separated by a line containing only `---`:

```
List the available tools and summarize what each one does.
---
Call the weather tool for Chicago and report the result.
```

Each prompt produces a block on stdout:

```
PROMPT: <text>
TOOL_CALL: <tool_name>(<args>) -> [OK|ERROR] <result, truncated to ~500 chars>
...
FINAL: <agent's final answer>
```

### TUI keybindings

- Arrow keys: move the cursor in the server/tool tree
- `Enter`: toggle the selected server or tool on/off (rebuilds the agent)
- `t`: open the tool-test console for the selected tool (manual JSON-args invocation)
- `q`: quit

## Model names

- `claude-opus-4-8`
- `claude-sonnet-5` (default)
- `claude-haiku-4-5-20251001`
