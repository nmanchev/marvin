import sys

from rich.console import Console
from rich.markdown import Markdown

console = Console()


def stream_and_render(chunks) -> tuple[str, dict]:
    """Stream response chunks to terminal, then render final markdown.

    When thinking mode is active, Ollama sends thinking content in a separate
    field. We show a brief indicator but don't dump the thinking text.

    Args:
        chunks: iterator of Ollama response chunks

    Returns:
        (full_text, final_chunk_metadata)
    """
    full_text = ""
    metadata = {}
    was_thinking = False

    for chunk in chunks:
        msg = chunk.get("message", {})

        # Thinking content — just show a one-time indicator
        if msg.get("thinking"):
            if not was_thinking:
                console.print("[dim]thinking...[/dim]", end="")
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

    sys.stdout.write("\n")

    return full_text, metadata


def render_markdown(text: str):
    """Render text as rich markdown."""
    console.print(Markdown(text))


def print_info(text: str):
    console.print(f"[dim]{text}[/dim]")


def print_warning(text: str):
    console.print(f"[yellow]{text}[/yellow]")


def print_error(text: str):
    console.print(f"[red]{text}[/red]")


def print_success(text: str):
    console.print(f"[green]{text}[/green]")
