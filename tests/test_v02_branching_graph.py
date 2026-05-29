from __future__ import annotations

from pathlib import Path

from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.message_graph_service import MessageGraphService
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


def test_fork_branch_log_diff_and_context_preview(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    graph = MessageGraphService(connection)

    main = branch_manager.get_main_branch_row()
    assert main is not None
    main_id = int(main["id"])

    graph.append_message_node(main_id, "user", "A")
    graph.append_message_node(main_id, "assistant", "B")
    c_id = graph.append_message_node(main_id, "user", "C")

    jwt_id = graph.create_branch_from_head(
        "jwt",
        title="JWT 分支",
        description="验证从 C fork 出来的上下文隔离。",
    )
    jwt = branch_manager.get_branch_row(jwt_id)
    assert jwt is not None
    assert jwt["parent_id"] == main_id
    assert jwt["fork_node_id"] == c_id
    assert jwt["head_node_id"] == c_id
    assert jwt["is_active"] == 1

    graph.append_message_node(None, "assistant", "D")
    graph.append_message_node(jwt_id, "user", "E")

    main_context = graph.build_context(main_id)
    jwt_context = graph.build_context(jwt_id)
    jwt_diff = graph.get_branch_diff(jwt_id)
    jwt_log = graph.get_branch_log(jwt_id)
    preview = graph.get_branch_context_preview(jwt_id)

    assert [message["content"] for message in main_context] == ["A", "B", "C"]
    assert [message["content"] for message in jwt_context] == ["A", "B", "C", "D", "E"]
    assert [node.content for node in jwt_diff] == ["D", "E"]
    assert [node.content for node in jwt_log] == ["A", "B", "C", "D", "E"]
    assert "消息数量：5" in preview
    assert "起点：节点" in preview
    assert "终点：节点" in preview
    assert "E" in preview

    branch_manager.switch_branch(main_id)
    main = branch_manager.get_main_branch_row()
    assert main is not None
    assert main["head_node_id"] == c_id
    assert [message["content"] for message in graph.build_context(main_id)] == ["A", "B", "C"]


def test_append_message_node_rejects_unknown_role(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    graph = MessageGraphService(connection)

    try:
        graph.append_message_node(None, "tool", "not allowed")
    except ValueError as exc:
        assert "role must be one of" in str(exc)
    else:
        raise AssertionError("append_message_node should reject unsupported roles")


def test_v02_keeps_notes_and_summaries_working(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    graph = MessageGraphService(connection)
    note_manager = NoteManager(connection)
    summary_manager = SummaryManager(connection)

    graph.append_message_node(None, "user", "A")
    jwt_id = graph.create_branch_from_head("jwt", title="JWT 分支")
    graph.append_message_node(jwt_id, "assistant", "D")

    note_result = note_manager.save_note("JWT 分支笔记仍然可用。", jwt_id)
    summary_result = summary_manager.merge_summary_to_main(jwt_id, "JWT 摘要仍然可用。")

    assert "✅ 已保存笔记" in note_result
    assert "JWT 分支笔记仍然可用。" in note_manager.get_branch_notes(jwt_id)
    assert summary_result == f"✅ 已将分支 {jwt_id}：JWT 分支 的摘要合并到主线"
    assert "JWT 摘要仍然可用。" in summary_manager.list_main_summaries()
    assert "当前分支：主线" in branch_manager.get_current_branch()
