"""Host-model experience helpers for V3."""

from __future__ import annotations

import sqlite3

from branch_context_manager.core.branch_manager import BranchManager


class ExperienceManager:
    """Provide prompts and overview text that help MCP clients use the tools well."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.branch_manager = BranchManager(connection)

    def get_workflow_prompt(self) -> str:
        """Return recommended project rules for Claude Code, Cursor, or similar clients."""
        return """# Branch Context Manager MCP 使用规则

你可以使用 Branch Context Manager MCP 管理长对话中的主线和支线记忆。这个 MCP Server 不调用任何模型 API，只负责本地状态管理和 SQLite 存储。

使用规则：

1. 每个新的 Claude 聊天首次使用本 MCP 时，优先调用 `start_new_session`，把当前活跃分支重置回主线；这不会删除任何数据。
2. 当用户说“开一个分支”“另起一条线”“这个问题先单独研究”“开支线”等表达时，调用 `create_branch`。
3. 当用户明确要切换讨论对象、回到主线、进入某个分支时，调用 `switch_branch`。
4. 当用户在当前分支中得到重要结论、技术选择、方案取舍、需求变更、风险、待办事项时，主动调用 `save_note` 保存简短笔记。
5. 不要把普通聊天、完整推理过程或整段对话强行保存为笔记。只保存以后可能影响任务的结论性信息。
6. 当用户说“合并这个分支”“把结论并回主线”“沉淀为主线决策”时，先调用 `get_branch_notes` 读取该分支笔记，由你自己总结出 concise summary，再调用 `merge_summary_to_main`。合并完成后 MCP 会把当前活跃分支切回主线。
7. `merge_summary_to_main` 的 summary 参数必须由宿主模型生成并传入。不要要求 MCP Server 自动总结。
8. 当用户需要查看当前状态时，优先调用 `get_context_overview`。
9. 当用户需要导出记录、导出 Markdown、下载分支内容、归档分支或导出主线决策时，必须调用 `export_branch_markdown` 或 `export_main_markdown`，不要用宿主客户端的附件、artifact、文件卡片或临时文档替代 MCP 导出。
10. 调用导出工具时，如果用户没有指定路径，使用 MCP 默认 exports 目录；如果用户指定了路径，原样传给工具。导出完成后必须把工具返回的本地绝对路径原样展示给用户。
11. MCP Server 只负责状态管理和存储，不负责生成普通 AI 回复，不接 Claude API / OpenAI API / 任何模型 API。
12. 始终把工具返回结果直接、简洁地展示给用户。
"""

    def get_context_overview(self) -> str:
        """Return current active branch, branch groups, counts, and recent records."""
        current = self.branch_manager.get_current_branch_row()
        open_branches = self._branches_by_status("open")
        merged_branches = self._branches_by_status("merged")
        note_counts = self._note_counts()
        summary_count = self._main_summary_count()
        recent_notes = self._recent_notes()
        recent_summaries = self._recent_summaries()

        lines = ["项目上下文总览：", ""]

        if current is None:
            lines.append("当前活跃分支：无")
        else:
            marker = "（主线）" if current["is_main"] else ""
            lines.append(f"当前活跃分支：[{current['id']}] {current['title']}{marker}")

        lines.extend(["", f"Open 分支：{len(open_branches)} 个"])
        if open_branches:
            for branch in open_branches:
                count = note_counts.get(int(branch["id"]), 0)
                active = "，当前" if branch["is_active"] else ""
                main = "，主线" if branch["is_main"] else ""
                lines.append(f"- [{branch['id']}] {branch['title']}（笔记 {count} 条{main}{active}）")
        else:
            lines.append("- 无")

        lines.extend(["", f"Merged 分支：{len(merged_branches)} 个"])
        if merged_branches:
            for branch in merged_branches:
                count = note_counts.get(int(branch["id"]), 0)
                lines.append(f"- [{branch['id']}] {branch['title']}（笔记 {count} 条）")
        else:
            lines.append("- 无")

        lines.extend(["", f"主线已合并摘要数量：{summary_count} 条"])

        lines.extend(["", "最近 5 条笔记："])
        if recent_notes:
            for note in recent_notes:
                lines.append(
                    f"- [{note['id']}] 分支 {note['branch_id']}：{note['branch_title']} | "
                    f"{note['content']}（{note['created_at']}）"
                )
        else:
            lines.append("- 无")

        lines.extend(["", "最近 5 条合并摘要："])
        if recent_summaries:
            for summary in recent_summaries:
                source = self._source_label(summary["source_branch_id"], summary["source_title"])
                lines.append(f"- [{summary['id']}] {source} | {summary['content']}（{summary['created_at']}）")
        else:
            lines.append("- 无")

        return "\n".join(lines)

    def suggest_branch_workflow(self) -> str:
        """Return fixed workflow suggestions based on whether the active branch is mainline."""
        current = self.branch_manager.get_current_branch_row()
        if current is None:
            return (
                "当前没有活跃分支。建议先调用 `get_context_overview` 检查数据库状态；"
                "如果主线缺失，请重新初始化数据库。"
            )

        if current["is_main"]:
            return (
                f"当前在主线：[{current['id']}] {current['title']}\n\n"
                "建议工作流：\n"
                "1. 如果出现支线问题，调用 `create_branch` 创建分支。\n"
                "2. 进入分支后围绕该支线讨论，重要结论用 `save_note` 保存。\n"
                "3. 支线形成结论后，读取分支笔记并由宿主模型总结，再调用 `merge_summary_to_main`。\n"
                "4. 需要沉淀项目记忆时，调用 `export_main_markdown` 导出主线决策。"
            )

        return (
            f"当前在分支：[{current['id']}] {current['title']}\n\n"
            "建议工作流：\n"
            "1. 如果得到技术选择、方案取舍、风险或待办，调用 `save_note` 保存。\n"
            "2. 需要查看本分支材料时，调用 `get_branch_notes`。\n"
            "3. 用户要求合并时，先读取笔记，由宿主模型总结，再调用 `merge_summary_to_main`。\n"
            "4. 合并后可调用 `switch_branch` 切回主线。\n"
            "5. 需要交接或归档时，调用 `export_branch_markdown`。"
        )

    def _branches_by_status(self, status: str) -> list[sqlite3.Row]:
        return self.connection.execute(
            """
            SELECT id, title, status, is_main, is_active
            FROM branches
            WHERE status = ?
            ORDER BY is_main DESC, id ASC
            """,
            (status,),
        ).fetchall()

    def _note_counts(self) -> dict[int, int]:
        rows = self.connection.execute(
            """
            SELECT branch_id, COUNT(*) AS note_count
            FROM notes
            GROUP BY branch_id
            """
        ).fetchall()
        return {int(row["branch_id"]): int(row["note_count"]) for row in rows}

    def _main_summary_count(self) -> int:
        main = self.branch_manager.get_main_branch_row()
        if main is None:
            return 0
        row = self.connection.execute(
            "SELECT COUNT(*) AS count FROM summaries WHERE target_branch_id = ?",
            (int(main["id"]),),
        ).fetchone()
        return int(row["count"])

    def _recent_notes(self) -> list[sqlite3.Row]:
        return self.connection.execute(
            """
            SELECT n.id, n.branch_id, n.content, n.created_at, b.title AS branch_title
            FROM notes n
            JOIN branches b ON b.id = n.branch_id
            ORDER BY n.created_at DESC, n.id DESC
            LIMIT 5
            """
        ).fetchall()

    def _recent_summaries(self) -> list[sqlite3.Row]:
        main = self.branch_manager.get_main_branch_row()
        if main is None:
            return []
        return self.connection.execute(
            """
            SELECT
                s.id,
                s.source_branch_id,
                s.content,
                s.created_at,
                b.title AS source_title
            FROM summaries s
            LEFT JOIN branches b ON b.id = s.source_branch_id
            WHERE s.target_branch_id = ?
            ORDER BY s.created_at DESC, s.id DESC
            LIMIT 5
            """,
            (int(main["id"]),),
        ).fetchall()

    @staticmethod
    def _source_label(source_branch_id: int | None, source_title: str | None) -> str:
        if source_branch_id is None:
            return "已删除分支"
        if source_title is None:
            return f"分支 {source_branch_id}（已删除）"
        return f"分支 {source_branch_id}：{source_title}"
