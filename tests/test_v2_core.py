from __future__ import annotations

import sqlite3
from pathlib import Path

from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.export_manager import ExportManager
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


def test_merge_summary_to_main_and_list_history(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    summary_manager = SummaryManager(connection)
    branch_manager.create_branch("JWT 鉴权")
    branch_manager.switch_branch(2)

    result = summary_manager.merge_summary_to_main(2, "JWT 适合无状态 API 鉴权。")
    history = summary_manager.list_main_summaries()
    branch = branch_manager.get_branch_row(2)

    assert result == "✅ 已将分支 2：JWT 鉴权 的摘要合并到主线"
    assert "主线合并历史：共 1 条" in history
    assert "来源：分支 2：JWT 鉴权" in history
    assert "JWT 适合无状态 API 鉴权。" in history
    assert branch is not None
    assert branch["status"] == "merged"
    assert "当前分支：主线" in branch_manager.get_current_branch()


def test_rename_branch(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    branch_manager.create_branch("旧标题")

    result = branch_manager.rename_branch(2, "新标题")
    main_result = branch_manager.rename_branch(1, "新主线")

    assert result == "✅ 已将分支 2 重命名为：新标题"
    assert "新标题" in branch_manager.list_branches()
    assert main_result == "❌ 重命名失败：主线不能重命名。"


def test_delete_branch_and_switch_back_to_main(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    branch_manager.create_branch("临时分支")
    branch_manager.switch_branch(2)
    note_manager.save_note("这条笔记会随分支删除。")

    result = branch_manager.delete_branch(2)

    assert result == "✅ 已删除分支 2：临时分支，当前分支已切回主线。"
    assert "当前分支：主线" in branch_manager.get_current_branch()
    assert branch_manager.get_branch_row(2) is None
    note_count = connection.execute("SELECT COUNT(*) AS count FROM notes").fetchone()["count"]
    assert note_count == 0


def test_cannot_delete_main_branch(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)

    result = branch_manager.delete_branch(1)

    assert result == "❌ 删除失败：主线不能删除。"
    assert branch_manager.get_branch_row(1) is not None


def test_export_branch_and_main_markdown(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    summary_manager = SummaryManager(connection)
    export_manager = ExportManager(connection, tmp_path / "exports")

    branch_manager.create_branch("JWT 鉴权")
    branch_manager.switch_branch(2)
    note_manager.save_note("JWT 适合无状态 API 鉴权。")
    summary_manager.merge_summary_to_main(2, "采用 JWT 作为 API 鉴权方案。")

    branch_result = export_manager.export_branch_markdown(2)
    main_result = export_manager.export_main_markdown()

    branch_file = tmp_path / "exports" / "branch-2-JWT-鉴权.md"
    main_file = tmp_path / "exports" / "main-decisions.md"
    assert "✅ 已导出 Markdown：" in branch_result
    assert "✅ 已导出 Markdown：" in main_result
    assert branch_file.exists()
    assert main_file.exists()
    assert "JWT 适合无状态 API 鉴权。" in branch_file.read_text(encoding="utf-8")
    assert "采用 JWT 作为 API 鉴权方案。" in main_file.read_text(encoding="utf-8")


def test_v1_database_migrates_to_v2(tmp_path: Path) -> None:
    database_path = tmp_path / "v1.db"
    connection = sqlite3.connect(database_path)
    connection.executescript(
        """
        CREATE TABLE branches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            parent_id INTEGER,
            status TEXT DEFAULT 'open',
            is_main INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            branch_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            source TEXT DEFAULT 'manual',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO settings (key, value) VALUES ('schema_version', '1');
        INSERT INTO branches (title, description, status, is_main, is_active)
        VALUES ('主线', '默认主线分支', 'open', 1, 1);
        """
    )
    connection.close()

    migrated = initialize_database(database_path)

    tables = {
        row["name"]
        for row in migrated.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    version = migrated.execute(
        "SELECT value FROM settings WHERE key = 'schema_version'"
    ).fetchone()["value"]

    assert "summaries" in tables
    assert version == "9"
