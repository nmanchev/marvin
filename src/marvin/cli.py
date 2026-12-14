from prompt_toolkit import PromptSession
from prompt_toolkit.key_binding import KeyBindings
from rich.console import Console

from marvin import __version__
from marvin.chat import Conversation
from marvin.client import OllamaClient, OllamaError
from marvin.commands import parse_command, handle_command, NOTES_UPDATE_PROMPT
from marvin.config import (
    load_marv, load_notes, save_notes, save_marv_field, generate_diff,
    MARV_FILE, NON_OPTION_KEYS,
)
from marvin.render import (
    stream_and_render, render_markdown,
    print_info, print_warning, print_error, print_success,
)
from marvin.status import StatusBar

console = Console()

LOGO = r"""
[bold cyan]███╗   ███╗ █████╗ ██████╗ ██╗   ██╗██╗███╗   ██╗
████╗ ████║██╔══██╗██╔══██╗██║   ██║██║████╗  ██║
██╔████╔██║███████║██████╔╝██║   ██║██║██╔██╗ ██║
██║╚██╔╝██║██╔══██║██╔══██╗╚██╗ ██╔╝██║██║╚██╗██║
██║ ╚═╝ ██║██║  ██║██║  ██║ ╚████╔╝ ██║██║ ╚████║
╚═╝     ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚═╝  ╚═══╝[/bold cyan]
"""


def select_model(client: OllamaClient) -> str | None:
    """Prompt user to select a model from available Ollama models."""
    try:
        models = client.list_models()
    except OllamaError as e:
        print_error(str(e))
        return None

    if not models:
        print_warning("No models found. Pull one with: ollama pull <model>")
        return None

    print_info("Available models:")
    for i, m in enumerate(models, 1):
        print_info(f"  {i}. {m}")

    while True:
        try:
            choice = input("\nSelect a model (number or name): ").strip()
        except (EOFError, KeyboardInterrupt):
            return None

        if not choice:
            continue

        # Try as number
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(models):
                return models[idx]
        except ValueError:
            pass

        # Try as name (exact or partial match)
        for m in models:
            if choice == m or m.startswith(choice):
                return m

        print_warning(f"'{choice}' not found. Try again.")


def main():
    console.print(LOGO)
    console.print(f"[dim]v{__version__}[/dim]\n")

    # Init client
    client = OllamaClient()

    # Load MARV.md
    system_prompt = None
    model = None
    thinking = False
    gen_params = {}
    marv_loaded = False

    marv = load_marv()
    if marv:
        config, system_prompt = marv
        model = config.get("model")
        thinking = bool(config.get("thinking", False))
        gen_params = {"options": {
            k: v for k, v in config.items()
            if k not in NON_OPTION_KEYS and v is not None
        }}
        marv_loaded = True
        console.print("[green]  MARV.md loaded[/green]")
    else:
        console.print(
            "[yellow]  No MARV.md found. "
            "Use /marv create to set up a persona.[/yellow]"
        )

    # Load NOTES.md
    notes = load_notes()
    notes_loaded = False
    if notes:
        notes_loaded = True
        console.print("[green]  NOTES.md loaded[/green]")
    else:
        console.print(
            "[yellow]  No NOTES.md found. "
            "Use /notes create to start tracking work.[/yellow]"
        )

    # Select model if not configured
    if not model:
        model = select_model(client)
        if not model:
            print_error("No model selected. Exiting.")
            return
        if marv_loaded:
            save_marv_field("model", model)

    console.print(f"\n[dim]Model: {model}[/dim]")
    console.print("[dim]Type /help for commands, Ctrl+D to quit[/dim]\n")

    # Init conversation and status bar
    conversation = Conversation(system_prompt=system_prompt, notes=notes)
    status_bar = StatusBar()
    status_bar.model = model
    status_bar.marv_loaded = marv_loaded
    status_bar.notes_loaded = notes_loaded
    status_bar.thinking = thinking

    # App context for commands
    ctx = {
        "client": client,
        "model": model,
        "thinking": thinking,
        "conversation": conversation,
        "status_bar": status_bar,
        "gen_params": gen_params,
    }

    # Set up keybindings for multiline (Shift+Enter = newline, Enter = submit)
    bindings = KeyBindings()

    @bindings.add("escape", "enter")  # Alt+Enter as fallback for multiline
    def _(event):
        event.current_buffer.insert_text("\n")

    session = PromptSession(
        key_bindings=bindings,
        bottom_toolbar=status_bar.toolbar(),
    )

    # Main loop
    while True:
        try:
            user_input = session.prompt("> ").strip()
        except KeyboardInterrupt:
            continue
        except EOFError:
            print_info("\nGoodbye.")
            break

        if not user_input:
            continue

        # Check for slash command
        parsed = parse_command(user_input)
        if parsed:
            cmd, args = parsed
            result = handle_command(cmd, args, ctx)

            if result.quit:
                print_info("Goodbye.")
                break

            if result.send_to_model:
                if result.callback == "marv_create":
                    _handle_marv_create(result.send_to_model, ctx)
                else:
                    _handle_notes_update(result.send_to_model, ctx)

            # Sync model back from context (may have changed via /model)
            model = ctx["model"]
            continue

        # Send to model
        conversation.add_user(user_input)
        status_bar.message_count = conversation.message_count

        try:
            console.print()
            chunks = client.chat(
                model=ctx["model"],
                messages=conversation.get_messages(),
                think=ctx["thinking"],
                **gen_params,
            )
            full_text, metadata = stream_and_render(chunks)
            conversation.add_assistant(full_text)
            status_bar.message_count = conversation.message_count

            if metadata.get("eval_count"):
                status_bar.eval_count = metadata["eval_count"]

            console.print()
        except OllamaError as e:
            print_error(str(e))
            # Remove the user message we just added since it failed
            conversation._messages.pop()
        except KeyboardInterrupt:
            console.print("\n[dim](interrupted)[/dim]\n")


