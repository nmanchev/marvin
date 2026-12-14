from marvin.config import (
    load_marv, load_notes, save_notes, save_marv_field, generate_diff,
    MARV_FILE, NOTES_FILE,
)
from marvin.render import print_info, print_warning, print_success, render_markdown


NOTES_UPDATE_PROMPT = """Review our conversation and rewrite the project NOTES.md file.

Current NOTES.md:
---
{current_notes}
---

Instructions:
- Summarize what was discussed, decisions made, work done, and next steps.
- Be ruthless about brevity — remove completed tasks, resolved questions, outdated context.
- NEVER drop agreed-upon decisions, architecture choices, or anything explicitly asked to remember.
- When in doubt, keep it.
- Output ONLY the new NOTES.md content, nothing else."""

NOTES_SCAFFOLD = """# Project Notes

## Status
- **Phase**: Getting started
- **Started**: {date}

## Decisions

## Open Questions

## Session Log
"""

MARV_SCAFFOLD = """---
model: {model}
temperature: 0.7
---

You are a helpful assistant.
"""


MARV_GENERATE_PROMPT = """Generate a MARV.md file based on this description:

{description}

Instructions:
- Write a system prompt that embodies the described persona, role, and style.
- Be detailed and specific — capture tone, expertise, personality traits.
- The output must be a valid MARV.md file with YAML frontmatter and markdown body.
- Frontmatter should include: model, temperature (pick an appropriate value for the persona).
- Output ONLY the file content, nothing else.

Example format:
---
model: {model}
temperature: 0.8
---

You are... [detailed persona description]"""


class CommandResult:
    def __init__(self, *, handled=True, quit=False, send_to_model=None, callback=None):
        self.handled = handled
        self.quit = quit
        self.send_to_model = send_to_model
        self.callback = callback  # "notes_update" or "marv_create"


def parse_command(text: str) -> tuple[str, str] | None:
    """Parse slash command. Returns (command, args) or None."""
    text = text.strip()
    if not text.startswith("/"):
        return None
    parts = text.split(None, 1)
    cmd = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""
    return cmd, args


def handle_command(cmd: str, args: str, context: dict) -> CommandResult:
    """Dispatch a slash command. Context contains app state references."""
    handlers = {
        "/help": _cmd_help,
        "/about": _cmd_about,
        "/quit": _cmd_quit,
        "/exit": _cmd_quit,
        "/clear": _cmd_clear,
        "/model": _cmd_model,
        "/think": _cmd_think,
        "/notes": _cmd_notes,
        "/marv": _cmd_marv,
    }

    handler = handlers.get(cmd)
    if handler:
        return handler(args, context)

    print_warning(f"Unknown command: {cmd}. Type /help for available commands.")
    return CommandResult()


def _cmd_help(args: str, ctx: dict) -> CommandResult:
    print_info("""Available commands:
  /help              Show this help
  /about             Version, license, and author info
  /quit, /exit       Exit Marvin
  /clear             Clear conversation history
  /model             List available models
  /model <name>      Switch to a different model
  /think             Toggle thinking/reasoning mode on/off
  /notes             Show current NOTES.md
  /notes create      Create a new NOTES.md
  /notes update      Auto-summarize session and rewrite NOTES.md
  /notes reload      Reload NOTES.md into context
  /marv              Show current MARV.md
  /marv create       Create a basic MARV.md template
  /marv create <desc> Generate a persona from description
  /marv edit         Open MARV.md in $EDITOR, reload on close
  /marv reload       Reload MARV.md system prompt""")
    return CommandResult()


def _cmd_about(args: str, ctx: dict) -> CommandResult:
    from marvin import __version__
    print_info(f"""Marvin v{__version__}
  Author:  Nikolay Manchev
  License: GPL-3.0
  Source:  https://github.com/nmanchev/marvin""")
    return CommandResult()


def _cmd_quit(args: str, ctx: dict) -> CommandResult:
    return CommandResult(quit=True)


def _cmd_clear(args: str, ctx: dict) -> CommandResult:
    ctx["conversation"].clear()
    ctx["status_bar"].message_count = 0
    print_success("Conversation cleared.")
    return CommandResult()


def _cmd_think(args: str, ctx: dict) -> CommandResult:
    ctx["thinking"] = not ctx["thinking"]
    ctx["status_bar"].thinking = ctx["thinking"]
    state = "ON" if ctx["thinking"] else "OFF"
    print_success(f"Thinking mode: {state}")
    return CommandResult()


