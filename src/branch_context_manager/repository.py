"""Persistence layer placeholder for future versions.

V1 keeps the persistence logic inside the small branch and note managers so the
code remains easy for beginners to follow.
"""

import sqlite3


class Repository:
    """Repository facade for SQLite-backed branch context state."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
