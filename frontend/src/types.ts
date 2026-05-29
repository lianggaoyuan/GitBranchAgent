export type Workspace = {
  id: number;
  name: string;
  description: string | null;
  model_config_id: number | null;
  created_at: string | null;
  updated_at: string | null;
  branch_count?: number | null;
};

export type Branch = {
  id: number;
  workspace_id: number | null;
  title: string;
  description: string | null;
  parent_id: number | null;
  status: string;
  is_main: boolean;
  is_active: boolean;
  fork_node_id: number | null;
  head_node_id: number | null;
  created_at: string | null;
  updated_at: string | null;
};

export type Message = {
  id: number;
  parent_id: number | null;
  branch_id: number;
  role: "user" | "assistant" | "system" | "summary" | string;
  content: string;
  node_type: string;
  message_type: string;
  is_starred: boolean;
  metadata: string | null;
  created_at: string | null;
};

export type BranchReference = {
  id: number;
  workspace_id: number;
  source_branch_id: number;
  source_message_id: number;
  target_branch_id: number;
  target_message_id: number;
  quoted_content: string;
  user_note: string | null;
  created_at: string | null;
  source_branch_title: string | null;
};

export type BranchSummaryDraft = {
  branch_id: number;
  summary_draft: string;
};

export type BranchMerge = {
  id: number;
  workspace_id: number;
  source_branch_id: number;
  target_branch_id: number;
  summary_message_id: number;
  summary_content: string;
  status: string;
  created_at: string | null;
};

export type SearchResult = {
  type: "message" | "branch" | "note" | "merge" | string;
  id: number;
  title: string;
  snippet: string;
  branch_id: number | null;
  message_id: number | null;
  workspace_id: number | null;
};

export type ChatResponse = {
  branch_id: number;
  user_message: Message;
  assistant_message: Message;
};

export type ModelSettings = {
  provider: string;
  model: string;
  base_url: string;
  api_key: string;
  temperature: number | null;
  max_tokens: number | null;
  scope?: string;
};

export type ApiError = {
  error?: string;
  detail?: string;
};
