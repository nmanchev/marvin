import sys

from rich.console import Console
from rich.markdown import Markdown

console = Console()


def stream_and_render(chunks) -> tuple[str, dict, list]:
    """Stream response chunks to terminal, then render final markdown.

    When thinking mode is active, Ollama sends thinking content in a separate
    field. We show a brief indicator but don't dump the thinking text.

    Returns:
        (full_text, final_chunk_metadata, tool_calls)
    """
    full_text = ""
    metadata = {}
    tool_calls = []
    was_thinking = False

    for chunk in chunks:
        msg = chunk.get("message", {})

        # Collect tool calls
        if msg.get("tool_calls"):
            tool_calls.extend(msg["tool_calls"])

        # Thinking content — just show a one-time indicator
        if msg.get("thinking"):
            if not was_thinking:
                console.print("thinking...", style="dim", highlight=False, end="")
                was_thinking = True
            continue

        # Regular content
        token = msg.get("content", "")
        if token:
            if was_thinking:
                # Clear the "thinking..." line before first real token
                sys.stdout.write("\r\033[K")
                was_thinking = False
            sys.stdout.write(token)
            sys.stdout.flush()
            full_text += token

        if chunk.get("done"):
            metadata = chunk

    # Clear thinking indicator if it was never cleared by a text token
    if was_thinking:
        sys.stdout.write("\r\033[K")

    if full_text:
        sys.stdout.write("\n")

    return full_text, metadata, tool_calls


def render_markdown(text: str):
    """Render text as rich markdown."""
    console.print(Markdown(text))


def print_info(text: str):
    console.print(text, style="dim", highlight=False)


def print_warning(text: str):
    console.print(text, style="yellow", highlight=False)


def print_error(text: str):
    console.print(text, style="red", highlight=False)


def print_success(text: str):
    console.print(text, style="green", highlight=False)
