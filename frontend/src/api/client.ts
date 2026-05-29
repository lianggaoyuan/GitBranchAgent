import type {
  ApiError,
  Branch,
  BranchReference,
  BranchMerge,
  BranchSummaryDraft,
  ChatResponse,
  Message,
  ModelSettings,
  SearchResult,
  Workspace
} from "../types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {})
    },
    ...init
  });

  if (!response.ok) {
    let payload: ApiError = {};
    try {
      payload = (await response.json()) as ApiError;
    } catch {
      payload = {};
    }
    throw new Error(payload.error ?? payload.detail ?? `请求失败：HTTP ${response.status}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const apiClient = {
  listWorkspaces: () => request<Workspace[]>("/api/workspaces"),
  createWorkspace: (name: string, description?: string | null) =>
    request<Workspace>("/api/workspaces", {
      method: "POST",
      body: JSON.stringify({ name, description })
    }),
  listBranches: (workspaceId: number) =>
    request<Branch[]>(`/api/workspaces/${workspaceId}/branches`),
  createBranch: (
    workspaceId: number,
    title: string,
    description?: string | null,
    parentId?: number | null
  ) =>
    request<Branch>(`/api/workspaces/${workspaceId}/branches`, {
      method: "POST",
      body: JSON.stringify({ title, description, parent_id: parentId })
    }),
  updateBranch: (branchId: number, title: string, description?: string | null) =>
    request<Branch>(`/api/branches/${branchId}`, {
      method: "PATCH",
      body: JSON.stringify({ title, description })
    }),
  deleteBranch: (branchId: number) =>
    request<void>(`/api/branches/${branchId}`, { method: "DELETE" }),
  listMessages: (branchId: number) => request<Message[]>(`/api/branches/${branchId}/messages`),
  chat: (branchId: number, message: string) =>
    request<ChatResponse>(`/api/branches/${branchId}/chat`, {
      method: "POST",
      body: JSON.stringify({ message })
    }),
  forkMessage: (messageId: number, name: string, description?: string | null) =>
    request<Branch>(`/api/messages/${messageId}/fork`, {
      method: "POST",
      body: JSON.stringify({ name, title: name, description })
    }),
  starMessage: (messageId: number) =>
    request<Message>(`/api/messages/${messageId}/star`, { method: "POST" }),
  unstarMessage: (messageId: number) =>
    request<Message>(`/api/messages/${messageId}/star`, { method: "DELETE" }),
  listStarredMessages: (workspaceId: number) =>
    request<Message[]>(`/api/workspaces/${workspaceId}/starred`),
  referenceMessageToMain: (
    messageId: number,
    quotedContent?: string | null,
    userNote?: string | null
  ) =>
    request<BranchReference>(`/api/messages/${messageId}/reference-to-main`, {
      method: "POST",
      body: JSON.stringify({ quoted_content: quotedContent, user_note: userNote })
    }),
  listBranchReferences: (branchId: number) =>
    request<BranchReference[]>(`/api/branches/${branchId}/references`),
  summarizeBranch: (branchId: number) =>
    request<BranchSummaryDraft>(`/api/branches/${branchId}/summarize`, { method: "POST" }),
  mergeBranch: (branchId: number, summaryContent: string, targetBranchId?: number | null) =>
    request<BranchMerge>(`/api/branches/${branchId}/merge`, {
      method: "POST",
      body: JSON.stringify({ summary_content: summaryContent, target_branch_id: targetBranchId })
    }),
  searchWorkspace: (workspaceId: number, query: string) =>
    request<SearchResult[]>(
      `/api/workspaces/${workspaceId}/search?q=${encodeURIComponent(query)}`
    ),
  createDemoData: () => Promise.reject(new Error("demo endpoint removed")),
  testModelSettings: () => request<{ message: string }>("/api/settings/model/test", { method: "POST" }),
  getModelSettings: () => request<ModelSettings>("/api/settings/model"),
  saveModelSettings: (settings: ModelSettings) =>
    request<ModelSettings>("/api/settings/model", {
      method: "POST",
      body: JSON.stringify(settings)
    }),
  getWorkspaceModelSettings: (workspaceId: number) =>
    request<ModelSettings>(`/api/settings/workspaces/${workspaceId}/model`),
  saveWorkspaceModelSettings: (workspaceId: number, settings: ModelSettings) =>
    request<ModelSettings>(`/api/settings/workspaces/${workspaceId}/model`, {
      method: "POST",
      body: JSON.stringify(settings)
    })
};
