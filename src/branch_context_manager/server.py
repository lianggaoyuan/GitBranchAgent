"""MCP server entry point for Branch Context Manager MCP V3.5."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from branch_context_manager.core.branch_chat_service import BranchChatService
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.experience_manager import ExperienceManager
from branch_context_manager.core.export_manager import ExportManager
from branch_context_manager.core.message_graph_service import MessageGraphService
from branch_context_manager.core.merge_service import MergeService
from branch_context_manager.core.model_provider_service import ModelProviderService
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


SERVER_INSTRUCTIONS = """
GitBranchMCP manages an active conversation branch. Before answering ordinary user
messages, respect the active branch routing:

- If the active branch is main, the host model may answer directly.
- If the active branch is any non-main branch, do not answer ordinary messages as
  Claude. Call `answer_in_current_branch(message=the user's message)` first. This
  includes short questions, follow-ups, identity questions such as "你是谁" or
  "你是 Claude 还是 Qwen", code questions, and analysis requests.
- Use management tools for explicit branch operations. If a user asks to switch or
  create a branch and also asks a question, perform the management tool first, then
  call `answer_in_current_branch` with the question.
"""

mcp = FastMCP("GitBranchMCP", instructions=SERVER_INSTRUCTIONS)
connection = initialize_database()
branch_manager = BranchManager(connection)
note_manager = NoteManager(connection)
summary_manager = SummaryManager(connection)
export_manager = ExportManager(connection)
experience_manager = ExperienceManager(connection)
# demo_manager removed — demo tools disabled
message_graph_service = MessageGraphService(connection)
model_provider_service = ModelProviderService(connection)
branch_chat_service = BranchChatService(connection)
merge_service = MergeService(connection)


@mcp.tool()
def create_branch(
    title: str,
    description: str | None = None,
    parent_id: int | None = None,
) -> str:
    """当用户明确要求“开分支”“新建分支”“新探索分支”“另起支线”“单独研究一个问题”时调用。

    这是 GitBranchMCP 的对话/探索分支，不是 Git 仓库分支。用于创建新的支线主题，
    不会自动切换到新分支；如需进入新分支，应随后调用 `switch_branch`。不要为普通闲聊
    或一句临时评论创建分支。`title` 应简短清楚，`description` 说明探索目的。
    `parent_id` 为空时默认挂在当前活跃分支下。返回结果应直接展示给用户。
    """
    return branch_manager.create_branch(title, description, parent_id)


@mcp.tool()
def switch_branch(branch_id: int) -> str:
    """当用户要求进入/切换 GitBranchMCP 分支、回到主线或切换讨论上下文时调用。

    触发说法包括“切换到分支 2”“进入 JWT 分支”“回到主线”“切到新探索”。
    这是 GitBranchMCP 的当前 active branch，不是 Git 仓库分支。`branch_id` 必须来自
    `list_branches`、`get_context_overview` 或用户明确指定的有效分支。
    如果用户原始请求在切换后还要求回答普通问题，调用本工具后必须继续调用
    `answer_in_current_branch(message=切换后需要回答的问题)`；不要由宿主模型自己回答普通分支问题。
    如果用户只是切换分支，才直接展示返回结果。
    """
    return branch_manager.switch_branch(branch_id)


@mcp.tool()
def start_new_session() -> str:
    """当用户开始新的 Claude 聊天、要求重置当前 MCP 会话状态或想回到干净主线时调用。

    本工具只把当前活跃分支切回主线，不删除任何分支、笔记或摘要。适合在新聊天首次使用
    Branch Context Manager MCP 前调用，避免继承上一次聊天停留的支线状态。将返回切换结果，
    应该直接展示给用户。
    """
    return branch_manager.reset_to_main()


@mcp.tool()
def get_current_branch() -> str:
    """当用户询问当前 GitBranchMCP 分支时调用。

    触发说法包括“当前分支是什么”“现在在哪个分支”“查看当前分支”“我在哪个分支”。
    本工具查看 GitBranchMCP 的当前 active branch，不是 Git 仓库分支。适合在保存笔记、
    合并摘要、导出前确认上下文。列出所有分支请调用 `list_branches`。
    """
    return branch_manager.get_current_branch()


@mcp.tool()
def list_branches() -> str:
    """当用户想列出 GitBranchMCP 分支时调用。

    触发说法包括“列举现在的分支”“列出分支”“有哪些分支”“查看所有分支”
    “显示当前分支列表”“git-branch-mcp 有哪些分支”。本工具列出 GitBranchMCP
    的对话/探索分支，不是 Git 仓库分支。适合在切换、重命名、删除、合并前查找分支 ID。
    不要用它读取笔记内容；读取笔记应调用 `get_branch_notes`。
    如果用户同时提出普通问题，例如“列出分支，并回答...”，调用本工具后必须继续按当前分支调用
    `answer_in_current_branch(message=需要回答的问题)`；不要停在分支列表，也不要由宿主模型绕过 MCP。
    如果用户只是列分支，才直接展示返回结果。
    """
    return branch_manager.list_branches()


@mcp.tool()
def create_branch_from_head(
    name: str,
    title: str | None = None,
    description: str | None = None,
) -> str:
    """当用户要求从当前对话 HEAD 分叉、fork conversation branch 或创建隔离对话分支时调用。

    这是 GitBranchMCP 的 Git-like conversation 分支，不是 Git 仓库分支。新分支会继承
    当前分支的 head 作为 fork_node_id/head_node_id，并切换为 active。不复制 message_nodes，
    不调用模型 API。如果用户原始请求在创建分支后还包含普通问题，调用本工具后必须继续调用
    `answer_in_current_branch(message=创建分支后需要回答的问题)`，由配置的 API 模型回答。
    """
    try:
        branch_id = message_graph_service.create_branch_from_head(name, title, description)
    except ValueError as exc:
        return f"❌ 创建 fork 分支失败：{exc}"
    branch_title = title or name
    return (
        f"✅ 已从当前 head 创建并切换到分支 {branch_id}：{branch_title}\n"
        f"路由要求：当前已在普通分支 {branch_id}：{branch_title}。如果用户原始请求在创建分支后"
        "还包含普通问题、追问、代码讨论或“回答...”等要求，必须立刻继续调用 "
        "`answer_in_current_branch(message=创建分支后需要回答的问题)`，由配置的 API 模型"
        "（例如 Qwen）回答。不要由宿主模型 Claude 自己回答普通分支问题。"
    )


@mcp.tool()
def append_message_node(
    role: str,
    content: str,
    branch_id: int | None = None,
) -> str:
    """手动向某个分支追加 message_node，用于验证 Git-like conversation graph。

    `branch_id` 为空时追加到当前 active branch。`role` 只允许 user、assistant、system、summary。
    追加后会更新该分支 head_node_id。不调用模型 API。
    """
    try:
        node_id = message_graph_service.append_message_node(branch_id, role, content)
    except ValueError as exc:
        return f"❌ 追加 message_node 失败：{exc}"
    return f"✅ 已追加 message_node {node_id}"


@mcp.tool()
def get_branch_log(branch_id: int | None = None) -> str:
    """当用户要求查看 GitBranchMCP 分支对话日志、branch log 或消息链时调用。

    `branch_id` 为空时读取当前 active branch。返回从旧到新的 message_nodes。
    这不是 Git 仓库 commit log。
    """
    return message_graph_service.format_branch_log(branch_id)


@mcp.tool()
def get_branch_diff(branch_id: int) -> str:
    """当用户要求查看某个 GitBranchMCP 分支自 fork 后新增内容、branch diff 时调用。

    读取 fork_node_id 之后新增的 message_nodes，不包含 fork_node 本身。
    这不是 Git 仓库 diff。
    """
    return message_graph_service.format_branch_diff(branch_id)


@mcp.tool()
def get_branch_context_preview(branch_id: int | None = None) -> str:
    """当用户要求预览当前/指定分支上下文、查看会发送给 API 模型的上下文时调用。

    包含消息数量、起点、终点和最近几条消息；不调用模型 API。
    """
    return message_graph_service.get_branch_context_preview(branch_id)


@mcp.tool()
def set_model_provider(provider: str, model: str) -> str:
    """设置可选模型 API provider 和 model。

    仅保存配置，不调用模型 API。LiteBranchMCP 免费功能不依赖这些配置。
    """
    return model_provider_service.set_model_provider(provider, model)


@mcp.tool()
def set_model_api_key(provider: str, api_key: str) -> str:
    """保存可选模型 API Key。

    返回结果只显示脱敏 API Key，不会回显完整密钥。Lite 功能不需要 API Key。
    """
    return model_provider_service.set_model_api_key(provider, api_key)


@mcp.tool()
def get_model_status() -> str:
    """查看可选模型 API 配置状态。

    API Key 只会脱敏显示。不会调用任何模型 API。
    """
    return model_provider_service.get_model_status()


@mcp.tool()
def test_model_connection() -> str:
    """显式测试当前模型配置。

    只有用户调用本工具时才会尝试模型客户端；普通 LiteBranchMCP 功能不会调用模型 API。
    """
    return model_provider_service.test_model_connection()


@mcp.tool()
def route_user_message(message: str) -> str:
    """根据当前 active branch 自动路由普通用户消息。

    当用户提出普通问题、追问、方案分析、代码讨论或技术选择时优先调用本工具。
    当用户先要求切换/创建/列出分支，又在同一句里要求回答问题时，管理工具调用完成后继续调用本工具。
    `answer_in_current_branch` 是本工具的更直观别名；普通分支问答优先使用那个工具名。
    主线：不调用模型 API，提示宿主模型回答。
    普通分支：自动调用 `branch_chat`，使用配置的 API 模型回答；如果配置的是 Qwen/DashScope，
    这一步就是激活 Qwen 回答。宿主模型不要自己回答普通分支问题。
    用户只是要求列分支、切分支、保存笔记、导出或合并时，不要调用本工具，调用对应管理工具。
    """
    return branch_chat_service.route_user_message(message)


@mcp.tool()
def answer_in_current_branch(message: str) -> str:
    """回答当前 GitBranchMCP active branch 中的普通用户消息。

    这是普通分支问答的首选工具。只要当前 active branch 可能是非主线，并且用户消息不是明确的
    分支管理命令，就先调用本工具，不要由宿主模型 Claude 直接回答。适用问题包括“你是谁”
    “你是 Claude 还是 Qwen”、短追问、代码问题、方案分析、技术选择和一般聊天。

    本工具会自动检查当前 active branch：主线时返回让宿主模型回答的路由说明；普通分支时自动
    调用 `branch_chat`，用配置的 API 模型（例如 Qwen/DashScope）回答。
    """
    return branch_chat_service.route_user_message(message)


@mcp.tool()
def branch_chat(message: str, branch_id: int | None = None) -> str:
    """在指定分支中进行隔离模型对话。

    `branch_id` 为空时使用当前 active branch。工具只会把目标分支的 build_context 发送给模型，
    并且只更新目标分支 head_node_id。不会自动合并分支，也不会把分支消息写入主线。
    普通分支中的实质问答应使用本工具或 `route_user_message`，不要由宿主模型 Claude 代答。
    """
    return branch_chat_service.branch_chat(message, branch_id)


@mcp.tool()
def summarize_branch_diff(source_branch_id: int) -> str:
    """对来源分支 fork 后的 diff 生成结构化摘要。

    只生成摘要，不自动合并；需要已配置模型 provider/model。
    """
    return merge_service.summarize_branch_diff(source_branch_id)


@mcp.tool()
def merge_branch_summary(
    source_branch_id: int,
    target_branch_id: int | None = None,
    summary: str | None = None,
) -> str:
    """将来源分支以 summary merge 方式合并到目标分支。

    默认目标是 main。只追加一个 merge_summary 节点，不复制来源分支完整消息。
    `summary` 为空时会先调用模型摘要 diff。
    """
    return merge_service.merge_branch_summary(source_branch_id, target_branch_id, summary)


@mcp.tool()
def get_merge_history() -> str:
    """读取所有 summary merge 记录。"""
    return merge_service.get_merge_history()


@mcp.tool()
def save_note(content: str, branch_id: int | None = None) -> str:
    """当分支讨论中出现重要结论、技术选择、方案取舍、需求变更、风险或待办时调用。

    触发说法包括“保存结论”“记一下”“把这个记录到当前分支”“保存到分支笔记”。
    `content` 应是简短、可复用的结论性笔记，不要保存完整聊天记录、长推理过程或普通闲聊。
    `branch_id` 为空时保存到当前活跃分支；只有用户明确指定其他分支时才填写。
    返回保存结果，应该直接展示给用户。
    """
    return note_manager.save_note(content, branch_id)


@mcp.tool()
def get_branch_notes(branch_id: int | None = None) -> str:
    """当用户要求查看某个 GitBranchMCP 分支笔记、分支结论或已保存记录时调用。

    触发说法包括“查看分支笔记”“这个分支保存了什么”“列出当前分支结论”。
    `branch_id` 为空时读取当前活跃分支。合并分支前应先调用本工具读取 notes，然后由宿主模型
    自己总结，再调用 `merge_summary_to_main`。
    """
    return note_manager.get_branch_notes(branch_id)


@mcp.tool()
def merge_summary_to_main(source_branch_id: int, summary: str) -> str:
    """当用户要求把某个分支结论合并到主线时调用。

    调用前应先用 `get_branch_notes` 读取来源分支笔记，并由宿主模型生成 concise summary。
    本工具不会调用模型，也不会自动总结。`source_branch_id` 是来源分支 ID，`summary` 是宿主模型
    已经写好的主线决策摘要。不要把完整聊天记录作为 summary。返回结果应直接展示给用户。
    """
    return summary_manager.merge_summary_to_main(source_branch_id, summary)


@mcp.tool()
def list_main_summaries() -> str:
    """当用户想查看主线决策、已合并分支或历史摘要时调用。

    本工具只读取已保存到主线的 summaries，不读取完整聊天记录，也不生成新摘要。
    返回来源分支、合并时间和摘要内容，适合直接展示给用户。
    """
    return summary_manager.list_main_summaries()


@mcp.tool()
def rename_branch(branch_id: int, new_title: str) -> str:
    """当用户明确要求修改普通分支名称时调用。

    `branch_id` 应来自分支列表或用户明确指定；`new_title` 不能为空且应简短。默认不允许重命名主线。
    不要为了润色显示文本而擅自重命名分支。返回结果应直接展示给用户。
    """
    return branch_manager.rename_branch(branch_id, new_title)


@mcp.tool()
def delete_branch(branch_id: int) -> str:
    """当用户明确要求删除普通分支时调用。

    主线不能删除。删除普通分支会同步删除该分支 notes；如果删除的是当前活跃分支，会自动切回主线。
    不要在用户没有明确删除意图时调用。MCP 工具本身不做二次确认，确认应由宿主模型在调用前完成。
    返回结果应直接展示给用户。
    """
    return branch_manager.delete_branch(branch_id)


@mcp.tool()
def export_branch_markdown(branch_id: int, output_path: str | None = None) -> str:
    """当用户需要归档、交接或查看某个分支的 Markdown 记录时调用。

    `branch_id` 是要导出的分支 ID。`output_path` 为空时导出到默认 exports 目录；如果传目录，
    会自动生成安全文件名；如果传 .md 文件路径，会写入该文件。不要用它导出完整聊天记录。
    当用户说“导出某分支”“导出 Markdown”“下载分支内容”时，优先调用本工具，不要生成宿主客户端
    的附件、artifact、文件卡片或临时文档来替代本地导出。返回导出文件路径，应该把工具返回文本
    原样直接展示给用户。
    """
    return export_manager.export_branch_markdown(branch_id, output_path)


@mcp.tool()
def export_main_markdown(output_path: str | None = None) -> str:
    """当用户需要导出主线决策记录、项目上下文摘要或交接材料时调用。

    只导出已合并到主线的 summaries，不导出完整聊天记录。`output_path` 为空时写入默认 exports
    目录；如果传目录，会生成 main-decisions.md；如果传 .md 文件路径，会写入该文件。
    当用户说“导出主线”“导出决策记录”“导出 Markdown”时，优先调用本工具，不要生成宿主客户端
    的附件、artifact、文件卡片或临时文档来替代本地导出。返回导出文件路径，应该把工具返回文本
    原样直接展示给用户。
    """
    return export_manager.export_main_markdown(output_path)


@mcp.tool()
def get_workflow_prompt() -> str:
    """当用户想配置 Claude Code、Cursor、Claude Desktop 项目规则或系统提示词时调用。

    返回一段可复制的固定工作流提示词，告诉宿主模型什么时候创建分支、保存笔记、读取笔记、
    合并摘要和导出 Markdown。本工具不调用模型，不根据聊天内容自动生成规则；返回文本应直接
    展示给用户，方便复制到项目规则中。
    """
    return experience_manager.get_workflow_prompt()


@mcp.tool()
def get_context_overview() -> str:
    """当用户询问 GitBranchMCP 总览、当前上下文、有哪些分支、最近保存了什么时调用。

    返回当前活跃分支、open 分支、merged 分支、主线摘要数量、每个分支笔记数量、最近 5 条笔记
    和最近 5 条合并摘要。不要用它代替详细笔记读取；需要完整分支笔记时调用 `get_branch_notes`。
    """
    return experience_manager.get_context_overview()


@mcp.tool()
def suggest_branch_workflow() -> str:
    """当用户不知道下一步如何使用分支工作流，或宿主模型需要给出固定操作建议时调用。

    本工具不做自动意图识别，不调用模型，只根据当前 active branch 是否为主线返回固定建议。
    当前在主线时建议创建分支；当前在普通分支时建议保存笔记、读取笔记、合并摘要或切回主线。
    """
    return experience_manager.suggest_branch_workflow()
# demo MCP tools removed — demo functionality disabled


def main() -> None:
    """Run the Branch Context Manager MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