def _cmd_model(args: str, ctx: dict) -> CommandResult:
    client = ctx["client"]
    if args:
        # Switch model
        ctx["model"] = args.strip()
        ctx["status_bar"].model = ctx["model"]
        ctx["tools_supported"] = True
        ctx["status_bar"].tools = True
        save_marv_field("model", ctx["model"])
        print_success(f"Switched to model: {ctx['model']}")
    else:
        # List models
        try:
            models = client.list_models()
            if not models:
                print_warning("No models found. Pull one with: ollama pull <model>")
            else:
                print_info("Available models:")
                for m in models:
                    marker = " ← current" if m == ctx["model"] else ""
                    print_info(f"  {m}{marker}")
        except Exception as e:
            from marvin.render import print_error
            print_error(str(e))
    return CommandResult()


def _cmd_notes(args: str, ctx: dict) -> CommandResult:
    subcmd = args.strip().lower()

    if subcmd == "create":
        from datetime import date
        content = NOTES_SCAFFOLD.format(date=date.today().isoformat())
        save_notes(content)
        print_success(f"Created {NOTES_FILE}")
        # Reload into context
        ctx["conversation"].update_notes(content)
        ctx["status_bar"].notes_loaded = True
        return CommandResult()

    if subcmd == "update":
        current = load_notes()
        if current is None:
            print_warning(f"No {NOTES_FILE} found. Use /notes create first.")
            return CommandResult()
        prompt = NOTES_UPDATE_PROMPT.format(current_notes=current)
        return CommandResult(send_to_model=prompt, callback="notes_update")

    if subcmd == "reload":
        content = load_notes()
        if content is None:
            print_warning(f"No {NOTES_FILE} found.")
        else:
            ctx["conversation"].update_notes(content)
            ctx["status_bar"].notes_loaded = True
            print_success(f"Reloaded {NOTES_FILE}")
        return CommandResult()

    # Default: show contents
    content = load_notes()
    if content is None:
        print_warning(f"No {NOTES_FILE} found. Use /notes create to start one.")
    else:
        render_markdown(content)
    return CommandResult()


def _cmd_marv(args: str, ctx: dict) -> CommandResult:
    subcmd = args.strip().lower()

    # /marv create <description> — generate persona from description
    if subcmd.startswith("create "):
        description = args[len("create "):].strip()
        model = ctx.get("model", "llama3.2")
        prompt = MARV_GENERATE_PROMPT.format(description=description, model=model)
        return CommandResult(send_to_model=prompt, callback="marv_create")

    if subcmd == "create":
        # No description — scaffold a basic template
        model = ctx.get("model", "llama3.2")
        content = MARV_SCAFFOLD.format(model=model)
        from pathlib import Path
        Path(MARV_FILE).write_text(content)
        result = load_marv()
        if result:
            config, prompt = result
            ctx["conversation"].update_system_prompt(prompt)
            ctx["status_bar"].marv_loaded = True
        print_success(f"Created {MARV_FILE} (basic template — edit it or use /marv create <description>)")
        return CommandResult()

    if subcmd == "edit":
        import os
        import subprocess
        from pathlib import Path
        p = Path(MARV_FILE)
        if not p.exists():
            print_warning(f"No {MARV_FILE} found. Use /marv create first.")
            return CommandResult()
        editor = os.environ.get("EDITOR", "/usr/bin/editor")
        subprocess.call([editor, str(p)])
        # Auto-reload after editing
        result = load_marv()
        if result:
            config, prompt = result
            ctx["conversation"].update_system_prompt(prompt)
            if "model" in config:
                ctx["model"] = config["model"]
                ctx["status_bar"].model = ctx["model"]
            ctx["status_bar"].marv_loaded = True
            print_success(f"Reloaded {MARV_FILE}")
        return CommandResult()

    if subcmd == "reload":
        result = load_marv()
        if result is None:
            print_warning(f"No {MARV_FILE} found.")
        else:
            config, prompt = result
            ctx["conversation"].update_system_prompt(prompt)
            if "model" in config:
                ctx["model"] = config["model"]
                ctx["status_bar"].model = ctx["model"]
            ctx["status_bar"].marv_loaded = True
            print_success(f"Reloaded {MARV_FILE}")
        return CommandResult()

    # Default: show contents
    from pathlib import Path
    p = Path(MARV_FILE)
    if not p.exists():
        print_warning(f"No {MARV_FILE} found. Use /marv create to start one.")
    else:
        render_markdown(p.read_text())
    return CommandResult()
