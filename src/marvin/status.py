from prompt_toolkit.formatted_text import HTML


class StatusBar:
    def __init__(self):
        self.model: str = "no model"
        self.marv_loaded: bool = False
        self.notes_loaded: bool = False
        self.message_count: int = 0
        self.eval_count: int | None = None
        self.thinking: bool = False
        self.tools: bool = True

    def toolbar(self):
        """Returns a callable for prompt_toolkit's bottom_toolbar."""
        def _toolbar():
            marv = "✓ MARV" if self.marv_loaded else "✗ MARV"
            notes = "✓ NOTES" if self.notes_loaded else "✗ NOTES"
            think = "think: ON" if self.thinking else "think: OFF"
            tools = "tools: ON" if self.tools else "tools: OFF"
            tokens = f" │ tokens: {self.eval_count}" if self.eval_count else ""
            return HTML(
                f" <b>{self.model}</b>"
                f" │ {marv} │ {notes}"
                f" │ {think} │ {tools}"
                f" │ msgs: {self.message_count}"
                f"{tokens}"
            )
        return _toolbar
