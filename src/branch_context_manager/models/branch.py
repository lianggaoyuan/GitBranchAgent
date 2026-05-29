"""Branch data model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Branch:
    id: int
    workspace_id: int | None
    title: str
    description: str | None
    parent_id: int | None
    status: str
    is_main: bool
    is_active: bool
    fork_node_id: int | None = None
    head_node_id: int | None = None
