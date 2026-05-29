"""Workspace HTTP routes."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, status

from backend.app.dependencies import api_error, get_connection, workspace_response
from backend.app.schemas import SearchResultResponse, WorkspaceCreate, WorkspaceResponse, WorkspaceUpdate
from branch_context_manager.core.workspace_service import WorkspaceService


router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceResponse])
def list_workspaces(
    connection: sqlite3.Connection = Depends(get_connection),
) -> list[WorkspaceResponse]:
    return [workspace_response(row) for row in WorkspaceService(connection).list_workspaces()]


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    connection: sqlite3.Connection = Depends(get_connection),
) -> WorkspaceResponse:
    try:
        workspace_id = WorkspaceService(connection).create_workspace(
            payload.name,
            payload.description,
        )
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    workspace = WorkspaceService(connection).get_workspace(workspace_id)
    if workspace is None:
        raise api_error(status.HTTP_500_INTERNAL_SERVER_ERROR, "workspace 创建失败")
    return workspace_response(workspace)


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(
    workspace_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> WorkspaceResponse:
    workspace = WorkspaceService(connection).get_workspace(workspace_id)
    if workspace is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"workspace {workspace_id} 不存在")
    return workspace_response(workspace)


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
def update_workspace(
    workspace_id: int,
    payload: WorkspaceUpdate,
    connection: sqlite3.Connection = Depends(get_connection),
) -> WorkspaceResponse:
    service = WorkspaceService(connection)
    try:
        workspace = service.update_workspace(
            workspace_id,
            payload.name,
            payload.description,
        )
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    if workspace is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"workspace {workspace_id} 不存在")
    return workspace_response(workspace)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> None:
    try:
        deleted = WorkspaceService(connection).delete_workspace(workspace_id)
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if not deleted:
        raise api_error(status.HTTP_404_NOT_FOUND, f"workspace {workspace_id} 不存在")


@router.get("/{workspace_id}/search", response_model=list[SearchResultResponse])
def search_workspace(
    workspace_id: int,
    q: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> list[SearchResultResponse]:
    if WorkspaceService(connection).get_workspace(workspace_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"workspace {workspace_id} 不存在")

    query = q.strip()
    if not query:
        return []

    pattern = f"%{query}%"
    results: list[SearchResultResponse] = []

    message_rows = connection.execute(
        """
        SELECT id, branch_id, workspace_id, content
        FROM message_nodes
        WHERE workspace_id = ? AND content LIKE ?
        ORDER BY id DESC
        LIMIT 20
        """,
        (workspace_id, pattern),
    ).fetchall()
    for row in message_rows:
        results.append(
            SearchResultResponse(
                type="message",
                id=int(row["id"]),
                title=f"Message #{row['id']}",
                snippet=_snippet(row["content"], query),
                branch_id=int(row["branch_id"]),
                message_id=int(row["id"]),
                workspace_id=int(row["workspace_id"]),
            )
        )

    branch_rows = connection.execute(
        """
        SELECT id, workspace_id, title, description
        FROM branches
        WHERE workspace_id = ? AND (title LIKE ? OR COALESCE(description, '') LIKE ?)
        ORDER BY id DESC
        LIMIT 20
        """,
        (workspace_id, pattern, pattern),
    ).fetchall()
    for row in branch_rows:
        text = row["description"] or row["title"]
        results.append(
            SearchResultResponse(
                type="branch",
                id=int(row["id"]),
                title=row["title"],
                snippet=_snippet(text, query),
                branch_id=int(row["id"]),
                workspace_id=int(row["workspace_id"]),
            )
        )

    note_rows = connection.execute(
        """
        SELECT id, branch_id, workspace_id, content
        FROM notes
        WHERE workspace_id = ? AND content LIKE ?
        ORDER BY id DESC
        LIMIT 20
        """,
        (workspace_id, pattern),
    ).fetchall()
    for row in note_rows:
        results.append(
            SearchResultResponse(
                type="note",
                id=int(row["id"]),
                title=f"Note #{row['id']}",
                snippet=_snippet(row["content"], query),
                branch_id=int(row["branch_id"]),
                workspace_id=int(row["workspace_id"]),
            )
        )

    merge_rows = connection.execute(
        """
        SELECT id, workspace_id, source_branch_id, summary_content, summary
        FROM merges
        WHERE workspace_id = ? AND COALESCE(summary_content, summary, '') LIKE ?
        ORDER BY id DESC
        LIMIT 20
        """,
        (workspace_id, pattern),
    ).fetchall()
    for row in merge_rows:
        content = row["summary_content"] or row["summary"]
        results.append(
            SearchResultResponse(
                type="merge",
                id=int(row["id"]),
                title=f"Merge #{row['id']}",
                snippet=_snippet(content, query),
                branch_id=int(row["source_branch_id"]),
                workspace_id=int(row["workspace_id"]),
            )
        )

    return results


def _snippet(text: str, query: str, limit: int = 120) -> str:
    normalized = " ".join((text or "").split())
    if len(normalized) <= limit:
        return normalized
    index = normalized.lower().find(query.lower())
    start = max(index - 30, 0) if index >= 0 else 0
    return normalized[start : start + limit].strip()
