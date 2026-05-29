"""Branch HTTP routes."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, status

from backend.app.dependencies import api_error, branch_response, get_connection
from backend.app.schemas import (
    BranchCreate,
    BranchMergeRequest,
    BranchMergeResponse,
    BranchResponse,
    BranchSummaryDraftResponse,
    BranchUpdate,
)
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.merge_service import MergeService
from branch_context_manager.core.workspace_service import WorkspaceService


router = APIRouter(tags=["branches"])


@router.get("/api/workspaces/{workspace_id}/branches", response_model=list[BranchResponse])
def list_workspace_branches(
    workspace_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> list[BranchResponse]:
    if WorkspaceService(connection).get_workspace(workspace_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"workspace {workspace_id} 不存在")

    rows = connection.execute(
        """
        SELECT * FROM branches
        WHERE workspace_id = ?
        ORDER BY is_main DESC, id ASC
        """,
        (workspace_id,),
    ).fetchall()
    return [branch_response(row) for row in rows]


@router.post(
    "/api/workspaces/{workspace_id}/branches",
    response_model=BranchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_workspace_branch(
    workspace_id: int,
    payload: BranchCreate,
    connection: sqlite3.Connection = Depends(get_connection),
) -> BranchResponse:
    if WorkspaceService(connection).get_workspace(workspace_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"workspace {workspace_id} 不存在")

    try:
        branch = BranchManager(connection).create_branch_row(
            payload.title,
            payload.description,
            payload.parent_id,
            workspace_id,
        )
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return branch_response(branch)


@router.post("/api/branches/{branch_id}/checkout", response_model=BranchResponse)
def checkout_branch(
    branch_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> BranchResponse:
    branch_manager = BranchManager(connection)
    branch = branch_manager.get_branch_row(branch_id)
    if branch is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")

    result = branch_manager.switch_branch(branch_id)
    if result.startswith("❌"):
        raise api_error(status.HTTP_400_BAD_REQUEST, result)
    checked_out = branch_manager.get_branch_row(branch_id)
    if checked_out is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")
    return branch_response(checked_out)


@router.patch("/api/branches/{branch_id}", response_model=BranchResponse)
def update_branch(
    branch_id: int,
    payload: BranchUpdate,
    connection: sqlite3.Connection = Depends(get_connection),
) -> BranchResponse:
    try:
        branch = BranchManager(connection).update_branch(
            branch_id,
            payload.title,
            payload.description,
        )
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    if branch is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")
    return branch_response(branch)


@router.delete("/api/branches/{branch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_branch(
    branch_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> None:
    branch_manager = BranchManager(connection)
    if branch_manager.get_branch_row(branch_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")
    result = branch_manager.delete_branch(branch_id)
    if result.startswith("❌"):
        raise api_error(status.HTTP_400_BAD_REQUEST, result)


@router.post("/api/branches/{branch_id}/summarize", response_model=BranchSummaryDraftResponse)
def summarize_branch(
    branch_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> BranchSummaryDraftResponse:
    if BranchManager(connection).get_branch_row(branch_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")

    try:
        summary_draft = MergeService(connection).generate_summary_draft(branch_id)
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except RuntimeError as exc:
        raise api_error(status.HTTP_502_BAD_GATEWAY, f"模型调用失败：{exc}") from exc

    return BranchSummaryDraftResponse(branch_id=branch_id, summary_draft=summary_draft)


@router.post("/api/branches/{branch_id}/merge", response_model=BranchMergeResponse)
def merge_branch(
    branch_id: int,
    payload: BranchMergeRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> BranchMergeResponse:
    if BranchManager(connection).get_branch_row(branch_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")

    try:
        row = MergeService(connection).merge_summary(
            branch_id,
            payload.summary_content,
            payload.target_branch_id,
        )
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except sqlite3.Error as exc:
        raise api_error(status.HTTP_500_INTERNAL_SERVER_ERROR, f"数据库错误：{exc}") from exc

    return BranchMergeResponse(
        id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        source_branch_id=int(row["source_branch_id"]),
        target_branch_id=int(row["target_branch_id"]),
        summary_message_id=int(row["summary_message_id"]),
        summary_content=row["summary_content"],
        status=row["status"],
        created_at=row["created_at"],
    )
