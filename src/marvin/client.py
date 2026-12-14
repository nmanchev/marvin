import httpx
from typing import Generator


class OllamaError(Exception):
    pass


class OllamaClient:
    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url

    def list_models(self) -> list[str]:
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=5)
            resp.raise_for_status()
            return [m["name"] for m in resp.json().get("models", [])]
        except httpx.ConnectError:
            raise OllamaError("Cannot connect to Ollama. Is it running?")
        except httpx.HTTPError as e:
            raise OllamaError(f"Ollama API error: {e}")

    def chat(
        self,
        model: str,
        messages: list[dict],
        options: dict | None = None,
        think: bool = False,
    ) -> Generator[dict, None, None]:
        payload = {"model": model, "messages": messages, "stream": True}

        if options:
            payload["options"] = options

        if think:
            payload["think"] = True

        try:
            with httpx.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=None,
            ) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if line:
                        import json
                        chunk = json.loads(line)
                        yield chunk
        except httpx.ConnectError:
            raise OllamaError("Cannot connect to Ollama. Is it running?")
        except httpx.HTTPError as e:
            raise OllamaError(f"Ollama API error: {e}")
