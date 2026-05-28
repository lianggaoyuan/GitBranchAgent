"""MCP server entry point for Branch Context Manager MCP V3.5."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.demo_manager import DemoManager
from branch_context_manager.core.experience_manager import ExperienceManager
from branch_context_manager.core.export_manager import ExportManager
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


mcp = FastMCP("Branch Context Manager MCP")
connection = initialize_database()
branch_manager = BranchManager(connection)
note_manager = NoteManager(connection)
summary_manager = SummaryManager(connection)
export_manager = ExportManager(connection)
experience_manager = ExperienceManager(connection)
demo_manager = DemoManager(connection)


@mcp.tool()
def create_branch(
    title: str,
    description: str | None = None,
    parent_id: int | None = None,
) -> str:
    """当用户明确要求“开分支”“另起支线”“单独研究一个问题”时调用。

    用于创建新的支线主题，不会自动切换到新分支；如需进入新分支，应随后调用
    `switch_branch`。不要为普通闲聊或一句临时评论创建分支。`title` 应简短清楚，
    `description` 说明探索目的，`parent_id` 为空时默认挂在当前活跃分支下。将返回
    创建结果，应该直接展示给用户。
    """
    return branch_manager.create_branch(title, description, parent_id)


@mcp.tool()
def switch_branch(branch_id: int) -> str:
    """当用户要求进入某个分支、回到主线或切换讨论上下文时调用。

    `branch_id` 必须来自 `list_branches`、`get_context_overview` 或用户明确指定的有效分支。
    不要在没有用户意图时频繁切换。调用后数据库中只会有一个 active 分支。将返回
    切换结果，应该直接展示给用户。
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
    """当需要确认当前讨论正处于哪个分支时调用。

    适合在保存笔记、合并摘要、导出前确认上下文。不要用它替代 `list_branches`
    或 `get_context_overview`。将返回当前活跃分支的 ID、标题、状态和描述。
    """
    return branch_manager.get_current_branch()


@mcp.tool()
def list_branches() -> str:
    """当用户想查看有哪些分支、分支状态或当前活跃分支时调用。

    适合在切换、重命名、删除、合并前查找分支 ID。不要用它读取笔记内容；
    读取笔记应调用 `get_branch_notes`。返回结果适合直接展示给用户。
    """
    return branch_manager.list_branches()


@mcp.tool()
def save_note(content: str, branch_id: int | None = None) -> str:
    """当分支讨论中出现重要结论、技术选择、方案取舍、需求变更、风险或待办时调用。

    `content` 应是简短、可复用的结论性笔记，不要保存完整聊天记录、长推理过程或普通闲聊。
    `branch_id` 为空时保存到当前活跃分支；只有用户明确指定其他分支时才填写。
    返回保存结果，应该直接展示给用户。
    """
    return note_manager.save_note(content, branch_id)


@mcp.tool()
def get_branch_notes(branch_id: int | None = None) -> str:
    """当需要查看某个分支已保存的结论、为合并摘要做准备或用户要求看分支笔记时调用。

    `branch_id` 为空时读取当前活跃分支。合并分支前应先调用本工具读取 notes，然后由宿主模型
    自己总结，再调用 `merge_summary_to_main`。不要期待 MCP Server 自动总结。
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
    """当用户询问“当前上下文”“有哪些分支”“最近保存了什么”“主线合并了什么”时调用。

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


@mcp.tool()
def create_demo_data() -> str:
    """当用户想快速演示 Free Mode 能力或准备作品集展示时调用。

    会重置当前本地数据库中的分支、笔记和摘要，然后创建固定 demo：主线为“开发 FastAPI 登录系统”，
    三个分支分别是 JWT 算法选择、Refresh Token 设计、密码哈希方案，并写入 notes 和主线 summaries。
    不调用任何模型 API。不要在用户真实项目数据未备份时擅自调用。
    """
    return demo_manager.create_demo_data()


@mcp.tool()
def reset_demo_data() -> str:
    """当用户明确要求清空演示数据或恢复 demo 初始状态时调用。

    会删除所有普通分支、notes 和 summaries，仅保留主线分支。这个工具用于演示环境整理，
    不应在用户真实项目数据上擅自调用。返回结果应直接展示给用户。
    """
    return demo_manager.reset_demo_data()


@mcp.tool()
def export_demo_markdown(output_path: str | None = None) -> str:
    """当用户完成 demo 数据生成后，需要一次性导出演示 Markdown 文件时调用。

    会导出主线决策记录和三个 demo 分支记录。`output_path` 为空时导出到 `exports/demo`；
    传入目录时导出到该目录。不会导出完整聊天记录。调用前应先调用 `create_demo_data`。
    """
    return demo_manager.export_demo_markdown(output_path)


def main() -> None:
    """Run the Branch Context Manager MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
