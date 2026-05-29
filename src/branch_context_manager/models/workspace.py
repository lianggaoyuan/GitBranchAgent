"""Workspace data model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Workspace:
    id: int
    name: str
    description: str | None
    model_config_id: int | None
    created_at: str | None = None
    updated_at: str | None = None
