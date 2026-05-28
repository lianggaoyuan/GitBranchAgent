"""SQLite database initialization and connection helpers."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path


DEFAULT_DATABASE_PATH = Path("data/branch-context.db")
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema.sql"


def get_database_path() -> Path:
    """Return the database path configured for this process."""
    return Path(os.getenv("BRANCH_CONTEXT_DB_PATH", DEFAULT_DATABASE_PATH))


def connect(database_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with project defaults."""
    path = database_path or get_database_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(database_path: Path | None = None) -> sqlite3.Connection:
    """Create tables, settings, and the default main branch if needed."""
    connection = connect(database_path)
    schema = SCHEMA_PATH.read_text(encoding="utf-8")

    with connection:
        connection.executescript(schema)
        _run_migrations(connection)
        _ensure_main_branch(connection)
        _reset_active_branch_to_main(connection)

    return connection


def _run_migrations(connection: sqlite3.Connection) -> None:
    """Apply simple forward-only migrations for local SQLite databases."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_branch_id INTEGER,
            target_branch_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (source_branch_id) REFERENCES branches(id) ON DELETE SET NULL,
            FOREIGN KEY (target_branch_id) REFERENCES branches(id)
        )
        """
    )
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
        INSERT INTO settings (key, value, updated_at)
        VALUES ('schema_version', '2', CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET
            value = '2',
            updated_at = CURRENT_TIMESTAMP
        """
    )


def _ensure_main_branch(connection: sqlite3.Connection) -> None:
    main_branch = connection.execute(
        "SELECT id FROM branches WHERE is_main = 1 ORDER BY id LIMIT 1"
    ).fetchone()
    if main_branch is not None:
        return

    connection.execute(
        """
        INSERT INTO branches (title, description, status, is_main, is_active)
        VALUES (?, ?, ?, 1, 1)
        """,
        ("主线", "默认主线分支", "open"),
    )


def _reset_active_branch_to_main(connection: sqlite3.Connection) -> None:
    """Start each MCP server process from the main branch.

    Branches, notes, and summaries are durable project data. The active branch is
    only conversational state, so persisting it across client restarts makes a new
    chat unexpectedly inherit the previous branch.
    """
    main_branch = connection.execute(
        "SELECT id FROM branches WHERE is_main = 1 ORDER BY id LIMIT 1"
    ).fetchone()
    active_id = int(main_branch["id"])
    connection.execute("UPDATE branches SET is_active = 0")
    connection.execute(
        "UPDATE branches SET is_active = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (active_id,),
    )
