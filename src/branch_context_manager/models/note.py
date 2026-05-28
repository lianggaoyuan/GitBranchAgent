"""Note data model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Note:
    id: int
    branch_id: int
    content: str
    source: str

