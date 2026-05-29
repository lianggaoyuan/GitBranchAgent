"""Factory for model clients."""

from __future__ import annotations

from branch_context_manager.clients.anthropic_client import AnthropicClient
from branch_context_manager.clients.base import BaseModelClient
from branch_context_manager.clients.openai_compatible_client import OpenAICompatibleClient


class ModelClientFactory:
    """Create provider-specific model clients."""

    DASHSCOPE_COMPATIBLE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    SUPPORTED_PROVIDERS = {"anthropic", "dashscope", "openai-compatible", "qwen"}
    RESERVED_PROVIDERS = {"gemini"}

    @classmethod
    def create(
        cls,
        provider: str,
        api_key: str = "",
        base_url: str = "",
    ) -> BaseModelClient:
        normalized = provider.strip().lower()
        if normalized == "anthropic":
            return AnthropicClient(api_key)
        if normalized in {"qwen", "dashscope"}:
            return OpenAICompatibleClient(
                api_key,
                base_url or cls.DASHSCOPE_COMPATIBLE_BASE_URL,
                normalized,
            )
        if normalized == "openai-compatible" or base_url:
            return OpenAICompatibleClient(api_key, base_url, normalized or "openai-compatible")
        if normalized in cls.RESERVED_PROVIDERS:
            raise ValueError(f"provider '{normalized}' is reserved but not implemented yet")
        supported = ", ".join(sorted(cls.SUPPORTED_PROVIDERS))
        reserved = ", ".join(sorted(cls.RESERVED_PROVIDERS))
        raise ValueError(
            f"unsupported model provider '{provider}'. Supported: {supported}. "
            f"Reserved: {reserved}. For other providers, set an OpenAI-compatible base_url."
        )
