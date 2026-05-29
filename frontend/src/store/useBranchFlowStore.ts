import { create } from "zustand";

import { apiClient } from "../api/client";
import type {
  Branch,
  BranchReference,
  Message,
  ModelSettings,
  SearchResult,
  Workspace
} from "../types";

type AppPage = "workspace" | "settings";

type BranchFlowState = {
  page: AppPage;
  workspaces: Workspace[];
  branches: Branch[];
  messages: Message[];
  starredMessages: Message[];
  branchReferences: BranchReference[];
  searchResults: SearchResult[];
  searchQuery: string;
  summaryDraft: string;
  mergeStatus: string | null;
  modelTestStatus: string | null;
  modelSettings: ModelSettings | null;
  workspaceModelSettings: ModelSettings | null;
  currentWorkspace: Workspace | null;
  currentBranch: Branch | null;
  isBooting: boolean;
  isSending: boolean;
  isLoadingBranches: boolean;
  isLoadingMessages: boolean;
  error: string | null;
  setPage: (page: AppPage) => void;
  initialize: () => Promise<void>;
  loadWorkspaces: () => Promise<void>;
  createWorkspace: () => Promise<void>;
  createBranch: () => Promise<void>;
  renameBranch: (branch: Branch) => Promise<void>;
  deleteBranch: (branch: Branch) => Promise<void>;
  selectWorkspace: (workspace: Workspace) => Promise<void>;
  selectBranch: (branch: Branch) => Promise<void>;
  loadMessages: (branchId: number) => Promise<void>;
  sendMessage: (content: string) => Promise<void>;
  forkFromMessage: (messageId: number, name: string, description?: string | null) => Promise<void>;
  toggleStarMessage: (message: Message) => Promise<void>;
  referenceMessageToMain: (
    message: Message,
    quotedContent?: string | null,
    userNote?: string | null
  ) => Promise<void>;
  generateSummaryDraft: () => Promise<void>;
  updateSummaryDraft: (draft: string) => void;
  confirmMergeSummary: () => Promise<void>;
  searchWorkspace: (query: string) => Promise<void>;
  openSearchResult: (result: SearchResult) => Promise<void>;
  // demo removed
  testModelConnection: () => Promise<void>;
  loadModelSettings: () => Promise<void>;
  saveModelSettings: (settings: ModelSettings) => Promise<void>;
  loadWorkspaceModelSettings: () => Promise<void>;
  saveWorkspaceModelSettings: (settings: ModelSettings) => Promise<void>;
  clearError: () => void;
};

const emptySettings: ModelSettings = {
  provider: "",
  model: "",
  base_url: "",
  api_key: "",
  temperature: null,
  max_tokens: null
};

