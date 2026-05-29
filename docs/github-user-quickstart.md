# GitBranchMCP GitHub 用户快速说明书

这份说明给“刚从 GitHub 下载项目，想在 Claude Desktop 里用起来”的用户。

## 你先要知道的事

GitBranchMCP 是一个本地 MCP Server。它负责保存“主线/分支”的状态、笔记、摘要和可选的分支模型对话。

它不能强制 Claude Desktop 自动拦截每一条消息。Claude Desktop 仍然由 Claude 自己决定是否调用 MCP 工具。因此，如果你想让普通分支里的回答来自 Qwen，必须：

1. 配好 Qwen / DashScope API。
2. 重启 Claude Desktop，让它加载最新工具。
3. 把本文后面的“Claude Desktop 项目规则”复制到 Claude 的项目说明或自定义指令里。
4. 在普通分支里，普通问题应调用 `answer_in_current_branch`，它会自动转到 `branch_chat`，再由 Qwen 回答。

## 1. 下载项目

```powershell
git clone https://github.com/你的用户名/GitBranchMCP.git
cd GitBranchMCP
```

如果你是直接下载 ZIP，解压后进入项目目录即可。

## 2. 创建 Python 环境

建议 Python 3.11 或更高版本。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

如果 PowerShell 禁止运行 `Activate.ps1`，不用激活虚拟环境，后续直接用 `.venv\Scripts\python.exe`。

## 3. 配置 Qwen / DashScope

复制示例配置：

```powershell
Copy-Item .env.example .env
```

打开 `.env`，填写你的 API Key：

```env
GITBRANCHMCP_MODEL_PROVIDER=openai-compatible
GITBRANCHMCP_MODEL_NAME=qwen-plus
GITBRANCHMCP_MODEL_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
GITBRANCHMCP_API_KEY=你的真实 DashScope API Key
```

也可以用 `qwen` provider：

```env
GITBRANCHMCP_MODEL_PROVIDER=qwen
GITBRANCHMCP_MODEL_NAME=qwen-plus
GITBRANCHMCP_API_KEY=你的真实 DashScope API Key
```

不要把 `.env` 提交到 GitHub。

## 4. 本地测试 MCP Server

先确认服务能启动：

```powershell
.\.venv\Scripts\python.exe -m branch_context_manager.server
```

如果命令不报错并保持运行，说明 server 可以启动。按 `Ctrl+C` 停止。

## 5. 配置 Claude Desktop

Windows 常见配置文件路径：

```text
%APPDATA%\Claude\claude_desktop_config.json
```

Microsoft Store 版本可能在：

```text
C:\Users\<你的用户名>\AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json
```

加入一个 MCP server。把路径改成你自己的项目路径：

```json
{
  "mcpServers": {
    "git-branch-mcp": {
      "command": "D:\\path\\to\\GitBranchMCP\\.venv\\Scripts\\python.exe",
      "args": [
        "-m",
        "branch_context_manager.server"
      ],
      "cwd": "D:\\path\\to\\GitBranchMCP",
      "env": {
        "PYTHONPATH": "D:\\path\\to\\GitBranchMCP\\src",
        "BRANCH_CONTEXT_DB_PATH": "D:\\path\\to\\GitBranchMCP\\data\\branch-context.db"
      }
    }
  }
}
```

如果你不想使用 `.env`，也可以把模型配置放到 `env` 里：

```json
"GITBRANCHMCP_MODEL_PROVIDER": "openai-compatible",
"GITBRANCHMCP_MODEL_NAME": "qwen-plus",
"GITBRANCHMCP_MODEL_BASE_URL": "https://dashscope.aliyuncs.com/compatible-mode/v1",
"GITBRANCHMCP_API_KEY": "你的真实 DashScope API Key"
```

修改后，完全退出并重启 Claude Desktop。

## 6. 给 Claude Desktop 添加项目规则

这是最关键的一步。只配置 MCP 不够，Claude 有时会忘记调用工具。

把下面这段复制到 Claude Desktop 的项目说明、自定义指令，或你每次新会话开头发送给 Claude：

