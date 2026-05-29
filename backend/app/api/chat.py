"""Branch chat HTTP routes."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, status

from backend.app.dependencies import api_error, get_connection, message_response
from backend.app.schemas import ChatRequest, ChatResponse
from branch_context_manager.core.branch_chat_service import BranchChatService
from branch_context_manager.core.branch_manager import BranchManager


router = APIRouter(tags=["chat"])


@router.post("/api/branches/{branch_id}/chat", response_model=ChatResponse)
def chat_in_branch(
    branch_id: int,
    payload: ChatRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ChatResponse:
    if BranchManager(connection).get_branch_row(branch_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"branch {branch_id} 不存在")

    try:
        result = BranchChatService(connection).branch_chat_result(payload.message, branch_id)
    except ValueError as exc:
        message = str(exc)
        status_code = status.HTTP_401_UNAUTHORIZED if "API Key" in message else status.HTTP_400_BAD_REQUEST
        raise api_error(status_code, message) from exc
    except RuntimeError as exc:
        raise api_error(status.HTTP_502_BAD_GATEWAY, f"模型调用失败：{exc}") from exc

    user_row = connection.execute(
        """
        SELECT id, parent_id, branch_id, role, content, node_type, metadata, created_at
        , message_type, is_starred
        FROM message_nodes
        WHERE id = ?
        """,
        (result["user_message_id"],),
    ).fetchone()
    assistant_row = connection.execute(
        """
        SELECT id, parent_id, branch_id, role, content, node_type, metadata, created_at
        , message_type, is_starred
        FROM message_nodes
        WHERE id = ?
        """,
        (result["assistant_message_id"],),
    ).fetchone()
    if user_row is None or assistant_row is None:
        raise api_error(status.HTTP_500_INTERNAL_SERVER_ERROR, "chat message 写入失败")

    return ChatResponse(
        branch_id=branch_id,
        user_message=message_response(user_row),
        assistant_message=message_response(assistant_row),
    )
