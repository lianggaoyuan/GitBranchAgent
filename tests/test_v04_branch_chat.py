from __future__ import annotations

from pathlib import Path

from branch_context_manager.clients.base import BaseModelClient
from branch_context_manager.clients.factory import ModelClientFactory
from branch_context_manager.core.branch_chat_service import BranchChatService
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.message_graph_service import MessageGraphService
from branch_context_manager.core.model_provider_service import ModelProviderService
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


class RecordingClient(BaseModelClient):
    last_messages: list[dict] = []
    replies: list[str] = []

    def chat(self, messages: list[dict], model: str) -> str:
        self.__class__.last_messages = [dict(message) for message in messages]
        reply = f"test reply from {model}: {len(messages)} message(s)"
        self.__class__.replies.append(reply)
        return reply


def test_branch_chat_uses_isolated_branch_context(tmp_path: Path, monkeypatch) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    graph = MessageGraphService(connection)
    model_service = ModelProviderService(connection)
    chat_service = BranchChatService(connection)

    model_service.set_model_provider("anthropic", "claude-test-model")
    model_service.set_model_api_key("anthropic", "sk-ant-test-secret-abcd")
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": RecordingClient(),
    )
    main = branch_manager.get_main_branch_row()
    assert main is not None
    main_id = int(main["id"])

    chat_service.branch_chat("A")
    chat_service.branch_chat("B")

    jwt_id = graph.create_branch_from_head("jwt", title="JWT 分支")
    jwt_result = chat_service.branch_chat("D")
    jwt_messages = RecordingClient.last_messages

    branch_manager.switch_branch(main_id)
    main_head_before_c = graph.get_branch_head(main_id)
    jwt_head_before_c = graph.get_branch_head(jwt_id)
    main_result = chat_service.branch_chat("C")
    main_messages = RecordingClient.last_messages
    jwt_head_after_c = graph.get_branch_head(jwt_id)

    main_context = graph.build_context(main_id)
    jwt_context = graph.build_context(jwt_id)

    assert "assistant：test reply from claude-test-model" in jwt_result
    assert "assistant：test reply from claude-test-model" in main_result
    assert main_head_before_c is not None
    assert jwt_head_before_c is not None
    assert jwt_head_after_c is not None
    assert jwt_head_after_c.id == jwt_head_before_c.id

    main_user_messages = [
        message["content"] for message in main_context if message["role"] == "user"
    ]
    jwt_user_messages = [
        message["content"] for message in jwt_context if message["role"] == "user"
    ]

    assert main_user_messages == ["A", "B", "C"]
    assert "D" not in [message["content"] for message in main_context]
    assert jwt_user_messages == ["A", "B", "D"]
    assert "C" not in [message["content"] for message in jwt_context]

    assert [message["content"] for message in jwt_messages if message["role"] == "user"] == [
        "A",
        "B",
        "D",
    ]
    assert [message["content"] for message in main_messages if message["role"] == "user"] == [
        "A",
        "B",
        "C",
    ]
    assert "D" not in [message["content"] for message in main_messages]


def test_route_user_message_uses_host_model_on_main(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    chat_service = BranchChatService(connection)

    result = chat_service.route_user_message("主线问题")

    assert "当前在主线 [1] 主线" in result
    assert "不要调用 `branch_chat`" in result
    assert "请宿主模型直接回答用户原始消息" in result
    assert "用户原始消息：主线问题" in result


def test_route_user_message_uses_api_model_on_branch(tmp_path: Path, monkeypatch) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    model_service = ModelProviderService(connection)
    chat_service = BranchChatService(connection)

    branch_manager.create_branch("API 分支")
    branch_manager.switch_branch(2)
    model_service.set_model_provider("anthropic", "claude-test-model")
    model_service.set_model_api_key("anthropic", "sk-ant-test-secret-abcd")
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": RecordingClient(),
    )

    result = chat_service.route_user_message("分支问题")

    assert "分支 2：API 分支" in result
    assert "assistant：test reply from claude-test-model" in result
    assert [message["content"] for message in RecordingClient.last_messages if message["role"] == "user"] == [
        "分支问题"
    ]


def test_branch_chat_requires_model_configuration(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    chat_service = BranchChatService(connection)

    result = chat_service.branch_chat("hello")

    assert result == "❌ branch_chat 失败：尚未设置 model_provider。请先调用 set_model_provider。"


def test_branch_chat_requires_api_key(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)
    chat_service = BranchChatService(connection)

    model_service.set_model_provider("anthropic", "claude-test-model")
    result = chat_service.branch_chat("hello")

    assert result == "❌ branch_chat 失败：尚未设置 API Key。Lite 功能仍可继续使用。"


def test_branch_chat_rejects_empty_message(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)
    chat_service = BranchChatService(connection)

    model_service.set_model_provider("anthropic", "claude-test-model")
    model_service.set_model_api_key("anthropic", "sk-ant-test-secret-abcd")
    result = chat_service.branch_chat("   ")

    assert result == "❌ branch_chat 失败：message 不能为空。"


def test_branch_chat_model_failure_preserves_user_message_and_records_error(
    tmp_path: Path,
    monkeypatch,
) -> None:
    class FailingClient(BaseModelClient):
        def chat(self, messages: list[dict], model: str) -> str:
            raise RuntimeError("boom")

    connection = initialize_database(tmp_path / "test.db")
    graph = MessageGraphService(connection)
    model_service = ModelProviderService(connection)
    chat_service = BranchChatService(connection)

    model_service.set_model_provider("anthropic", "claude-test-model")
    model_service.set_model_api_key("anthropic", "sk-ant-test-secret-abcd")
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": FailingClient(),
    )

    result = chat_service.branch_chat("keep this user message")
    main = graph._get_active_branch()
    assert main is not None
    log = graph.get_branch_log(int(main["id"]))
    context = graph.build_context(int(main["id"]))

    assert result == "❌ branch_chat 模型调用失败：boom"
    assert [message["content"] for message in context] == ["keep this user message"]
    assert log[-1].node_type == "error"
    assert log[-1].role == "system"
    assert "model_error: boom" in log[-1].content


def test_branch_chat_does_not_break_lite_notes_and_summaries(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    summary_manager = SummaryManager(connection)

    branch_manager.create_branch("Lite 仍可用")
    note_result = note_manager.save_note("branch_chat 存在时笔记仍可用。", 2)
    summary_result = summary_manager.merge_summary_to_main(2, "branch_chat 存在时摘要仍可用。")

    assert "✅ 已保存笔记" in note_result
    assert "branch_chat 存在时笔记仍可用。" in note_manager.get_branch_notes(2)
    assert summary_result == "✅ 已将分支 2：Lite 仍可用 的摘要合并到主线"
    assert "branch_chat 存在时摘要仍可用。" in summary_manager.list_main_summaries()
