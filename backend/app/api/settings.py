"""Model settings HTTP routes."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, status

from backend.app.dependencies import api_error, get_connection
from backend.app.schemas import ModelConfigRequest, ModelConfigResponse
from branch_context_manager.core.model_provider_service import ModelProviderService
from branch_context_manager.core.workspace_service import WorkspaceService


router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/model", response_model=ModelConfigResponse)
def get_model_settings(
    connection: sqlite3.Connection = Depends(get_connection),
) -> ModelConfigResponse:
    return _model_config_response(
        ModelProviderService(connection).get_model_config(
            mask_api_key=True,
            include_generation_options=True,
        )
    )


@router.post("/model", response_model=ModelConfigResponse)
def set_model_settings(
    payload: ModelConfigRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ModelConfigResponse:
    try:
        config = ModelProviderService(connection).set_model_config(
            provider=payload.provider,
            model=payload.model,
            base_url=payload.base_url,
            api_key=payload.api_key,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _model_config_response(config)


@router.post("/model/test")
def test_model_settings(
    connection: sqlite3.Connection = Depends(get_connection),
) -> dict[str, str]:
    result = ModelProviderService(connection).test_model_connection()
    if result.startswith("❌"):
        status_code = status.HTTP_401_UNAUTHORIZED if "API Key" in result else status.HTTP_400_BAD_REQUEST
        raise api_error(status_code, result.removeprefix("❌ 测试失败："))
    return {"message": result}


@router.get("/workspaces/{workspace_id}/model", response_model=ModelConfigResponse)
def get_workspace_model_settings(
    workspace_id: int,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ModelConfigResponse:
    if WorkspaceService(connection).get_workspace(workspace_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"workspace {workspace_id} 不存在")
    return _model_config_response(
        ModelProviderService(connection).get_model_config(
            mask_api_key=True,
            include_generation_options=True,
            workspace_id=workspace_id,
        )
    )


@router.post("/workspaces/{workspace_id}/model", response_model=ModelConfigResponse)
def set_workspace_model_settings(
    workspace_id: int,
    payload: ModelConfigRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ModelConfigResponse:
    if WorkspaceService(connection).get_workspace(workspace_id) is None:
        raise api_error(status.HTTP_404_NOT_FOUND, f"workspace {workspace_id} 不存在")
    try:
        config = ModelProviderService(connection).set_model_config(
            provider=payload.provider,
            model=payload.model,
            base_url=payload.base_url,
            api_key=payload.api_key,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
            workspace_id=workspace_id,
        )
    except ValueError as exc:
        raise api_error(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _model_config_response(config)


def _model_config_response(config: dict[str, str]) -> ModelConfigResponse:
    temperature = config.get("temperature") or None
    max_tokens = config.get("max_tokens") or None
    return ModelConfigResponse(
        provider=config.get("provider", ""),
        model=config.get("model", ""),
        base_url=config.get("base_url", ""),
        api_key=config.get("api_key", ""),
        temperature=float(temperature) if temperature is not None else None,
        max_tokens=int(max_tokens) if max_tokens is not None else None,
        scope=config.get("scope", "global"),
    )
