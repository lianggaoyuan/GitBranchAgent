"""Markdown export helpers for V2."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.message_graph_service import MessageGraphService


DEFAULT_EXPORT_DIR = Path("exports")


class ExportManager:
    """Export branch notes and mainline decisions as Markdown."""

    def __init__(self, connection: sqlite3.Connection, export_dir: Path | None = None) -> None:
        self.connection = connection
        self.export_dir = export_dir or DEFAULT_EXPORT_DIR
        self.branch_manager = BranchManager(connection)
        self.graph = MessageGraphService(connection)

    def export_branch_markdown(self, branch_id: int, output_path: str | None = None) -> str:
        branch = self.branch_manager.get_branch_row(branch_id)
        if branch is None:
            return f"❌ 导出失败：分支 {branch_id} 不存在。"

        path = self._resolve_output_path(
            output_path,
            f"branch-{branch_id}-{self._safe_filename(branch['title'])}.md",
        )

        notes = self.connection.execute(
            """
            SELECT id, content, created_at
            FROM notes
            WHERE branch_id = ?
            ORDER BY created_at ASC, id ASC
            """,
            (branch_id,),
        ).fetchall()
        summaries = self.connection.execute(
            """
            SELECT
                s.id,
                s.source_branch_id,
                s.target_branch_id,
                s.content,
                s.created_at,
                source.title AS source_title,
                target.title AS target_title
            FROM summaries s
            LEFT JOIN branches source ON source.id = s.source_branch_id
            LEFT JOIN branches target ON target.id = s.target_branch_id
            WHERE s.source_branch_id = ? OR s.target_branch_id = ?
            ORDER BY s.created_at ASC, s.id ASC
            """,
            (branch_id, branch_id),
        ).fetchall()

        lines = [
            f"# 分支 {branch['id']}：{branch['title']}",
            "",
            f"- 状态：{branch['status']}",
            f"- 是否主线：{'是' if branch['is_main'] else '否'}",
            f"- 是否当前活跃：{'是' if branch['is_active'] else '否'}",
            f"- 创建时间：{branch['created_at']}",
            "",
            "## 描述",
            "",
            branch["description"] or "无描述。",
            "",
            "## 笔记",
            "",
        ]

        if notes:
            for note in notes:
                lines.append(f"- [{note['id']}] {note['content']}（{note['created_at']}）")
        else:
            lines.append("暂无笔记。")

        lines.extend(["", "## 相关摘要", ""])
        if summaries:
            for summary in summaries:
                source = self._summary_branch_label(summary["source_branch_id"], summary["source_title"])
                target = self._summary_branch_label(summary["target_branch_id"], summary["target_title"])
                lines.append(
                    f"- [{summary['id']}] {source} -> {target}（{summary['created_at']}）\n"
                    f"  {summary['content']}"
                )
        else:
            lines.append("暂无相关摘要。")

        lines.extend(["", "## Branch Log", ""])
        try:
            log = self.graph.get_branch_log(branch_id)
        except ValueError:
            log = []
        if log:
            for node in log:
                lines.append(
                    f"- [{node.id}] parent={node.parent_id} role={node.role} "
                    f"type={node.node_type}\n  {node.content}"
                )
        else:
            lines.append("暂无 message log。")

        lines.extend(["", "## Branch Diff", ""])
        try:
            diff = self.graph.get_branch_diff(branch_id)
        except ValueError:
            diff = []
        if diff:
            for node in diff:
                lines.append(
                    f"- [{node.id}] parent={node.parent_id} role={node.role} "
                    f"type={node.node_type}\n  {node.content}"
                )
        else:
            lines.append("暂无 branch diff。")

        return self._write_markdown(path, lines)

    def export_main_markdown(self, output_path: str | None = None) -> str:
        main_branch = self.branch_manager.get_main_branch_row()
        if main_branch is None:
            return "❌ 导出失败：找不到主线分支。"

        path = self._resolve_output_path(output_path, "main-decisions.md")
        summaries = self.connection.execute(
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

        lines = [
            f"# 主线决策记录：{main_branch['title']}",
            "",
            f"- 主线 ID：{main_branch['id']}",
            f"- 导出内容：所有合并到主线的摘要",
            "",
            "## 合并摘要",
            "",
        ]

        if summaries:
            for summary in summaries:
                source = self._summary_branch_label(summary["source_branch_id"], summary["source_title"])
                lines.append(
                    f"### 摘要 {summary['id']}：{source}",
                )
                lines.extend([f"- 合并时间：{summary['created_at']}", "", summary["content"], ""])
        else:
            lines.append("暂无合并摘要。")

        merges = self.connection.execute(
            """
            SELECT
                m.id,
                m.source_branch_id,
                m.target_branch_id,
                m.merge_type,
                m.summary,
                m.created_at,
                source.title AS source_title,
                target.title AS target_title
            FROM merges m
            LEFT JOIN branches source ON source.id = m.source_branch_id
            LEFT JOIN branches target ON target.id = m.target_branch_id
            WHERE m.target_branch_id = ?
            ORDER BY m.created_at ASC, m.id ASC
            """,
            (int(main_branch["id"]),),
        ).fetchall()

        lines.extend(["", "## Merge History", ""])
        if merges:
            for merge in merges:
                source = self._summary_branch_label(merge["source_branch_id"], merge["source_title"])
                target = self._summary_branch_label(merge["target_branch_id"], merge["target_title"])
                lines.append(
                    f"- [{merge['id']}] {source} -> {target} | "
                    f"type={merge['merge_type']} | {merge['created_at']}\n"
                    f"  {merge['summary']}"
                )
        else:
            lines.append("暂无 merge history。")

        return self._write_markdown(path, lines)

    def _resolve_output_path(self, output_path: str | None, default_filename: str) -> Path:
        if output_path is None:
            return self.export_dir / default_filename

        path = Path(output_path)
        if path.suffix.lower() != ".md":
            return path / default_filename
        return path

    @staticmethod
    def _safe_filename(value: str) -> str:
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", value.strip())
        safe = re.sub(r"\s+", "-", safe)
        safe = safe.strip(".-")
        return safe or "untitled"

    @staticmethod
    def _summary_branch_label(branch_id: int | None, title: str | None) -> str:
        if branch_id is None:
            return "已删除分支"
        if title is None:
            return f"分支 {branch_id}（已删除）"
        return f"分支 {branch_id}：{title}"

    @staticmethod
    def _write_markdown(path: Path, lines: list[str]) -> str:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
        return f"✅ 已导出 Markdown：{path.resolve()}"
