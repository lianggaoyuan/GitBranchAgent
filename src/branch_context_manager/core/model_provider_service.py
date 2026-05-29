"""Optional model provider configuration service."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from branch_context_manager.clients.factory import ModelClientFactory


class ModelProviderService:
    """Store model API settings and create test clients on demand."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def set_model_provider(self, provider: str, model: str) -> str:
        provider = provider.strip().lower()
        model = model.strip()
        if not provider:
            return "❌ 设置失败：provider 不能为空。"
        if not model:
            return "❌ 设置失败：model 不能为空。"

        if provider not in ModelClientFactory.SUPPORTED_PROVIDERS and not self._get_env_config().get(
            "base_url"
        ):
            if provider in ModelClientFactory.RESERVED_PROVIDERS:
                return f"❌ 设置失败：provider '{provider}' 已预留但尚未实现。"
            return self._unsupported_provider_message(provider)

        with self.connection:
            self._set_setting("model_provider", provider)
            self._set_setting("model_name", model)

        return f"✅ 已设置模型 provider={provider}, model={model}"

    def set_model_api_key(self, provider: str, api_key: str) -> str:
        provider = provider.strip().lower()
        api_key = api_key.strip()
        if not provider:
            return "❌ 设置失败：provider 不能为空。"
        if not api_key:
            return "❌ 设置失败：api_key 不能为空。"

        if provider not in ModelClientFactory.SUPPORTED_PROVIDERS and not self._get_env_config().get(
            "base_url"
        ):
            if provider in ModelClientFactory.RESERVED_PROVIDERS:
                return f"❌ 设置失败：provider '{provider}' 已预留但尚未实现。"
            return self._unsupported_provider_message(provider)

        with self.connection:
            self._set_setting("model_provider", provider)
            self._set_setting("api_key", api_key)

        return f"✅ 已保存 {provider} API Key：{self.mask_api_key(api_key)}"

    def set_model_config(
        self,
        provider: str,
        model: str,
        base_url: str | None = None,
        api_key: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        workspace_id: int | None = None,
    ) -> dict[str, str]:
        provider = provider.strip().lower()
        model = model.strip()
        base_url = (base_url or "").strip()
        api_key = (api_key or "").strip()

        if not provider:
            raise ValueError("provider 不能为空")
        if not model:
            raise ValueError("model 不能为空")
        if temperature is not None and temperature < 0:
            raise ValueError("temperature 不能小于 0")
        if max_tokens is not None and max_tokens <= 0:
            raise ValueError("max_tokens 必须大于 0")
        if provider not in ModelClientFactory.SUPPORTED_PROVIDERS and not base_url:
            if provider in ModelClientFactory.RESERVED_PROVIDERS:
                raise ValueError(f"provider '{provider}' 已预留但尚未实现")
            raise ValueError(self._unsupported_provider_message(provider).removeprefix("❌ 设置失败："))

        with self.connection:
            if workspace_id is None:
                self._set_setting("model_provider", provider)
                self._set_setting("model_name", model)
                self._set_setting("model_base_url", base_url)
                if api_key:
                    self._set_setting("api_key", api_key)
                if temperature is not None:
                    self._set_setting("temperature", str(temperature))
                if max_tokens is not None:
                    self._set_setting("max_tokens", str(max_tokens))
            else:
                self._set_workspace_model_config(
                    workspace_id,
                    provider,
                    model,
                    base_url,
                    api_key,
                    temperature,
                    max_tokens,
                )

        return self.get_model_config(
            mask_api_key=True,
            include_generation_options=True,
            workspace_id=workspace_id,
        )

    def get_model_status(self) -> str:
        config = self.get_model_config()
        provider = config["provider"]
        model = config["model"]
        api_key = config["api_key"]
        base_url = config["base_url"]
        key_status = self.mask_api_key(api_key) if api_key else "未设置"
        mode = "API Mode 可用" if provider and model and api_key else "Lite Mode"

        lines = [
            "模型配置状态：",
            f"- mode: {mode}",
            f"- provider: {provider or '未设置'}",
            f"- model: {model or '未设置'}",
            f"- base_url: {base_url or '未设置'}",
            f"- api_key: {key_status}",
            "- LiteBranchMCP 功能不依赖 API Key。",
        ]
        return "\n".join(lines)

    def test_model_connection(self) -> str:
        config = self.get_model_config()
        provider = config["provider"]
        model = config["model"]
        api_key = config["api_key"]
        base_url = config["base_url"]

        if not provider:
            return "❌ 测试失败：尚未设置 model_provider。"
        if not model:
            return "❌ 测试失败：尚未设置 model_name。"
        if not api_key:
            return "❌ 测试失败：尚未设置 API Key。Lite 功能仍可继续使用。"

        try:
            client = (
                ModelClientFactory.create(provider, api_key, base_url)
                if base_url
                else ModelClientFactory.create(provider, api_key)
            )
            response = client.chat(
                [{"role": "user", "content": "ping"}],
                model,
            )
        except ValueError as exc:
            return f"❌ 测试失败：{exc}"
        except RuntimeError as exc:
            return f"❌ 测试失败：{self._redact_secret(str(exc), api_key)}"

        return f"✅ 模型连接测试成功：{response}"

    def get_model_config(
        self,
        mask_api_key: bool = False,
        include_generation_options: bool = False,
        workspace_id: int | None = None,
        include_scope: bool = False,
    ) -> dict[str, str]:
        env_config = self._get_env_config()
        sqlite_provider = self._get_setting("model_provider")
        workspace_config = self._get_workspace_model_config(workspace_id)
        provider = env_config.get("provider") or workspace_config.get("provider") or sqlite_provider
        api_key = self._resolve_env_api_key(provider, env_config)
        if not api_key and workspace_config.get("api_key"):
            api_key = workspace_config["api_key"]
        if not api_key:
            api_key = self._get_setting("api_key")
        base_url = env_config.get("base_url") or self._get_setting("model_base_url")
        if not env_config.get("base_url") and workspace_config.get("base_url"):
            base_url = workspace_config["base_url"]

        config = {
            "provider": provider,
            "model": env_config.get("model") or workspace_config.get("model") or self._get_setting("model_name"),
            "api_key": self.mask_api_key(api_key) if mask_api_key else api_key,
            "base_url": base_url,
        }
        if include_generation_options:
            config["temperature"] = workspace_config.get("temperature") or self._get_setting("temperature")
            config["max_tokens"] = workspace_config.get("max_tokens") or self._get_setting("max_tokens")
        if include_scope or include_generation_options or workspace_id is not None:
            config["scope"] = "workspace" if workspace_config else "global"
        return config

    def _get_workspace_model_config(self, workspace_id: int | None) -> dict[str, str]:
        if workspace_id is None:
            return {}
        row = self.connection.execute(
            """
            SELECT provider, model, base_url, api_key, temperature, max_tokens
            FROM workspace_model_configs
            WHERE workspace_id = ?
            """,
            (workspace_id,),
        ).fetchone()
        if row is None:
            return {}
        return {
            "provider": row["provider"] or "",
            "model": row["model"] or "",
            "base_url": row["base_url"] or "",
            "api_key": row["api_key"] or "",
            "temperature": row["temperature"] or "",
            "max_tokens": row["max_tokens"] or "",
        }

    def _set_workspace_model_config(
        self,
        workspace_id: int,
        provider: str,
        model: str,
        base_url: str,
        api_key: str,
        temperature: float | None,
        max_tokens: int | None,
    ) -> None:
        existing = self._get_workspace_model_config(workspace_id)
        next_api_key = api_key or existing.get("api_key", "")
        self.connection.execute(
            """
            INSERT INTO workspace_model_configs (
                workspace_id,
                provider,
                model,
                base_url,
                api_key,
                temperature,
                max_tokens,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(workspace_id) DO UPDATE SET
                provider = excluded.provider,
                model = excluded.model,
                base_url = excluded.base_url,
                api_key = excluded.api_key,
                temperature = excluded.temperature,
                max_tokens = excluded.max_tokens,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                workspace_id,
                provider,
                model,
                base_url,
                next_api_key,
                str(temperature) if temperature is not None else existing.get("temperature", ""),
                str(max_tokens) if max_tokens is not None else existing.get("max_tokens", ""),
            ),
        )

    @staticmethod
    def mask_api_key(api_key: str) -> str:
        if not api_key:
            return "未设置"
        if len(api_key) <= 8:
            return f"{api_key[:2]}****"

        prefix = api_key[:7] if api_key.startswith("sk-ant-") else api_key[:4]
        suffix = api_key[-4:]
        return f"{prefix}****{suffix}"

    def _get_setting(self, key: str) -> str:
        row = self.connection.execute(
            "SELECT value FROM settings WHERE key = ?",
            (key,),
        ).fetchone()
        if row is None:
            return ""
        return row["value"]

    def _resolve_api_key(self, provider: str, env_config: dict[str, str]) -> str:
        return self._resolve_env_api_key(provider, env_config) or self._get_setting("api_key")

    @staticmethod
    def _resolve_env_api_key(provider: str, env_config: dict[str, str]) -> str:
        if env_config.get("api_key"):
            return env_config["api_key"]
        if env_config.get("openai_compatible_api_key"):
            return env_config["openai_compatible_api_key"]
        if provider == "anthropic" and env_config.get("anthropic_api_key"):
            return env_config["anthropic_api_key"]
        if provider in {"qwen", "dashscope"} and env_config.get("dashscope_api_key"):
            return env_config["dashscope_api_key"]
        return ""

    @staticmethod
    def _get_env_config() -> dict[str, str]:
        dotenv = ModelProviderService._read_dotenv()
        return {
            "provider": (
                os.getenv("GITBRANCHMCP_MODEL_PROVIDER")
                or dotenv.get("GITBRANCHMCP_MODEL_PROVIDER", "")
            ).strip().lower(),
            "model": (
                os.getenv("GITBRANCHMCP_MODEL_NAME")
                or dotenv.get("GITBRANCHMCP_MODEL_NAME", "")
            ).strip(),
            "api_key": (
                os.getenv("GITBRANCHMCP_API_KEY")
                or dotenv.get("GITBRANCHMCP_API_KEY", "")
            ).strip(),
            "base_url": (
                os.getenv("GITBRANCHMCP_MODEL_BASE_URL")
                or dotenv.get("GITBRANCHMCP_MODEL_BASE_URL", "")
                or os.getenv("OPENAI_COMPATIBLE_BASE_URL")
                or dotenv.get("OPENAI_COMPATIBLE_BASE_URL", "")
            ).strip(),
            "openai_compatible_api_key": (
                os.getenv("OPENAI_COMPATIBLE_API_KEY")
                or dotenv.get("OPENAI_COMPATIBLE_API_KEY", "")
            ).strip(),
            "anthropic_api_key": (
                os.getenv("ANTHROPIC_API_KEY")
                or dotenv.get("ANTHROPIC_API_KEY", "")
            ).strip(),
            "dashscope_api_key": (
                os.getenv("DASHSCOPE_API_KEY")
                or dotenv.get("DASHSCOPE_API_KEY", "")
            ).strip(),
        }

    @staticmethod
    def _read_dotenv() -> dict[str, str]:
        path = Path.cwd() / ".env"
        if not path.exists():
            return {}

        values: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                values[key] = value
        return values

    def _set_setting(self, key: str, value: str) -> None:
        self.connection.execute(
            """
            INSERT INTO settings (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = CURRENT_TIMESTAMP
            """,
            (key, value),
        )

    @staticmethod
    def _redact_secret(message: str, secret: str) -> str:
        if not secret:
            return message
        return message.replace(secret, ModelProviderService.mask_api_key(secret))

    @staticmethod
    def _unsupported_provider_message(provider: str) -> str:
        supported = ", ".join(sorted(ModelClientFactory.SUPPORTED_PROVIDERS))
        reserved = ", ".join(sorted(ModelClientFactory.RESERVED_PROVIDERS))
        return (
            f"❌ 设置失败：不支持 provider '{provider}'。"
            f"当前支持：{supported}；预留：{reserved}。"
            "其他 OpenAI-compatible provider 请在 .env 设置 GITBRANCHMCP_MODEL_BASE_URL。"
        )
