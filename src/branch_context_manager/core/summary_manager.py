"""Summary merge management for V2."""

from __future__ import annotations

import sqlite3

from branch_context_manager.core.branch_manager import BranchManager


class SummaryManager:
    """Store branch summaries that have been merged into the mainline."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.branch_manager = BranchManager(connection)

    def merge_summary_to_main(self, source_branch_id: int, summary: str) -> str:
        summary = summary.strip()
        if not summary:
            return "❌ 合并失败：摘要内容不能为空。"

        source_branch = self.branch_manager.get_branch_row(source_branch_id)
        if source_branch is None:
            return f"❌ 合并失败：来源分支 {source_branch_id} 不存在。"

        main_branch = self.branch_manager.get_main_branch_row(
            int(source_branch["workspace_id"]) if source_branch["workspace_id"] is not None else None
        )
        if main_branch is None:
            return "❌ 合并失败：找不到主线分支。"

        try:
            with self.connection:
                self.connection.execute(
                    """
                    INSERT INTO summaries (
                        workspace_id, source_branch_id, target_branch_id, content
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        main_branch["workspace_id"],
                        source_branch_id,
                        int(main_branch["id"]),
                        summary,
                    ),
                )
                if not source_branch["is_main"]:
                    self.connection.execute(
                        """
                        UPDATE branches
                        SET status = 'merged', updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                        """,
                        (source_branch_id,),
                    )
                    self.connection.execute("UPDATE branches SET is_active = 0")
                    self.connection.execute(
                        """
                        UPDATE branches
                        SET is_active = 1, updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                        """,
                        (int(main_branch["id"]),),
                    )
        except sqlite3.Error as exc:
            return f"❌ 合并摘要失败：数据库错误：{exc}"

        return f"✅ 已将分支 {source_branch_id}：{source_branch['title']} 的摘要合并到主线"

    def list_main_summaries(self) -> str:
        main_branch = self.branch_manager.get_main_branch_row()
        if main_branch is None:
            return "❌ 读取失败：找不到主线分支。"

        rows = self.connection.execute(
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
            ORDER BY s.created_at ASC, s.id ASC
            """,
            (int(main_branch["id"]),),
        ).fetchall()

        if not rows:
            return "主线当前没有合并摘要。"

        lines = [f"主线合并历史：共 {len(rows)} 条"]
        for row in rows:
            source = self._format_source(row["source_branch_id"], row["source_title"])
            lines.append(f"- [{row['id']}] 来源：{source} | 时间：{row['created_at']}\n  {row['content']}")

        return "\n".join(lines)

    @staticmethod
    def _format_source(source_branch_id: int | None, source_title: str | None) -> str:
        if source_branch_id is None:
            return "已删除分支"
        if source_title is None:
            return f"分支 {source_branch_id}（已删除）"
        return f"分支 {source_branch_id}：{source_title}"
