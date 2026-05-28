"""Backward-compatible database helper imports."""

from branch_context_manager.database import connect, get_database_path, initialize_database

__all__ = ["connect", "get_database_path", "initialize_database"]
