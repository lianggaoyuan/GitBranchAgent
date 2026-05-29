from __future__ import annotations

from pathlib import Path

from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.database import initialize_database


def test_initialize_database_creates_main_branch(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    manager = BranchManager(connection)

    result = manager.get_current_branch()

    assert "当前分支：主线" in result
    assert "ID：1" in result


def test_create_branch(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    manager = BranchManager(connection)

    result = manager.create_branch("JWT 鉴权", "研究 JWT 鉴权方案")

    assert "✅ 已创建分支 2：JWT 鉴权" in result
    assert "route_user_message(message=用户原话)" in result
    assert "JWT 鉴权" in manager.list_branches()


def test_switch_branch(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    manager = BranchManager(connection)
    manager.create_branch("数据库设计")

    result = manager.switch_branch(2)

    assert "✅ 已切换到分支 2：数据库设计" in result
    assert "route_user_message(message=用户原话)" in result
    assert "当前分支：数据库设计" in manager.get_current_branch()


def test_save_and_read_notes(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    branch_manager.create_branch("JWT 鉴权")
    branch_manager.switch_branch(2)

    save_result = note_manager.save_note("JWT 适合无状态 API 鉴权。")
    notes_result = note_manager.get_branch_notes()

    assert "✅ 已保存笔记 1 到分支 2：JWT 鉴权" == save_result
    assert "共有 1 条笔记" in notes_result
    assert "JWT 适合无状态 API 鉴权。" in notes_result


def test_data_persists_after_restart(tmp_path: Path) -> None:
    database_path = tmp_path / "test.db"

    first_connection = initialize_database(database_path)
    first_branch_manager = BranchManager(first_connection)
    first_note_manager = NoteManager(first_connection)
    first_branch_manager.create_branch("持久化测试")
    first_branch_manager.switch_branch(2)
    first_note_manager.save_note("重启后应该还能看到这条笔记。")
    first_connection.close()

    second_connection = initialize_database(database_path)
    second_branch_manager = BranchManager(second_connection)
    second_note_manager = NoteManager(second_connection)

    assert "当前分支：主线" in second_branch_manager.get_current_branch()
    assert "重启后应该还能看到这条笔记。" in second_note_manager.get_branch_notes(2)


def test_reset_to_main_keeps_branch_data(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    branch_manager.create_branch("支线状态")
    branch_manager.switch_branch(2)
    note_manager.save_note("这条支线笔记应该保留。")

    result = branch_manager.reset_to_main()

    assert result == "✅ 已切换到分支 1：主线"
    assert "当前分支：主线" in branch_manager.get_current_branch()
    assert "这条支线笔记应该保留。" in note_manager.get_branch_notes(2)
