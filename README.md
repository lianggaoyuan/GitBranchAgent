# 🌿 BranchFlow (GitBranchAgent)

> 赋予 LLM 大模型对话以 **Git 般的分支与合并** 能力。

**BranchFlow** 是一个纯本地优先（Local-First）的 AI 对话分支工作台。它将传统的“线性聊天”升级为可分叉、可回看、可合并的**树状思考流程**。主线负责收敛决策，分支负责探索试错。只有在你确认后，高价值的上下文摘要才会合并回主线。

**一句话总结：让复杂对话中的无效试错，不再污染原本纯净的主线上下文。**


在传统 AI 聊天软件中：
> `A -> B -> 尝试方案一(失败) -> 尝试方案二(失败) -> 永远回不去的主线`

在 **BranchFlow** 中：
> `main (主线): A -> B -> ---------> C`
> `                     \           /`
> `         实验分支一:    C1 -> 总结并合并 --/`
> `                     \`
> `         实验分支二:    C2 (放弃)`

- **即时 Fork**：随时从主线的任意消息派生新分支，上下文完全继承。
- **无感拦截**：在分支中的任何“幻觉”、废话、失败的代码，都不会影响主线进程。
- **精华合并 (Merge)**：在分支结束时，一键让 LLM 自总结（Summary），并将提炼后的精华（Commit）合并回主线。

## 📦 功能清单 

- [x] **Workspace 工作区**：物理隔离的不同项目上下文。
- [x] **多层级模型配置**：全局/工作区独立配置 `provider`, `model`, `base_url`, `api_key`。支持 Anthropic, Qwen, Dashscope 以及兼容 OpenAI 格式的 endpoint。
- [x] **多层对话树 (Tree of Chat)**：无限级衍生子分支。
- [x] **重要节点追踪**：手动标记重要消息。
- [x] **智能合并与引用**：基于当前分支历史自动生成摘要草稿（Draft）并合并回流。
- [x] **隐私至上 (Local-First)**：没有云端，对话内容与 API Key 原生保存在本地 SQLite 数据库中。
- [x] **Modern Web UI**：基于 React 19 + TailwindCSS 构建的极速本地工作台。

## 🛠️ 安装与运行 (Quick Start)

推荐环境：`Python 3.11+` 和 `Node.js 20+`

### 1. 启动后端 (Backend - FastAPI)
在项目根目录，使用你喜爱的虚拟环境（如 Conda/Venv）：

```bash
# 安装后端依赖
pip install -r requirements.txt

# 启动 FastAPI 服务
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
> API 交互文档将默认运行在：http://127.0.0.1:8000/docs

### 2. 启动前端 (Frontend - React)
新开一个终端窗口，进入 `frontend` 目录：

```bash
cd frontend
npm install
npm run dev
```

> **🎉 开始体验**: 打开浏览器访问 http://localhost:5173 即可进入工作台！

## ⚙️ 模型配置与环境变量

启动应用后，请首先点击左下角的 **⚙️ 设置** 页面填写你的大模型配置。系统支持灵活的环境变量注入：

你可以在项目根目录新建一个 `.env` 文件指定配置：
```env
GITBRANCHMCP_MODEL_PROVIDER=openai-compatible
GITBRANCHMCP_MODEL_NAME=gpt-4o
GITBRANCHMCP_MODEL_BASE_URL=https://api.openai.com/v1
GITBRANCHMCP_API_KEY=sk-xxxxxx
```

## 🗄️ 数据与隐私

所有的对话历史、探索分支、以及保存的 API Key 都完全落盘在**本机机器** `data/branch-context.db` 中。应用纯本地运行，不含任何数据上报。

## 🛣️ 演进路线 Roadmap

- **v1.0 (Current)**：本地 Web UI、子分支衍生聊天、自动摘要生成、回流合并、跨枝搜索。
- **v1.1**：图形化的分支对话拓扑视图（Tree Graph View）。
- **v1.2**：模型配置预设导入/导出。
- **v1.x**：接入系统命令和上下文文件挂载等功能。

## 📜 许可证 (License)

MIT License.