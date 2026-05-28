"""Configuration helpers for Branch Context Manager MCP."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    """Runtime configuration for the local MCP server."""

    database_path: Path = Path("data/branch-context.db")
    export_dir: Path = Path("exports")

