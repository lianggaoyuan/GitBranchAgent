"""Summary data model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Summary:
    id: int
    source_branch_id: int | None
    target_branch_id: int
    content: str
