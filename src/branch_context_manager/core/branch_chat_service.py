"""Branch-isolated model chat service."""

from __future__ import annotations

import sqlite3

from branch_context_manager.clients.factory import ModelClientFactory
from branch_context_manager.core.message_graph_service import MessageGraphService
from branch_context_manager.core.model_provider_service import ModelProviderService


class BranchChatService:
    """Chat with a model using only the target branch message context."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.graph = MessageGraphService(connection)
        self.model_provider_service = ModelProviderService(connection)

    def route_user_message(self, message: str) -> str:
        """Route a normal user message based on the active branch.

        Main branch keeps using the host model. Non-main branches use the
        configured API model through branch_chat.
        """
        message = message.strip()
        if not message:
            return "❌ route_user_message 失败：message 不能为空。"

        branch = self._resolve_branch(None)
        if branch is None:
            return "❌ route_user_message 失败：当前没有活跃分支。"

        if branch["is_main"]:
            return (
                f"当前在主线 [{branch['id']}] {branch['title']}。\n"
                "路由结果：不要调用 `branch_chat`；请宿主模型直接回答用户原始消息。\n"
                f"用户原始消息：{message}"
            )

        return self.branch_chat(message, int(branch["id"]))

    def branch_chat(self, message: str, branch_id: int | None = None) -> str:
        try:
            result = self.branch_chat_result(message, branch_id)
        except ValueError as exc:
            return f"❌ branch_chat 失败：{exc}"
        except RuntimeError as exc:
            return f"❌ branch_chat 模型调用失败：{exc}"

        return (
            f"分支 {result['branch_id']}：{result['branch_title']}\n"
            f"HEAD：{result['assistant_message_id']}\n"
            f"assistant：{result['assistant']}"
        )

    def branch_chat_result(
        self,
        message: str,
        branch_id: int | None = None,
    ) -> dict[str, int | str]:
        message = message.strip()
        if not message:
            raise ValueError("message 不能为空。")

        branch = self._resolve_branch(branch_id)
        if branch is None:
            if branch_id is None:
                raise ValueError("当前没有活跃分支。")
            raise ValueError(f"分支 {branch_id} 不存在。")

        target_branch_id = int(branch["id"])
        config = self.model_provider_service.get_model_config(
            workspace_id=int(branch["workspace_id"]) if branch["workspace_id"] is not None else None
        )
        provider = config["provider"]
        model = config["model"]
        api_key = config["api_key"]
        base_url = config["base_url"]

        if not provider:
            raise ValueError("尚未设置 model_provider。请先调用 set_model_provider。")
        if not model:
            raise ValueError("尚未设置 model_name。请先调用 set_model_provider。")
        if provider == "openai-compatible" and not base_url:
            raise ValueError("尚未设置 OpenAI-compatible base_url。请在 .env 设置 GITBRANCHMCP_MODEL_BASE_URL。")
        if provider not in ModelClientFactory.SUPPORTED_PROVIDERS and not base_url:
            raise ValueError(f"不支持 model_provider '{provider}'。")
        if not api_key:
            raise ValueError("尚未设置 API Key。Lite 功能仍可继续使用。")

        try:
            user_message_id = self.graph.append_message_node(target_branch_id, "user", message)
            context = self.graph.build_context(target_branch_id)
            client = (
                ModelClientFactory.create(provider, api_key, base_url)
                if base_url
                else ModelClientFactory.create(provider, api_key)
            )
            assistant_reply = client.chat(messages=context, model=model)
            assistant_message_id = self.graph.append_message_node(
                target_branch_id,
                "assistant",
                assistant_reply,
            )
        except RuntimeError as exc:
            self._record_model_error(target_branch_id, exc, api_key)
            raise RuntimeError(self._redact_secret(str(exc), api_key)) from exc
        except Exception as exc:
            self._record_model_error(target_branch_id, exc, api_key)
            raise RuntimeError(self._redact_secret(str(exc), api_key)) from exc

        branch = self._get_branch(target_branch_id)
        return {
            "branch_id": target_branch_id,
            "branch_title": branch["title"] if branch is not None else "未知",
            "user_message_id": user_message_id,
            "assistant_message_id": assistant_message_id,
            "assistant": assistant_reply,
        }

    def _record_model_error(
        self,
        branch_id: int,
        exc: Exception,
        api_key: str,
    ) -> None:
        error = self._redact_secret(str(exc), api_key)
        self.graph.append_message(branch_id, "system", f"model_error: {error}", "error")

    def _resolve_branch(self, branch_id: int | None) -> sqlite3.Row | None:
        if branch_id is None:
            return self.connection.execute(
                "SELECT * FROM branches WHERE is_active = 1 ORDER BY id LIMIT 1"
            ).fetchone()
        return self._get_branch(branch_id)

    def _get_branch(self, branch_id: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM branches WHERE id = ?",
            (branch_id,),
        ).fetchone()

    @staticmethod
    def _redact_secret(message: str, secret: str) -> str:
        if not secret:
            return message
        return message.replace(secret, ModelProviderService.mask_api_key(secret))
