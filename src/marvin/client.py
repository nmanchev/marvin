import json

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
        tools: list | None = None,
    ) -> Generator[dict, None, None]:
        payload = {"model": model, "messages": messages, "stream": True}

        if options:
            payload["options"] = options

        if think:
            payload["think"] = True

        if tools:
            payload["tools"] = tools

        try:
            with httpx.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=None,
            ) as resp:
                if resp.status_code != 200:
                    body = resp.read().decode()
                    try:
                        msg = json.loads(body).get("error", body)
                    except json.JSONDecodeError:
                        msg = body
                    raise OllamaError(msg)
                for line in resp.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        yield chunk
        except httpx.ConnectError:
            raise OllamaError("Cannot connect to Ollama. Is it running?")
        except OllamaError:
            raise
        except httpx.HTTPError as e:
            raise OllamaError(f"Ollama API error: {e}")
