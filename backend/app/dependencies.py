"""Shared FastAPI dependencies and row serializers."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator

from fastapi import HTTPException, Request

from backend.app.schemas import (
    BranchReferenceResponse,
    BranchResponse,
    MessageResponse,
    WorkspaceResponse,
)


def get_connection(request: Request) -> Generator[sqlite3.Connection, None, None]:
    yield request.app.state.connection


def api_error(status_code: int, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=message)


def workspace_response(row: sqlite3.Row) -> WorkspaceResponse:
    keys = set(row.keys())
    return WorkspaceResponse(
        id=int(row["id"]),
        name=row["name"],
        description=row["description"],
        model_config_id=(
            int(row["model_config_id"]) if row["model_config_id"] is not None else None
        ),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        branch_count=int(row["branch_count"]) if "branch_count" in keys else None,
    )


def branch_response(row: sqlite3.Row) -> BranchResponse:
    return BranchResponse(
        id=int(row["id"]),
        workspace_id=int(row["workspace_id"]) if row["workspace_id"] is not None else None,
        title=row["title"],
        description=row["description"],
        parent_id=int(row["parent_id"]) if row["parent_id"] is not None else None,
        status=row["status"],
        is_main=bool(row["is_main"]),
        is_active=bool(row["is_active"]),
        fork_node_id=int(row["fork_node_id"]) if row["fork_node_id"] is not None else None,
        head_node_id=int(row["head_node_id"]) if row["head_node_id"] is not None else None,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def message_response(row: sqlite3.Row) -> MessageResponse:
    return MessageResponse(
        id=int(row["id"]),
        parent_id=int(row["parent_id"]) if row["parent_id"] is not None else None,
        branch_id=int(row["branch_id"]),
        role=row["role"],
        content=row["content"],
        node_type=row["node_type"],
        message_type=row["message_type"] if "message_type" in row.keys() else "normal",
        is_starred=bool(row["is_starred"]) if "is_starred" in row.keys() else False,
        metadata=row["metadata"],
        created_at=row["created_at"],
    )


def branch_reference_response(row: sqlite3.Row) -> BranchReferenceResponse:
    keys = set(row.keys())
    return BranchReferenceResponse(
        id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        source_branch_id=int(row["source_branch_id"]),
        source_message_id=int(row["source_message_id"]),
        target_branch_id=int(row["target_branch_id"]),
        target_message_id=int(row["target_message_id"]),
        quoted_content=row["quoted_content"],
        user_note=row["user_note"],
        created_at=row["created_at"],
        source_branch_title=row["source_branch_title"] if "source_branch_title" in keys else None,
    )
