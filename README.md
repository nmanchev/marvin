# Marvin

A local AI chat assistant for your terminal, powered by [Ollama](https://ollama.com). Inspired by the developer experience of tools like Claude Code, but running entirely on your machine.

Marvin gives you a clean, interactive REPL with streaming markdown rendering, per-project persona configuration, persistent project notes, and tool use — all backed by whatever models you have in Ollama.

![Marvin screenshot](screenshot.png)

## Features

- **Tool use** — models that support function calling can search the web, read/write files, list directories, and find files
- **Streaming markdown** — responses render live in your terminal via Rich
- **Per-project personas** — drop a `MARV.md` in any directory to shape the assistant's personality, role, and style
- **Project notes** — `NOTES.md` tracks decisions, context, and session history; auto-summarise with `/notes update`
- **Thinking mode** — toggle reasoning on/off with `/think` or set it in `MARV.md` frontmatter (for models that support it)
- **Model switching** — list and swap Ollama models on the fly with `/model`
- **Status bar** — persistent toolbar showing model, thinking state, tools support, context files, and token counts
- **Multiline input** — Alt+Enter for newlines, Enter to send
- **Fully local** — no API keys, no cloud, no telemetry

## Requirements

- Python 3.11+
- [Ollama](https://ollama.com) running locally
- At least one pulled model (e.g. `ollama pull qwen3:8b`)

## Installation

```bash
# Clone the repo
git clone https://github.com/nmanchev/marvin.git
cd marvin

# Install globally with uv (recommended — works from any directory)
uv tool install -e .

# Or with pip
pip install -e .
```

## Usage

```bash
marvin
```

On first launch without a `MARV.md`, Marvin will ask you to pick a model from your Ollama instance.

## Tools

When using a model that supports function calling (e.g. qwen3, llama3.1+, mistral), Marvin can use tools to assist with your requests. The status bar shows `tools: ON` or `tools: OFF` depending on model support.

Available tools:

| Tool | Description |
|---|---|
| `web_search` | Search the web via DuckDuckGo — no API key needed |
| `file_read` | Read the contents of a file |
| `file_write` | Write or create a file (creates parent directories as needed) |
| `directory_list` | List directory contents |
| `file_find` | Find files matching a glob pattern (recursive) |

The model decides when to use tools based on your request. Tool calls are shown in the terminal as they happen.

## Configuration

### MARV.md

Drop a `MARV.md` file in your working directory to configure the assistant. YAML frontmatter sets model parameters, and the body is the system prompt.

```markdown
---
model: qwen3:8b
temperature: 0.7
thinking: true
---

You are a helpful coding assistant who writes clean, minimal Python.
```

Supported frontmatter fields:
- `model` — Ollama model name
- `temperature`, `top_p`, `num_ctx`, etc. — any Ollama generation parameter
- `thinking` — enable reasoning mode (true/false)

The last-used model is automatically saved back to `MARV.md`.

### NOTES.md

A persistent scratchpad for project context. Loaded at the start of every conversation so the assistant has background on your work.

```bash
# Create a new one
/notes create

# Auto-summarise the current session into NOTES.md
/notes update
```

## Commands

| Command | Description |
|---|---|
| `/help` | Show available commands |
| `/about` | Version, license, and author info |
| `/quit`, `/exit` | Exit Marvin |
| `/clear` | Clear conversation history |
| `/model` | List available models |
| `/model <name>` | Switch to a different model |
| `/think` | Toggle thinking/reasoning mode |
| `/notes` | Show current NOTES.md |
| `/notes create` | Create a new NOTES.md |
| `/notes update` | Auto-summarise session and rewrite NOTES.md |
| `/notes reload` | Reload NOTES.md into context |
| `/marv` | Show current MARV.md |
| `/marv create` | Create a basic MARV.md template |
| `/marv create <desc>` | Generate a persona from a description |
| `/marv edit` | Open MARV.md in $EDITOR, reload on close |
| `/marv reload` | Reload MARV.md system prompt |

## Architecture

```
src/marvin/
├── __init__.py      # Version
├── __main__.py      # Entry point
├── cli.py           # Arg parsing, main REPL loop
├── client.py        # Ollama HTTP client (streaming)
├── chat.py          # Conversation state, message history
├── config.py        # MARV.md / NOTES.md loading and parsing
├── render.py        # Markdown response rendering via Rich
├── status.py        # Bottom toolbar (model, tokens, context)
├── commands.py      # Slash command dispatch
└── tools.py         # Tool definitions and execution (search, files)
```

## License

GPL-3.0 — see [LICENSE](LICENSE) for details.