export const useBranchFlowStore = create<BranchFlowState>((set, get) => ({
  page: "workspace",
  workspaces: [],
  branches: [],
  messages: [],
  starredMessages: [],
  branchReferences: [],
  searchResults: [],
  searchQuery: "",
  summaryDraft: "",
  mergeStatus: null,

  modelTestStatus: null,
  modelSettings: null,
  workspaceModelSettings: null,
  currentWorkspace: null,
  currentBranch: null,
  isBooting: true,
  isSending: false,
  isLoadingBranches: false,
  isLoadingMessages: false,
  error: null,

  setPage: (page) => set({ page, error: null }),
  clearError: () => set({ error: null }),

  initialize: async () => {
    set({ isBooting: true, error: null });
    try {
      const [workspaces, modelSettings] = await Promise.all([
        apiClient.listWorkspaces(),
        apiClient.getModelSettings().catch(() => emptySettings)
      ]);
      set({ workspaces, modelSettings });
      if (workspaces.length > 0) {
        await get().selectWorkspace(workspaces[0]);
      }
    } catch (error) {
      set({ error: formatError(error) });
    } finally {
      set({ isBooting: false });
    }
  },

  loadWorkspaces: async () => {
    try {
      const workspaces = await apiClient.listWorkspaces();
      set({ workspaces });
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  createWorkspace: async () => {
    const name = window.prompt("工作区名称", "新工作区");
    if (!name?.trim()) {
      return;
    }
    try {
      const workspace = await apiClient.createWorkspace(name.trim());
      const workspaces = await apiClient.listWorkspaces();
      set({ workspaces });
      await get().selectWorkspace(workspace);
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  createBranch: async () => {
    const workspace = get().currentWorkspace;
    const currentBranch = get().currentBranch;
    if (!workspace) {
      set({ error: "请先选择工作区。" });
      return;
    }
    const title = window.prompt("分支名称", "新分支");
    if (!title?.trim()) return;
    const description = window.prompt("分支描述，可选", "") ?? "";
    try {
      const branch = await apiClient.createBranch(
        workspace.id,
        title.trim(),
        description.trim() || null,
        currentBranch?.id ?? null
      );
      const branches = await apiClient.listBranches(workspace.id);
      set({ branches, currentBranch: branch, messages: [] });
      await get().loadMessages(branch.id);
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  renameBranch: async (branch) => {
    const workspace = get().currentWorkspace;
    if (!workspace) return;
    const title = window.prompt("新的分支名称", branch.title);
    if (!title?.trim()) return;
    const description = window.prompt("新的分支描述，可选", branch.description ?? "") ?? "";
    try {
      const updated = await apiClient.updateBranch(
        branch.id,
        title.trim(),
        description.trim() || null
      );
      const branches = await apiClient.listBranches(workspace.id);
      set({
        branches,
        currentBranch: get().currentBranch?.id === updated.id ? updated : get().currentBranch
      });
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  deleteBranch: async (branch) => {
    const workspace = get().currentWorkspace;
    if (!workspace) return;
    if (branch.is_main) {
      set({ error: "main 分支不能删除。" });
      return;
    }
    const ok = window.confirm(`确认删除分支「${branch.title}」？此操作会删除该分支记录。`);
    if (!ok) return;
    try {
      await apiClient.deleteBranch(branch.id);
      const branches = await apiClient.listBranches(workspace.id);
      const nextBranch =
        branches.find((item) => item.is_active) ??
        branches.find((item) => item.is_main) ??
        branches[0] ??
        null;
      set({ branches, currentBranch: nextBranch, messages: [] });
      if (nextBranch) {
        await get().loadMessages(nextBranch.id);
      }
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  selectWorkspace: async (workspace) => {
    set({
      currentWorkspace: workspace,
      currentBranch: null,
      branches: [],
      messages: [],
      branchReferences: [],
      searchResults: [],
      searchQuery: "",
      summaryDraft: "",
      mergeStatus: null,
      isLoadingBranches: true,
      error: null
    });
    try {
      const branches = await apiClient.listBranches(workspace.id);
      const starredMessages = await apiClient.listStarredMessages(workspace.id).catch(() => []);
      const activeBranch = branches.find((branch) => branch.is_active);
      const mainBranch = branches.find((branch) => branch.is_main);
      const currentBranch = activeBranch ?? mainBranch ?? branches[0] ?? null;
      set({ branches, currentBranch, starredMessages });
      void get().loadWorkspaceModelSettings();
      if (currentBranch) {
        await get().loadMessages(currentBranch.id);
      }
    } catch (error) {
      set({ error: formatError(error) });
    } finally {
      set({ isLoadingBranches: false });
    }
  },

  selectBranch: async (branch) => {
    set({ currentBranch: branch, messages: [], summaryDraft: "", mergeStatus: null, error: null });
    await get().loadMessages(branch.id);
  },

  loadMessages: async (branchId) => {
    set({ isLoadingMessages: true, error: null });
    try {
      const messages = await apiClient.listMessages(branchId);
      set({ messages });
      const currentBranch = get().currentBranch;
      if (currentBranch?.id === branchId) {
        const branchReferences = await apiClient.listBranchReferences(branchId).catch(() => []);
        set({ branchReferences });
      }
    } catch (error) {
      set({ error: formatError(error) });
    } finally {
      set({ isLoadingMessages: false });
    }
  },

  sendMessage: async (content) => {
    const branch = get().currentBranch;
    const message = content.trim();
    if (!branch || !message) {
      return;
    }

    set({ isSending: true, error: null });
    try {
      await apiClient.chat(branch.id, message);
      const messages = await apiClient.listMessages(branch.id);
      const workspace = get().currentWorkspace;
      const branches = workspace ? await apiClient.listBranches(workspace.id) : get().branches;
      const refreshedBranch = branches.find((item) => item.id === branch.id) ?? branch;
      set({ branches, currentBranch: refreshedBranch, messages });
    } catch (error) {
      set({ error: formatModelError(error) });
    } finally {
      set({ isSending: false });
    }
  },

  forkFromMessage: async (messageId, name, description = null) => {
    const workspace = get().currentWorkspace;
    if (!workspace) {
      set({ error: "请先选择工作区。" });
      return;
    }

    set({ error: null, isLoadingBranches: true });
    try {
      const branch = await apiClient.forkMessage(messageId, name, description);
      const branches = await apiClient.listBranches(workspace.id);
      set({ branches, currentBranch: branch, messages: [] });
      await get().loadMessages(branch.id);
    } catch (error) {
      set({ error: formatError(error) });
    } finally {
      set({ isLoadingBranches: false });
    }
  },

  toggleStarMessage: async (message) => {
    const workspace = get().currentWorkspace;
    try {
      const updated = message.is_starred
        ? await apiClient.unstarMessage(message.id)
        : await apiClient.starMessage(message.id);
      set((state) => ({
        messages: state.messages.map((item) => (item.id === updated.id ? updated : item))
      }));
      if (workspace) {
        const starredMessages = await apiClient.listStarredMessages(workspace.id);
        set({ starredMessages });
      }
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  referenceMessageToMain: async (message, quotedContent = null, userNote = null) => {
    const branch = get().currentBranch;
    const workspace = get().currentWorkspace;
    if (!branch || !workspace) {
      set({ error: "请先选择分支。" });
      return;
    }
    try {
      await apiClient.referenceMessageToMain(message.id, quotedContent, userNote);
      const [branches, branchReferences] = await Promise.all([
        apiClient.listBranches(workspace.id),
        apiClient.listBranchReferences(branch.id)
      ]);
      const refreshedBranch = branches.find((item) => item.id === branch.id) ?? branch;
      set({ branches, currentBranch: refreshedBranch, branchReferences });
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  generateSummaryDraft: async () => {
    const branch = get().currentBranch;
    if (!branch) {
      set({ error: "请先选择分支。" });
      return;
    }
    set({ mergeStatus: "正在生成摘要草稿...", error: null });
    try {
      const response = await apiClient.summarizeBranch(branch.id);
      set({ summaryDraft: response.summary_draft, mergeStatus: "摘要草稿已生成，确认后才会合并。" });
    } catch (error) {
      set({ error: formatError(error), mergeStatus: null });
    }
  },

  updateSummaryDraft: (draft) => set({ summaryDraft: draft }),

  confirmMergeSummary: async () => {
    const branch = get().currentBranch;
    const workspace = get().currentWorkspace;
    const summary = get().summaryDraft.trim();
    if (!branch || !workspace || !summary) {
      set({ error: "请先生成或填写摘要内容。" });
      return;
    }
    set({ mergeStatus: "正在合并到主线...", error: null });
    try {
      await apiClient.mergeBranch(branch.id, summary);
      const branches = await apiClient.listBranches(workspace.id);
      const refreshedBranch = branches.find((item) => item.id === branch.id) ?? branch;
      set({
        branches,
        currentBranch: refreshedBranch,
        mergeStatus: "已合并到主线。",
        summaryDraft: ""
      });
    } catch (error) {
      set({ error: formatError(error), mergeStatus: null });
    }
  },

  searchWorkspace: async (query) => {
    const workspace = get().currentWorkspace;
    const trimmed = query.trim();
    set({ searchQuery: query });
    if (!workspace || !trimmed) {
      set({ searchResults: [] });
      return;
    }
    try {
      const searchResults = await apiClient.searchWorkspace(workspace.id, trimmed);
      set({ searchResults });
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  openSearchResult: async (result) => {
    const branchId = result.branch_id;
    if (!branchId) return;
    const branch = get().branches.find((item) => item.id === branchId);
    if (branch) {
      await get().selectBranch(branch);
      return;
    }
    const workspace = get().currentWorkspace;
    if (!workspace) return;
    const branches = await apiClient.listBranches(workspace.id);
    const nextBranch = branches.find((item) => item.id === branchId);
    set({ branches });
    if (nextBranch) {
      await get().selectBranch(nextBranch);
    }
  },

  // demo removed

  testModelConnection: async () => {
    set({ error: null, modelTestStatus: "正在测试模型连接..." });
    try {
      const result = await apiClient.testModelSettings();
      set({ modelTestStatus: result.message });
    } catch (error) {
      set({ error: formatError(error), modelTestStatus: null });
    }
  },

  loadModelSettings: async () => {
    try {
      const modelSettings = await apiClient.getModelSettings();
      set({ modelSettings });
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  saveModelSettings: async (settings) => {
    set({ error: null });
    try {
      const modelSettings = await apiClient.saveModelSettings(settings);
      set({ modelSettings, page: "workspace" });
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  loadWorkspaceModelSettings: async () => {
    const workspace = get().currentWorkspace;
    if (!workspace) {
      set({ workspaceModelSettings: null });
      return;
    }
    try {
      const workspaceModelSettings = await apiClient.getWorkspaceModelSettings(workspace.id);
      set({ workspaceModelSettings });
    } catch (error) {
      set({ error: formatError(error) });
    }
  },

  saveWorkspaceModelSettings: async (settings) => {
    const workspace = get().currentWorkspace;
    if (!workspace) {
      set({ error: "请先选择工作区。" });
      return;
    }
    try {
      const workspaceModelSettings = await apiClient.saveWorkspaceModelSettings(
        workspace.id,
        settings
      );
      set({ workspaceModelSettings });
    } catch (error) {
      set({ error: formatError(error) });
    }
  }
}));

function formatError(error: unknown): string {
  if (error instanceof Error) {
    return error.message;
  }
  return "请求失败，请检查 BranchFlow 后端是否正在运行。";
}

function formatModelError(error: unknown): string {
  const message = formatError(error);
  if (message.includes("API Key") || message.includes("model_provider")) {
    return "模型 API 尚未配置完整。请打开设置，填写 provider、model 和 API Key 后再发送。";
  }
  return message;
}
