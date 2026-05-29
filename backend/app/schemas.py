"""Pydantic schemas for the BranchFlow HTTP API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str | None = None


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    description: str | None = None


class WorkspaceResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    model_config_id: int | None = None
    created_at: str | None = None
    updated_at: str | None = None
    branch_count: int | None = None


class BranchCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None
    parent_id: int | None = None


class MessageForkRequest(BaseModel):
    name: str = Field(min_length=1)
    title: str | None = Field(default=None, min_length=1)
    description: str | None = None


class BranchUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    description: str | None = None


class BranchResponse(BaseModel):
    id: int
    workspace_id: int | None = None
    title: str
    description: str | None = None
    parent_id: int | None = None
    status: str
    is_main: bool
    is_active: bool
    fork_node_id: int | None = None
    head_node_id: int | None = None
    created_at: str | None = None
    updated_at: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


class MessageResponse(BaseModel):
    id: int
    parent_id: int | None = None
    branch_id: int
    role: str
    content: str
    node_type: str
    message_type: str = "normal"
    is_starred: bool = False
    metadata: str | None = None
    created_at: str | None = None


class MessageReferenceRequest(BaseModel):
    quoted_content: str | None = None
    user_note: str | None = None


class BranchReferenceResponse(BaseModel):
    id: int
    workspace_id: int
    source_branch_id: int
    source_message_id: int
    target_branch_id: int
    target_message_id: int
    quoted_content: str
    user_note: str | None = None
    created_at: str | None = None
    source_branch_title: str | None = None


class BranchSummaryDraftResponse(BaseModel):
    branch_id: int
    summary_draft: str


class BranchMergeRequest(BaseModel):
    summary_content: str = Field(min_length=1)
    target_branch_id: int | None = None


class BranchMergeResponse(BaseModel):
    id: int
    workspace_id: int
    source_branch_id: int
    target_branch_id: int
    summary_message_id: int
    summary_content: str
    status: str
    created_at: str | None = None


class SearchResultResponse(BaseModel):
    type: str
    id: int
    title: str
    snippet: str
    branch_id: int | None = None
    message_id: int | None = None
    workspace_id: int | None = None


class ChatResponse(BaseModel):
    branch_id: int
    user_message: MessageResponse
    assistant_message: MessageResponse


class ModelConfigRequest(BaseModel):
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    base_url: str | None = None
    api_key: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None


class ModelConfigResponse(BaseModel):
    provider: str
    model: str
    base_url: str = ""
    api_key: str
    temperature: float | None = None
    max_tokens: int | None = None
    scope: str = "global"

    model_config = ConfigDict(protected_namespaces=())
