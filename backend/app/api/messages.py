"""Message DAG HTTP routes."""

from __future__ import annotations

import json
import sqlite3

from fastapi import APIRouter, Depends, status

from backend.app.dependencies import (
    api_error,
    branch_reference_response,
    branch_response,
    get_connection,
    message_response,
)
from backend.app.schemas import (
    BranchReferenceResponse,
    BranchResponse,
    MessageForkRequest,
    MessageReferenceRequest,
    MessageResponse,
)
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.message_graph_service import MessageGraphService


router = APIRouter(tags=["messages"])


@router.get("/api/branches/{branch_id}/messages", response_model=list[MessageResponse])
def list_branch_messages(
    branch_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> list[MessageResponse]:
    if BranchManager(connection).get_branch_row(branch_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")

    try:
        nodes = MessageGraphService(connection).get_branch_log(branch_id)
    except ValueError as exc:
        raise api_error(status.HTTP_404_NOT_FOUND, str(exc)) from exc

    rows = []
    for node in nodes:
        row = connection.execute(
            """
            SELECT
                id,
                parent_id,
                branch_id,
                role,
                content,
                node_type,
                message_type,
                is_starred,
                metadata,
                created_at
            FROM message_nodes
            WHERE id = ?
            """,
            (node.id,),
        ).fetchone()
        if row is not None:
            rows.append(row)
    return [message_response(row) for row in rows]


@router.post("/api/messages/{message_id}/star", response_model=MessageResponse)
def star_message(
    message_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> MessageResponse:
    row = _get_message_row(connection, message_id)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"message {message_id} 不存在")

    with connection:
        connection.execute(
            "UPDATE message_nodes SET is_starred = 1 WHERE id = ?",
            (message_id,),
        )
    updated = _get_message_row(connection, message_id)
    if updated is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"message {message_id} 不存在")
    return message_response(updated)


@router.delete("/api/messages/{message_id}/star", response_model=MessageResponse)
def unstar_message(
    message_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> MessageResponse:
    row = _get_message_row(connection, message_id)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"message {message_id} 不存在")

    with connection:
        connection.execute(
            "UPDATE message_nodes SET is_starred = 0 WHERE id = ?",
            (message_id,),
        )
    updated = _get_message_row(connection, message_id)
    if updated is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"message {message_id} 不存在")
    return message_response(updated)


@router.get("/api/workspaces/{workspace_id}/starred", response_model=list[MessageResponse])
def list_workspace_starred_messages(
    workspace_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> list[MessageResponse]:
    rows = connection.execute(
        """
        SELECT
            id,
            parent_id,
            branch_id,
            role,
            content,
            node_type,
            message_type,
            is_starred,
            metadata,
            created_at
        FROM message_nodes
        WHERE workspace_id = ? AND is_starred = 1
        ORDER BY created_at DESC, id DESC
        """,
        (workspace_id,),
    ).fetchall()
    return [message_response(row) for row in rows]


@router.get(
    "/api/branches/{branch_id}/references",
    response_model=list[BranchReferenceResponse],
)
def list_branch_references(
    branch_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> list[BranchReferenceResponse]:
    if BranchManager(connection).get_branch_row(branch_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")

    rows = connection.execute(
        """
        SELECT
            r.*,
            b.title AS source_branch_title
        FROM branch_references r
        LEFT JOIN branches b ON b.id = r.source_branch_id
        WHERE r.source_branch_id = ?
        ORDER BY r.created_at DESC, r.id DESC
        """,
        (branch_id,),
    ).fetchall()
    return [branch_reference_response(row) for row in rows]


@router.post(
    "/api/messages/{message_id}/fork",
    response_model=BranchResponse,
    status_code=status.HTTP_201_CREATED,
)
def fork_message(
    message_id: int,
    payload: MessageForkRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> BranchResponse:
    graph = MessageGraphService(connection)
    try:
        branch_id = graph.create_branch_from_message(
            message_id,
            payload.title or payload.name,
            payload.description,
        )
    except ValueError as exc:
        message = str(exc)
        status_code = (
            status.HTTP_404_NOT_FOUND
            if "does not exist" in message or "不存在" in message
            else status.HTTP_400_BAD_REQUEST
        )
        raise api_error(status_code, message) from exc

    branch = BranchManager(connection).get_branch_row(branch_id)
    if branch is None:
        raise api_error(status.HTTP_500_INTERNAL_SERVER_ERROR, "fork branch 创建失败")
    return branch_response(branch)


@router.post(
    "/api/messages/{message_id}/reference-to-main",
    response_model=BranchReferenceResponse,
    status_code=status.HTTP_201_CREATED,
)
def reference_message_to_main(
    message_id: int,
    payload: MessageReferenceRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> BranchReferenceResponse:
    source = connection.execute(
        """
        SELECT
            m.*,
            b.workspace_id,
            b.title AS source_branch_title
        FROM message_nodes m
        JOIN branches b ON b.id = m.branch_id
        WHERE m.id = ?
        """,
        (message_id,),
    ).fetchone()
    if source is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"message {message_id} 不存在")

    workspace_id = int(source["workspace_id"])
    source_branch_id = int(source["branch_id"])
    source_branch_title = source["source_branch_title"]
    main_branch = BranchManager(connection).get_main_branch_row(workspace_id)
    if main_branch is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "当前 workspace 找不到 main branch")

    quoted_content = (payload.quoted_content or source["content"]).strip()
    if not quoted_content:
        raise api_error(status.HTTP_400_BAD_REQUEST, "quoted_content 不能为空")

    user_note = payload.user_note.strip() if payload.user_note else None
    metadata = {
        "source_branch_id": source_branch_id,
        "source_branch_title": source_branch_title,
        "source_message_id": message_id,
        "quoted_content": quoted_content,
        "user_note": user_note,
    }
    content = f"来自分支「{source_branch_title}」的引用：{quoted_content}"

    graph = MessageGraphService(connection)
    try:
        with connection:
            target_message_id = graph.append_message(
                int(main_branch["id"]),
                "summary",
                content,
                node_type="branch_reference",
                message_type="branch_reference",
                metadata=json.dumps(metadata, ensure_ascii=False),
            )
            cursor = connection.execute(
                """
                INSERT INTO branch_references (
                    workspace_id,
                    source_branch_id,
                    source_message_id,
                    target_branch_id,
                    target_message_id,
                    quoted_content,
                    user_note
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    workspace_id,
                    source_branch_id,
                    message_id,
                    int(main_branch["id"]),
                    target_message_id,
                    quoted_content,
                    user_note,
                ),
            )
            reference_id = int(cursor.lastrowid)
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    row = connection.execute(
        """
        SELECT
            r.*,
            b.title AS source_branch_title
        FROM branch_references r
        LEFT JOIN branches b ON b.id = r.source_branch_id
        WHERE r.id = ?
        """,
        (reference_id,),
    ).fetchone()
    if row is None:
        raise api_error(status.HTTP_500_INTERNAL_SERVER_ERROR, "引用记录写入失败")
    return branch_reference_response(row)


def _get_message_row(
    connection: sqlite3.Connection,
    message_id: int,
) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT
            id,
            parent_id,
            branch_id,
            role,
            content,
            node_type,
            message_type,
            is_starred,
            metadata,
            created_at
        FROM message_nodes
        WHERE id = ?
        """,
        (message_id,),
    ).fetchone()
