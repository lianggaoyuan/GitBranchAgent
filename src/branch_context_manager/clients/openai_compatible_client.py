"""OpenAI-compatible chat completions client."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from branch_context_manager.clients.base import BaseModelClient


class OpenAICompatibleClient(BaseModelClient):
    """Client for OpenAI-compatible /chat/completions APIs."""

    def __init__(self, api_key: str, base_url: str, provider: str = "openai-compatible") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.provider = provider

    def chat(self, messages: list[dict], model: str) -> str:
        if not self.api_key:
            raise ValueError(f"{self.provider} API key is not configured")
        if not model:
            raise ValueError(f"{self.provider} model is not configured")
        if not self.base_url:
            raise ValueError(f"{self.provider} base_url is not configured")

        body = json.dumps(
            {
                "model": model,
                "messages": self._normalize_messages(messages),
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "authorization": f"Bearer {self.api_key}",
                "content-type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"{self.provider} API error: HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"{self.provider} connection failed: {exc.reason}") from exc

        choices = payload.get("choices", [])
        if not choices:
            return ""
        message = choices[0].get("message", {})
        content = message.get("content", "")
        if isinstance(content, list):
            return "\n".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict) and part.get("text")
            ).strip()
        return str(content).strip()

    @staticmethod
    def _normalize_messages(messages: list[dict]) -> list[dict[str, str]]:
        normalized: list[dict[str, str]] = []
        for message in messages:
            role = str(message.get("role", "user"))
            content = str(message.get("content", ""))
            if role in {"user", "assistant", "system"}:
                normalized.append({"role": role, "content": content})
                continue
            if role == "summary":
                normalized.append({"role": "system", "content": f"Merge summary:\n{content}"})
                continue
            normalized.append({"role": "user", "content": content})
        return normalized
