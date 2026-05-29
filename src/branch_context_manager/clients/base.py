"""Base model client interface."""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseModelClient(ABC):
    """Minimal chat client abstraction for future branch_chat support."""

    @abstractmethod
    def chat(self, messages: list[dict], model: str) -> str:
        """Return a model response for messages."""
