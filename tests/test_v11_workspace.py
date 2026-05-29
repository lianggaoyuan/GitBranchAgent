from __future__ import annotations

import sqlite3
from pathlib import Path

from branch_context_manager.clients.base import BaseModelClient
from branch_context_manager.clients.factory import ModelClientFactory
from branch_context_manager.core.branch_chat_service import BranchChatService
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.merge_service import MergeService
from branch_context_manager.core.model_provider_service import ModelProviderService
from branch_context_manager.core.workspace_service import WorkspaceService
from branch_context_manager.database import initialize_database


class WorkspaceFlowClient(BaseModelClient):
    def chat(self, messages: list[dict], model: str) -> str:
        return f"workspace reply from {model}: {len(messages)} message(s)"


def test_create_workspace(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    workspace_service = WorkspaceService(connection)

    workspace_id = workspace_service.create_workspace("Client A", "Project workspace")
    workspace = workspace_service.get_workspace(workspace_id)

    assert workspace is not None
    assert workspace["name"] == "Client A"
    assert workspace["description"] == "Project workspace"
    assert workspace["model_config_id"] is None


def test_workspace_creation_auto_creates_main_branch(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    workspace_service = WorkspaceService(connection)
    branch_manager = BranchManager(connection)

    workspace_id = workspace_service.create_workspace("Research")
    main_branch = branch_manager.get_main_branch_row(workspace_id)

    assert main_branch is not None
    assert main_branch["workspace_id"] == workspace_id
    assert main_branch["title"] == "主线"
    assert main_branch["is_main"] == 1


def test_branches_are_isolated_by_workspace(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    workspace_service = WorkspaceService(connection)
    branch_manager = BranchManager(connection)

    alpha_id = workspace_service.create_workspace("Alpha")
    beta_id = workspace_service.create_workspace("Beta")

    branch_manager.create_branch("Alpha Feature", workspace_id=alpha_id)
    branch_manager.create_branch("Beta Feature", workspace_id=beta_id)

    alpha_list = branch_manager.list_branches(alpha_id)
    beta_list = branch_manager.list_branches(beta_id)

    assert "Alpha Feature" in alpha_list
    assert "Beta Feature" not in alpha_list
    assert "Beta Feature" in beta_list
    assert "Alpha Feature" not in beta_list


def test_old_database_migrates_to_default_workspace(tmp_path: Path) -> None:
    database_path = tmp_path / "old.db"
    connection = sqlite3.connect(database_path)
    with connection:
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
            CREATE UNIQUE INDEX idx_branches_single_main
            ON branches(is_main)
            WHERE is_main = 1;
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
            INSERT INTO branches (title, description, status, is_main, is_active)
            VALUES ('主线', '旧主线', 'open', 1, 1);
            INSERT INTO branches (title, description, parent_id, status, is_main, is_active)
            VALUES ('旧分支', '旧数据', 1, 'open', 0, 0);
            INSERT INTO notes (branch_id, content) VALUES (2, '旧笔记');
            INSERT INTO summaries (source_branch_id, target_branch_id, content)
            VALUES (2, 1, '旧摘要');
            """
        )
    connection.close()

    migrated = initialize_database(database_path)
    workspace_service = WorkspaceService(migrated)
    default_workspace = workspace_service.get_default_workspace()

    assert default_workspace is not None
    default_workspace_id = int(default_workspace["id"])
    branches = migrated.execute("SELECT * FROM branches ORDER BY id").fetchall()
    assert [branch["workspace_id"] for branch in branches] == [
        default_workspace_id,
        default_workspace_id,
    ]
    assert migrated.execute("SELECT workspace_id FROM notes WHERE id = 1").fetchone()[
        "workspace_id"
    ] == default_workspace_id
    assert migrated.execute("SELECT workspace_id FROM summaries WHERE id = 1").fetchone()[
        "workspace_id"
    ] == default_workspace_id
    assert migrated.execute(
        "SELECT name FROM sqlite_master WHERE type = 'index' AND name = ?",
        ("idx_branches_single_main",),
    ).fetchone() is None


def test_branch_chat_and_summary_merge_still_work(
    tmp_path: Path,
    monkeypatch,
) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    chat_service = BranchChatService(connection)
    merge_service = MergeService(connection)
    model_service = ModelProviderService(connection)

    model_service.set_model_provider("anthropic", "claude-test-model")
    model_service.set_model_api_key("anthropic", "sk-ant-test-secret-abcd")
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": WorkspaceFlowClient(),
    )

    branch_manager.create_branch("Workspace Chat")
    branch_manager.switch_branch(2)
    chat_result = chat_service.branch_chat("branch question")
    merge_result = merge_service.merge_branch_summary(2, summary="manual workspace merge")

    assert "assistant：workspace reply from claude-test-model" in chat_result
    assert "✅ 已将分支 2：Workspace Chat 的 summary merge 到分支 1：主线" in merge_result
