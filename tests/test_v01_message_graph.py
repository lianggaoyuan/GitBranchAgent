from __future__ import annotations

import sqlite3
from pathlib import Path

from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.message_graph_service import MessageGraphService
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


def test_message_graph_appends_and_builds_context(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    graph = MessageGraphService(connection)

    main = branch_manager.get_main_branch_row()
    assert main is not None
    main_id = int(main["id"])

    first_id = graph.append_message(main_id, "user", "A")
    second_id = graph.append_message(main_id, "assistant", "B")
    third_id = graph.append_message(main_id, "user", "C")

    main = branch_manager.get_main_branch_row()
    head = graph.get_branch_head(main_id)
    context = graph.build_context(main_id)
    chain = graph.get_ancestor_chain(third_id)

    assert main is not None
    assert main["head_node_id"] == third_id
    assert head is not None
    assert head.id == third_id
    assert [node.id for node in chain] == [first_id, second_id, third_id]
    assert [node.parent_id for node in chain] == [None, first_id, second_id]
    assert context == [
        {"role": "user", "content": "A"},
        {"role": "assistant", "content": "B"},
        {"role": "user", "content": "C"},
    ]


def test_message_graph_migration_preserves_notes_and_summaries(tmp_path: Path) -> None:
    database_path = tmp_path / "v2.db"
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
        CREATE TABLE summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_branch_id INTEGER,
            target_branch_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO settings (key, value) VALUES ('schema_version', '2');
        INSERT INTO branches (title, description, status, is_main, is_active)
        VALUES ('主线', '默认主线分支', 'open', 1, 1);
        INSERT INTO branches (title, description, parent_id, status, is_main, is_active)
        VALUES ('旧分支', '旧库数据', 1, 'open', 0, 0);
        INSERT INTO notes (branch_id, content, source)
        VALUES (2, '旧笔记仍然存在。', 'manual');
        INSERT INTO summaries (source_branch_id, target_branch_id, content)
        VALUES (2, 1, '旧摘要仍然存在。');
        """
    )
    connection.close()

    migrated = initialize_database(database_path)
    initialize_database(database_path).close()

    branch_columns = {
        row["name"] for row in migrated.execute("PRAGMA table_info(branches)").fetchall()
    }
    tables = {
        row["name"]
        for row in migrated.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    version = migrated.execute(
        "SELECT value FROM settings WHERE key = 'schema_version'"
    ).fetchone()["value"]

    assert {"fork_node_id", "head_node_id"} <= branch_columns
    assert "message_nodes" in tables
    assert version == "9"

    note_manager = NoteManager(migrated)
    summary_manager = SummaryManager(migrated)

    assert "旧笔记仍然存在。" in note_manager.get_branch_notes(2)
    assert "旧摘要仍然存在。" in summary_manager.list_main_summaries()


def test_notes_and_summaries_work_after_message_graph_upgrade(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    summary_manager = SummaryManager(connection)
    graph = MessageGraphService(connection)

    branch_manager.create_branch("DAG 验证")
    graph.append_message(2, "user", "A")
    note_result = note_manager.save_note("notes 功能仍然可用。", 2)
    summary_result = summary_manager.merge_summary_to_main(2, "summaries 功能仍然可用。")

    assert "✅ 已保存笔记" in note_result
    assert "notes 功能仍然可用。" in note_manager.get_branch_notes(2)
    assert summary_result == "✅ 已将分支 2：DAG 验证 的摘要合并到主线"
    assert "summaries 功能仍然可用。" in summary_manager.list_main_summaries()
