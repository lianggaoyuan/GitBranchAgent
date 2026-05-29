"""Anthropic model client."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from branch_context_manager.clients.base import BaseModelClient


class AnthropicClient(BaseModelClient):
    """Small Anthropic Messages API client using the Python standard library."""

    API_URL = "https://api.anthropic.com/v1/messages"
    API_VERSION = "2023-06-01"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def chat(self, messages: list[dict], model: str) -> str:
        if not self.api_key:
            raise ValueError("Anthropic API key is not configured")
        if not model:
            raise ValueError("Anthropic model is not configured")

        body = json.dumps(
            {
                "model": model,
                "max_tokens": 64,
                "messages": self._normalize_messages(messages),
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            self.API_URL,
            data=body,
            headers={
                "anthropic-version": self.API_VERSION,
                "content-type": "application/json",
                "x-api-key": self.api_key,
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Anthropic API error: HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Anthropic connection failed: {exc.reason}") from exc

        blocks = payload.get("content", [])
        text_parts = [
            block.get("text", "")
            for block in blocks
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        return "\n".join(part for part in text_parts if part).strip()

    @staticmethod
    def _normalize_messages(messages: list[dict]) -> list[dict[str, str]]:
        normalized: list[dict[str, str]] = []
        for message in messages:
            role = str(message.get("role", "user"))
            content = str(message.get("content", ""))
            if role == "assistant":
                normalized.append({"role": "assistant", "content": content})
                continue
            if role == "summary":
                content = f"Merge summary:\n{content}"
            elif role == "system":
                content = f"System context:\n{content}"
            normalized.append({"role": "user", "content": content})
        return normalized
