# BranchFlow Technical Design

BranchFlow 是本地优先的 AI 对话分支工作台。系统由 FastAPI 后端、SQLite 数据库、React 前端和保留的 MCP adapter 组成。

## Architecture

```text
React + Vite UI
      |
      | HTTP localhost
      v
FastAPI backend
      |
      | service layer
      v
SQLite
```

MCP adapter 仍保留，用于兼容 GitBranchMCP 工作流；Web UI 通过 FastAPI 调用同一套 core/service 层。

## FastAPI

后端入口：

```text
backend/app/main.py
```

核心路由：

- `/api/workspaces`
- `/api/workspaces/{workspace_id}/branches`
- `/api/branches/{branch_id}/messages`
- `/api/branches/{branch_id}/chat`
- `/api/messages/{message_id}/fork`
- `/api/messages/{message_id}/star`
- `/api/messages/{message_id}/reference-to-main`
- `/api/branches/{branch_id}/summarize`
- `/api/branches/{branch_id}/merge`
- `/api/workspaces/{workspace_id}/search`
- `/api/settings/model`
- `/api/settings/workspaces/{workspace_id}/model`
 - `/api/settings/workspaces/{workspace_id}/model`

API 层只做薄封装：参数校验、HTTP 错误、Pydantic 响应。业务逻辑保留在 `src/branch_context_manager/core`。

## SQLite

主要表：

- `workspaces`
- `branches`
- `message_nodes`
- `notes`
- `summaries`
- `merges`
- `branch_references`
- `settings`
- `workspace_model_configs`

SQLite 是本地单用户数据存储，不提供云同步和多用户权限。

模型配置解析顺序为：环境变量 / `.env`、workspace 覆盖配置、全局 SQLite settings。workspace 覆盖保存在 `workspace_model_configs`，用于让同一台本地 BranchFlow 按项目切换模型。

## React

前端位于：

```text
frontend/
```

技术栈：

- React
- Vite
- TypeScript
- TailwindCSS
- Zustand
- fetch API client

-三栏布局：

- Sidebar：workspace、branch、search、settings
- ChatPanel：当前分支消息和输入
- Inspector：分支信息、重要消息、引用、摘要合并
- Inspector：分支信息、重要消息、引用、摘要合并

## Message DAG

消息保存在 `message_nodes`。每条消息有：

- `id`
- `parent_id`
- `branch_id`
- `role`
- `content`
- `node_type`
- `message_type`
- `is_starred`
- `metadata`

`parent_id` 形成 DAG 链。分支不是复制历史消息，而是把 `fork_node_id` 和 `head_node_id` 指向某个已有 message。

## Branch HEAD

`branches.head_node_id` 表示当前分支 HEAD。

发送消息时：

1. 新 user message 的 parent 是当前 HEAD。
2. 更新分支 HEAD。
3. 调模型生成 assistant。
4. assistant parent 是 user message。
5. 再更新分支 HEAD。

其他分支 HEAD 不变。

## build_context

`MessageGraphService.build_context(branch_id)` 从当前分支 HEAD 向上追溯 ancestor chain，再按时间顺序返回模型上下文。

这保证：

- main 不包含分支 fork 后普通消息
- branch 包含 fork 前上下文
- branch 不包含 main 在 fork 后新增的消息

## branch_reference

引用回主线时，后端会：

1. 找到 source message。
2. 找到同 workspace 的 main branch。
3. 在 main HEAD 后追加 `message_type="branch_reference"`。
4. metadata 记录 `source_branch_id`、`source_branch_title`、`source_message_id`、`quoted_content`。
5. 写入 `branch_references`。
6. 更新 main HEAD。

引用消息必须显示来源，不作为普通 assistant 消息呈现。

## merge_summary

摘要合并分两步：

1. `/summarize` 读取 branch diff、starred messages、notes，调用模型生成草稿，不写库。
2. `/merge` 接收用户确认后的 summary，在 main HEAD 后追加 `message_type="merge_summary"`，写入 `merges`，把 source branch 标记为 `merged`。

合并只复制摘要，不复制完整分支消息。

## Search

搜索使用 SQLite `LIKE`，不是向量搜索。范围：

- `message_nodes.content`
- `branches.title / description`
- `notes.content`
- `merges.summary_content`

第一版搜索用于历史回看，不做语义检索。

## Boundaries

BranchFlow v1.0 不做：

- RAG
- 文件知识库
- PDF/网页导入
- 通用工具调用
- 多用户账号
- 团队协作
- 复杂 Git 图
- 桌面打包