def _handle_notes_update(prompt: str, ctx: dict):
    """Send the notes update prompt to the model and save result."""
    client = ctx["client"]
    model = ctx["model"]

    print_info("Updating NOTES.md...")

    # Build a one-off message list (don't pollute conversation)
    messages = ctx["conversation"].get_messages() + [
        {"role": "user", "content": prompt},
    ]

    try:
        chunks = client.chat(
            model=model,
            messages=messages,
            **ctx["gen_params"],
        )

        new_content = ""
        for chunk in chunks:
            token = chunk.get("message", {}).get("content", "")
            new_content += token

        new_content = new_content.strip() + "\n"
        old_content = load_notes() or ""

        # Show diff
        diff = generate_diff(old_content, new_content)
        console.print()
        console.print("[bold]Changes:[/bold]")
        for line in diff.split("\n"):
            if line.startswith("+"):
                console.print(f"[green]{line}[/green]")
            elif line.startswith("-"):
                console.print(f"[red]{line}[/red]")
            else:
                console.print(f"[dim]{line}[/dim]")

        save_notes(new_content)
        print_success(f"\nNOTES.md updated.")

        # Reload into conversation
        ctx["conversation"].update_notes(new_content)
        ctx["status_bar"].notes_loaded = True

    except OllamaError as e:
        print_error(f"Failed to update notes: {e}")
    except KeyboardInterrupt:
        print_warning("\nNotes update cancelled.")


def _handle_marv_create(prompt: str, ctx: dict):
    """Send persona generation prompt to model and save as MARV.md."""
    from pathlib import Path
    client = ctx["client"]
    model = ctx["model"]

    print_info("Generating MARV.md persona...")

    messages = [{"role": "user", "content": prompt}]

    try:
        chunks = client.chat(model=model, messages=messages, **ctx["gen_params"])

        new_content = ""
        for chunk in chunks:
            token = chunk.get("message", {}).get("content", "")
            new_content += token

        new_content = new_content.strip() + "\n"

        # Write the file
        Path(MARV_FILE).write_text(new_content)

        # Reload into app state
        result = load_marv()
        if result:
            config, system_prompt = result
            ctx["conversation"].update_system_prompt(system_prompt)
            if "model" in config:
                ctx["model"] = config["model"]
                ctx["status_bar"].model = ctx["model"]
            ctx["status_bar"].marv_loaded = True

        # Show what was generated
        console.print()
        render_markdown(new_content)
        print_success(f"\nMARV.md created and loaded.")

    except OllamaError as e:
        print_error(f"Failed to generate persona: {e}")
    except KeyboardInterrupt:
        print_warning("\nPersona generation cancelled.")
