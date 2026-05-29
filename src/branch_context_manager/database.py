"""SQLite database initialization and connection helpers."""

from __future__ import annotations

import os
import sqlite3
from importlib import resources
from pathlib import Path


DEFAULT_DATABASE_PATH = Path("data/branch-context.db")


def get_database_path() -> Path:
    """Return the database path configured for this process."""
    return Path(os.getenv("BRANCH_CONTEXT_DB_PATH", DEFAULT_DATABASE_PATH))


def connect(database_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with project defaults."""
    path = database_path or get_database_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(
    database_path: Path | None = None,
    reset_active_to_main: bool = True,
) -> sqlite3.Connection:
    """Create tables, settings, workspace metadata, and a default main branch."""
    connection = connect(database_path)
    schema = _read_schema()

    with connection:
        connection.executescript(schema)
        _run_migrations(connection)
        default_workspace_id = _ensure_default_workspace(connection)
        _ensure_main_branch(connection, default_workspace_id)
        if reset_active_to_main:
            _reset_active_branch_to_main(connection, default_workspace_id)

    return connection


def _read_schema() -> str:
    """Read the bundled package schema."""
    return resources.files("branch_context_manager").joinpath("schema.sql").read_text(
        encoding="utf-8"
    )


def _run_migrations(connection: sqlite3.Connection) -> None:
    """Apply simple forward-only migrations for local SQLite databases."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS workspaces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            model_config_id INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_workspaces_default_name
        ON workspaces(name)
        WHERE name = 'Default Workspace'
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS workspace_model_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id INTEGER NOT NULL UNIQUE,
            provider TEXT NOT NULL,
            model TEXT NOT NULL,
            base_url TEXT DEFAULT '',
            api_key TEXT DEFAULT '',
            temperature TEXT DEFAULT '',
            max_tokens TEXT DEFAULT '',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_workspace_model_configs_workspace_id
        ON workspace_model_configs(workspace_id)
        """
    )

    default_workspace_id = _ensure_default_workspace(connection)

    _add_column_if_missing(connection, "branches", "workspace_id", "INTEGER")
    _add_column_if_missing(connection, "branches", "fork_node_id", "INTEGER")
    _add_column_if_missing(connection, "branches", "head_node_id", "INTEGER")
    connection.execute(
        "UPDATE branches SET workspace_id = ? WHERE workspace_id IS NULL",
        (default_workspace_id,),
    )

    _add_column_if_missing(connection, "notes", "workspace_id", "INTEGER")
    _backfill_workspace_from_branch(connection, "notes", "branch_id")

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id INTEGER,
            source_branch_id INTEGER,
            target_branch_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (source_branch_id) REFERENCES branches(id) ON DELETE SET NULL,
            FOREIGN KEY (target_branch_id) REFERENCES branches(id)
        )
        """
    )
    _add_column_if_missing(connection, "summaries", "workspace_id", "INTEGER")
    _backfill_workspace_from_branch(connection, "summaries", "target_branch_id")
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_summaries_source_branch_id
        ON summaries(source_branch_id)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_summaries_target_branch_id
        ON summaries(target_branch_id)
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS merges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id INTEGER,
            source_branch_id INTEGER,
            target_branch_id INTEGER NOT NULL,
            source_head_node_id INTEGER,
            target_base_node_id INTEGER,
            merge_node_id INTEGER,
            summary_message_id INTEGER,
            merge_type TEXT NOT NULL,
            summary TEXT NOT NULL,
            summary_content TEXT,
            status TEXT DEFAULT 'merged',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    _add_column_if_missing(connection, "merges", "workspace_id", "INTEGER")
    _add_column_if_missing(connection, "merges", "summary_message_id", "INTEGER")
    _add_column_if_missing(connection, "merges", "summary_content", "TEXT")
    _add_column_if_missing(connection, "merges", "status", "TEXT DEFAULT 'merged'")
    connection.execute(
        """
        UPDATE merges
        SET summary_message_id = merge_node_id
        WHERE summary_message_id IS NULL AND merge_node_id IS NOT NULL
        """
    )
    connection.execute(
        """
        UPDATE merges
        SET summary_content = summary
        WHERE summary_content IS NULL AND summary IS NOT NULL
        """
    )
    connection.execute("UPDATE merges SET status = 'merged' WHERE status IS NULL")
    _backfill_workspace_from_branch(connection, "merges", "target_branch_id")
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_merges_source_branch_id
        ON merges(source_branch_id)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_merges_target_branch_id
        ON merges(target_branch_id)
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS message_nodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id INTEGER,
            parent_id INTEGER,
            branch_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            node_type TEXT DEFAULT 'message',
            message_type TEXT DEFAULT 'normal',
            is_starred INTEGER DEFAULT 0,
            metadata TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    _add_column_if_missing(connection, "message_nodes", "workspace_id", "INTEGER")
    _add_column_if_missing(
        connection,
        "message_nodes",
        "message_type",
        "TEXT DEFAULT 'normal'",
    )
    _add_column_if_missing(
        connection,
        "message_nodes",
        "is_starred",
        "INTEGER DEFAULT 0",
    )
    _add_column_if_missing(connection, "message_nodes", "metadata", "TEXT")
    _backfill_workspace_from_branch(connection, "message_nodes", "branch_id")
    connection.execute(
        "UPDATE message_nodes SET message_type = 'normal' WHERE message_type IS NULL"
    )
    connection.execute(
        "UPDATE message_nodes SET is_starred = 0 WHERE is_starred IS NULL"
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS branch_references (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id INTEGER NOT NULL,
            source_branch_id INTEGER NOT NULL,
            source_message_id INTEGER NOT NULL,
            target_branch_id INTEGER NOT NULL,
            target_message_id INTEGER NOT NULL,
            quoted_content TEXT NOT NULL,
            user_note TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_message_nodes_parent_id
        ON message_nodes(parent_id)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_message_nodes_branch_id
        ON message_nodes(branch_id)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_branches_fork_node_id
        ON branches(fork_node_id)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_branches_head_node_id
        ON branches(head_node_id)
        """
    )
    connection.execute("DROP INDEX IF EXISTS idx_branches_single_main")
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_branches_workspace_main
        ON branches(workspace_id)
        WHERE is_main = 1
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_branches_workspace_id
        ON branches(workspace_id)
        """
    )
    for table_name in ["notes", "summaries", "merges", "message_nodes"]:
        connection.execute(
            f"""
            CREATE INDEX IF NOT EXISTS idx_{table_name}_workspace_id
            ON {table_name}(workspace_id)
            """
        )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_message_nodes_is_starred
        ON message_nodes(is_starred)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_message_nodes_message_type
        ON message_nodes(message_type)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_branch_references_workspace_id
        ON branch_references(workspace_id)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_branch_references_source_branch_id
        ON branch_references(source_branch_id)
        """
    )
    connection.execute(
        """
        INSERT INTO settings (key, value, updated_at)
        VALUES ('schema_version', '9', CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET
            value = '9',
            updated_at = CURRENT_TIMESTAMP
        """
    )
    _ensure_setting(connection, "store_full_chat_logs", "false")
    _ensure_setting(connection, "model_provider", "")
    _ensure_setting(connection, "model_name", "")
    _ensure_setting(connection, "model_base_url", "")
    _ensure_setting(connection, "api_key", "")
    _ensure_setting(connection, "temperature", "")
    _ensure_setting(connection, "max_tokens", "")


def _ensure_default_workspace(connection: sqlite3.Connection) -> int:
    row = connection.execute(
        """
        SELECT id FROM workspaces
        WHERE name = 'Default Workspace'
        ORDER BY id
        LIMIT 1
        """
    ).fetchone()
    if row is not None:
        return int(row["id"])

    cursor = connection.execute(
        """
        INSERT INTO workspaces (name, description)
        VALUES (?, ?)
        """,
        ("Default Workspace", "Default workspace for existing GitBranchMCP data."),
    )
    return int(cursor.lastrowid)


def _backfill_workspace_from_branch(
    connection: sqlite3.Connection,
    table_name: str,
    branch_column: str,
) -> None:
    connection.execute(
        f"""
        UPDATE {table_name}
        SET workspace_id = (
            SELECT branches.workspace_id
            FROM branches
            WHERE branches.id = {table_name}.{branch_column}
        )
        WHERE workspace_id IS NULL
          AND {branch_column} IS NOT NULL
          AND EXISTS (
              SELECT 1
              FROM branches
              WHERE branches.id = {table_name}.{branch_column}
          )
        """
    )


def _add_column_if_missing(
    connection: sqlite3.Connection,
    table_name: str,
    column_name: str,
    column_definition: str,
) -> None:
    columns = {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    }
    if column_name in columns:
        return

    connection.execute(
        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}"
    )


def _ensure_setting(connection: sqlite3.Connection, key: str, value: str) -> None:
    connection.execute(
        """
        INSERT OR IGNORE INTO settings (key, value, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        """,
        (key, value),
    )


def _ensure_main_branch(connection: sqlite3.Connection, workspace_id: int) -> None:
    main_branch = connection.execute(
        """
        SELECT id FROM branches
        WHERE is_main = 1 AND workspace_id = ?
        ORDER BY id
        LIMIT 1
        """,
        (workspace_id,),
    ).fetchone()
    if main_branch is not None:
        return

    connection.execute(
        """
        INSERT INTO branches (
            workspace_id, title, description, status, is_main, is_active
        )
        VALUES (?, ?, ?, ?, 1, 1)
        """,
        (workspace_id, "主线", "默认主线分支", "open"),
    )


def _reset_active_branch_to_main(
    connection: sqlite3.Connection,
    workspace_id: int,
) -> None:
    """Start each MCP server process from the main branch.

    Branches, notes, and summaries are durable project data. The active branch is
    only conversational state, so persisting it across client restarts makes a new
    chat unexpectedly inherit the previous branch.
    """
    main_branch = connection.execute(
        """
        SELECT id FROM branches
        WHERE is_main = 1 AND workspace_id = ?
        ORDER BY id
        LIMIT 1
        """,
        (workspace_id,),
    ).fetchone()
    active_id = int(main_branch["id"])
    connection.execute("UPDATE branches SET is_active = 0")
    connection.execute(
        "UPDATE branches SET is_active = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (active_id,),
    )
