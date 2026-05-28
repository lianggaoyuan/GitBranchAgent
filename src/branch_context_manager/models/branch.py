"""Branch data model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Branch:
    id: int
    title: str
    description: str | None
    parent_id: int | None
    status: str
    is_main: bool
    is_active: bool

