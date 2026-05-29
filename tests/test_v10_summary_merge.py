from __future__ import annotations

from pathlib import Path

from branch_context_manager.clients.base import BaseModelClient
from branch_context_manager.clients.factory import ModelClientFactory
from branch_context_manager.core.branch_chat_service import BranchChatService
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.export_manager import ExportManager
from branch_context_manager.core.message_graph_service import MessageGraphService
from branch_context_manager.core.merge_service import MergeService
from branch_context_manager.core.model_provider_service import ModelProviderService
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


class TestSummaryClient(BaseModelClient):
    def chat(self, messages: list[dict], model: str) -> str:
        return f"test summary from {model}: {len(messages)} message(s)"


def test_summary_merge_keeps_main_context_isolated_and_records_history(
    tmp_path: Path,
    monkeypatch,
) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    graph = MessageGraphService(connection)
    model_service = ModelProviderService(connection)
    chat_service = BranchChatService(connection)
    merge_service = MergeService(connection)
    export_manager = ExportManager(connection, tmp_path / "exports")

    model_service.set_model_provider("anthropic", "claude-test-model")
    model_service.set_model_api_key("anthropic", "sk-ant-test-secret-abcd")
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": TestSummaryClient(),
    )
    main = branch_manager.get_main_branch_row()
    assert main is not None
    main_id = int(main["id"])

    chat_service.branch_chat("A")
    chat_service.branch_chat("B")
    chat_service.branch_chat("C")

    jwt_id = graph.create_branch_from_head("jwt", title="JWT 分支")
    chat_service.branch_chat("D")
    chat_service.branch_chat("E")

    merge_result = merge_service.merge_branch_summary(jwt_id)
    history = merge_service.get_merge_history()
    main_context = graph.build_context(main_id)
    jwt_context = graph.build_context(jwt_id)
    main_log = graph.get_branch_log(main_id)
    merge_node = main_log[-1]

    assert "✅ 已将分支" in merge_result
    assert "merge_node_id=" in merge_result

    main_user_and_summary = [
        message["content"]
        for message in main_context
        if message["role"] in {"user", "summary"}
    ]
    assert main_user_and_summary == [
        "A",
        "B",
        "C",
        "test summary from claude-test-model: 2 message(s)",
    ]
    assert "D" not in [message["content"] for message in main_context]
    assert "E" not in [message["content"] for message in main_context]
    assert "D" in [message["content"] for message in jwt_context]
    assert "E" in [message["content"] for message in jwt_context]

    assert merge_node.node_type == "merge_summary"
    assert merge_node.role == "summary"
    assert merge_node.content == "test summary from claude-test-model: 2 message(s)"

    merge_row = connection.execute("SELECT * FROM merges ORDER BY id DESC LIMIT 1").fetchone()
    assert merge_row is not None
    assert merge_row["source_branch_id"] == jwt_id
    assert merge_row["target_branch_id"] == main_id
    assert merge_row["merge_node_id"] == merge_node.id
    assert merge_row["merge_type"] == "summary"
    assert merge_row["summary"] == merge_node.content

    summary_row = connection.execute(
        "SELECT * FROM summaries WHERE source_branch_id = ? AND target_branch_id = ?",
        (jwt_id, main_id),
    ).fetchone()
    assert summary_row is not None
    assert summary_row["content"] == merge_node.content
    assert branch_manager.get_branch_row(jwt_id)["status"] == "merged"

    assert "JWT 分支" in history
    assert "type=summary" in history
    assert merge_node.content in history

    export_result = export_manager.export_main_markdown()
    main_file = tmp_path / "exports" / "main-decisions.md"
    assert "✅ 已导出 Markdown：" in export_result
    assert main_file.exists()
    exported = main_file.read_text(encoding="utf-8")
    assert "## Merge History" in exported
    assert merge_node.content in exported


def test_summarize_branch_diff_requires_fork_and_model_config(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    merge_service = MergeService(connection)

    result = merge_service.summarize_branch_diff(1)

    assert result == "❌ 摘要失败：分支 1 没有 fork_node_id，无法计算 diff。"


def test_lite_summary_features_still_work_with_merges_table(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    summary_manager = SummaryManager(connection)

    branch_manager.create_branch("Lite 摘要")
    note_result = note_manager.save_note("Lite 笔记仍可用。", 2)
    summary_result = summary_manager.merge_summary_to_main(2, "Lite 摘要仍可用。")

    assert "✅ 已保存笔记" in note_result
    assert "Lite 笔记仍可用。" in note_manager.get_branch_notes(2)
    assert summary_result == "✅ 已将分支 2：Lite 摘要 的摘要合并到主线"
    assert "Lite 摘要仍可用。" in summary_manager.list_main_summaries()
