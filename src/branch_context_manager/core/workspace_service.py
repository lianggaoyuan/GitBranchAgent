"""Workspace management service for BranchFlow."""

from __future__ import annotations

import sqlite3


DEFAULT_WORKSPACE_NAME = "Default Workspace"
DEFAULT_WORKSPACE_DESCRIPTION = "Default workspace for existing GitBranchMCP data."


class WorkspaceService:
    """Manage BranchFlow workspaces and their main branches."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create_workspace(self, name: str, description: str | None = None) -> int:
        name = name.strip()
        if not name:
            raise ValueError("workspace name must not be empty")

        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO workspaces (name, description)
                VALUES (?, ?)
                """,
                (name, description),
            )
            workspace_id = int(cursor.lastrowid)
            self.ensure_main_branch(workspace_id)

        return workspace_id

    def list_workspaces(self) -> list[sqlite3.Row]:
        return self.connection.execute(
            """
            SELECT
                w.*,
                COUNT(b.id) AS branch_count
            FROM workspaces w
            LEFT JOIN branches b ON b.workspace_id = w.id
            GROUP BY w.id
            ORDER BY w.id ASC
            """
        ).fetchall()

    def get_workspace(self, workspace_id: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM workspaces WHERE id = ?",
            (workspace_id,),
        ).fetchone()

    def update_workspace(
        self,
        workspace_id: int,
        name: str | None = None,
        description: str | None = None,
    ) -> sqlite3.Row | None:
        workspace = self.get_workspace(workspace_id)
        if workspace is None:
            return None

        next_name = workspace["name"] if name is None else name.strip()
        if not next_name:
            raise ValueError("workspace name must not be empty")
        next_description = workspace["description"] if description is None else description

        with self.connection:
            self.connection.execute(
                """
                UPDATE workspaces
                SET name = ?, description = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (next_name, next_description, workspace_id),
            )

        return self.get_workspace(workspace_id)

    def delete_workspace(self, workspace_id: int) -> bool:
        workspace = self.get_workspace(workspace_id)
        if workspace is None:
            return False

        default_workspace = self.ensure_default_workspace()
        if int(default_workspace["id"]) == workspace_id:
            raise ValueError("default workspace cannot be deleted")

        active_branch = self.connection.execute(
            """
            SELECT id FROM branches
            WHERE workspace_id = ? AND is_active = 1
            LIMIT 1
            """,
            (workspace_id,),
        ).fetchone()
        default_main = self.ensure_main_branch(int(default_workspace["id"]))

        with self.connection:
            self.connection.execute(
                """
                UPDATE branches
                SET parent_id = NULL
                WHERE workspace_id = ?
                   OR parent_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                """,
                (workspace_id, workspace_id),
            )
            self.connection.execute(
                """
                DELETE FROM notes
                WHERE workspace_id = ?
                   OR branch_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                """,
                (workspace_id, workspace_id),
            )
            self.connection.execute(
                """
                DELETE FROM message_nodes
                WHERE workspace_id = ?
                   OR branch_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                """,
                (workspace_id, workspace_id),
            )
            self.connection.execute(
                """
                DELETE FROM summaries
                WHERE workspace_id = ?
                   OR target_branch_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                   OR source_branch_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                """,
                (workspace_id, workspace_id, workspace_id),
            )
            self.connection.execute(
                """
                DELETE FROM merges
                WHERE workspace_id = ?
                   OR target_branch_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                   OR source_branch_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                """,
                (workspace_id, workspace_id, workspace_id),
            )
            self.connection.execute(
                """
                DELETE FROM branch_references
                WHERE workspace_id = ?
                   OR target_branch_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                   OR source_branch_id IN (SELECT id FROM branches WHERE workspace_id = ?)
                """,
                (workspace_id, workspace_id, workspace_id),
            )
            self.connection.execute("DELETE FROM branches WHERE workspace_id = ?", (workspace_id,))
            self.connection.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,))
            if active_branch is not None:
                self.connection.execute("UPDATE branches SET is_active = 0")
                self.connection.execute(
                    """
                    UPDATE branches
                    SET is_active = 1, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (int(default_main["id"]),),
                )

        return True

    def get_default_workspace(self) -> sqlite3.Row | None:
        return self.connection.execute(
            """
            SELECT * FROM workspaces
            WHERE name = ?
            ORDER BY id
            LIMIT 1
            """,
            (DEFAULT_WORKSPACE_NAME,),
        ).fetchone()

    def ensure_default_workspace(self) -> sqlite3.Row:
        workspace = self.get_default_workspace()
        if workspace is not None:
            return workspace

        with self.connection:
            self.connection.execute(
                """
                INSERT INTO workspaces (name, description)
                VALUES (?, ?)
                """,
                (DEFAULT_WORKSPACE_NAME, DEFAULT_WORKSPACE_DESCRIPTION),
            )

        workspace = self.get_default_workspace()
        if workspace is None:
            raise RuntimeError("failed to create default workspace")
        self.ensure_main_branch(int(workspace["id"]))
        return workspace

    def ensure_main_branch(self, workspace_id: int) -> sqlite3.Row:
        workspace = self.get_workspace(workspace_id)
        if workspace is None:
            raise ValueError(f"workspace {workspace_id} does not exist")

        main_branch = self.connection.execute(
            """
            SELECT * FROM branches
            WHERE workspace_id = ? AND is_main = 1
            ORDER BY id
            LIMIT 1
            """,
            (workspace_id,),
        ).fetchone()
        if main_branch is not None:
            return main_branch

        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO branches (
                    workspace_id, title, description, status, is_main, is_active
                )
                VALUES (?, ?, ?, 'open', 1, 0)
                """,
                (workspace_id, "主线", "默认主线分支"),
            )
            branch_id = int(cursor.lastrowid)

        branch = self.connection.execute(
            "SELECT * FROM branches WHERE id = ?",
            (branch_id,),
        ).fetchone()
        if branch is None:
            raise RuntimeError("failed to create workspace main branch")
        return branch