```text
你正在使用 GitBranchMCP。

规则：
1. 每次新聊天第一次使用 GitBranchMCP 时，先调用 start_new_session。
2. 用户要求查看、创建、切换、删除、重命名分支时，调用对应 GitBranchMCP 工具。
3. 当前 GitBranchMCP active branch 是主线时，普通问题可以由 Claude 直接回答。
4. 当前 GitBranchMCP active branch 是普通分支时，任何普通问题都必须先调用 answer_in_current_branch(message=用户原话)，不要由 Claude 直接回答。
5. 普通问题包括“你是谁”“你是 Claude 还是 Qwen”、短追问、代码问题、方案分析、技术选择和一般聊天。
6. 如果用户说“切换到某分支，并回答 X”，先调用 switch_branch，再调用 answer_in_current_branch(message=X)。
7. answer_in_current_branch 在普通分支中会自动调用 branch_chat，并使用配置的 API 模型，例如 Qwen。
8. 如果 answer_in_current_branch 返回配置缺失或模型调用失败，再说明原因。
```

更省事的做法：在 Claude 里说：

```text
请调用 git-branch-mcp 的 get_workflow_prompt，并把返回内容作为本项目规则执行。
```

## 7. 第一次验证

在 Claude Desktop 里依次输入：

```text
查看模型配置状态
```

Claude 应该调用 `get_model_status`。确认显示：

```text
mode: API Mode 可用
provider: openai-compatible
model: qwen-plus
api_key: 已脱敏显示
```

然后输入：

```text
测试模型连接
```

Claude 应该调用 `test_model_connection`。成功后会返回模型响应。

## 8. 验证分支中由 Qwen 回答

输入：

```text
创建一个新探索分支并切换进去
```

或者：

```text
切换到新探索分支
```

然后输入：

```text
你是谁
```

理想情况：

- Claude Desktop 显示调用了 `answer_in_current_branch` 或 `branch_chat`。
- 回答来自 Qwen。

如果 Claude 直接回答“我是 Claude”，说明 Claude 没按规则调用工具。请直接提醒：

```text
你现在在 GitBranchMCP 普通分支中。按规则调用 answer_in_current_branch(message="你是谁")，不要自己回答。
```

这不是 Qwen 配置失败，而是 Claude Desktop 没有自动选择 MCP 工具。

## 9. 常用自然语言命令

```text
列出当前分支
查看当前分支
创建一个分支研究 JWT 鉴权
切换到 JWT 鉴权分支
你是谁
保存当前结论到分支笔记
查看当前分支笔记
把这个分支总结合并回主线
导出主线决策记录
```

## 10. 常见问题

### 为什么切换分支后，Claude 还是自己回答？

因为 MCP Server 不能强制 Claude Desktop 每条消息都调用工具。你需要把“项目规则”加到 Claude Desktop，并重启 Claude Desktop。

### 为什么我问“你是谁”，它说自己是 Claude？

这说明 Claude 没有调用 `answer_in_current_branch`。普通分支中的身份问题也要走这个工具。

### `branch_chat` 和 `answer_in_current_branch` 有什么区别？

`branch_chat` 是底层工具，直接向当前或指定分支的 API 模型发消息。

`answer_in_current_branch` 是推荐入口。它会先判断当前 active branch：主线就让 Claude 回答，普通分支就自动调用 `branch_chat`。

### 能不能 100% 强制普通分支都由 Qwen 回答？

在 Claude Desktop + MCP 里不能 100% 强制。MCP 是工具，不是消息代理。真正强制需要一个独立聊天客户端或代理层，把所有消息先送进 GitBranchMCP，再由它决定发给 Claude 还是 Qwen。

### 我的 API Key 放哪里更好？

推荐放 `.env`。不要提交 `.env`。如果 API Key 曾经发给别人或贴到公开位置，请去服务商控制台轮换。

## 11. 最小成功标准

你算配置成功的标志是：

1. Claude Desktop 工具列表里出现 `git-branch-mcp`。
2. `get_model_status` 显示 API Mode 可用。
3. `test_model_connection` 成功。
4. 切换到普通分支后，问“你是谁”，Claude 调用了 `answer_in_current_branch` 或 `branch_chat`。
5. 返回内容显示 Qwen 自我介绍。
