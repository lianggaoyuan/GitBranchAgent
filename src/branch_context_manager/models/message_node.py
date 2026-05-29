"""Message graph node data model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MessageNode:
    id: int
    parent_id: int | None
    branch_id: int
    role: str
    content: str
    node_type: str
    metadata: str | None
    created_at: str
    message_type: str = "normal"
    is_starred: bool = False
