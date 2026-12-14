class Conversation:
    def __init__(self, system_prompt: str | None = None, notes: str | None = None):
        self._system_prompt = system_prompt
        self._notes = notes
        self._messages: list[dict] = []
        self._init_context()

    def _init_context(self):
        self._messages = []
        if self._notes:
            self._messages.append({
                "role": "user",
                "content": f"Current project notes:\n\n{self._notes}",
            })
            self._messages.append({
                "role": "assistant",
                "content": "Understood. I've read the project notes and I'm ready to help.",
            })

    def add_user(self, content: str):
        self._messages.append({"role": "user", "content": content})

    def add_assistant(self, content: str):
        self._messages.append({"role": "assistant", "content": content})

    def get_messages(self) -> list[dict]:
        """Return messages for the API call, with system prompt prepended."""
        msgs = []
        if self._system_prompt:
            msgs.append({"role": "system", "content": self._system_prompt})
        msgs.extend(self._messages)
        return msgs

    def clear(self):
        """Reset conversation but keep system prompt and notes context."""
        self._init_context()

    def update_notes(self, notes: str):
        self._notes = notes
        # Re-init to inject new notes (loses conversation history)
        self._init_context()

    def update_system_prompt(self, prompt: str):
        self._system_prompt = prompt

    @property
    def message_count(self) -> int:
        """Number of user+assistant messages (excluding injected notes context)."""
        offset = 2 if self._notes else 0
        return max(0, len(self._messages) - offset)
