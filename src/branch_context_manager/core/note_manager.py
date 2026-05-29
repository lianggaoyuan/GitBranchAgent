"""Branch note management business logic."""

from __future__ import annotations

import sqlite3

from branch_context_manager.core.branch_manager import BranchManager


class NoteManager:
    """Save and read notes for branches."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.branch_manager = BranchManager(connection)

    def save_note(self, content: str, branch_id: int | None = None) -> str:
        content = content.strip()
        if not content:
            return "❌ 笔记内容不能为空。"

        branch = self._resolve_branch(branch_id)
        if branch is None:
            if branch_id is None:
                return "❌ 保存失败：当前没有活跃分支。"
            return f"❌ 保存失败：分支 {branch_id} 不存在。"

        try:
            with self.connection:
                cursor = self.connection.execute(
                    """
                    INSERT INTO notes (workspace_id, branch_id, content, source)
                    VALUES (?, ?, ?, 'manual')
                    """,
                    (branch["workspace_id"], int(branch["id"]), content),
                )
                note_id = int(cursor.lastrowid)
        except sqlite3.Error as exc:
            return f"❌ 保存笔记失败：数据库错误：{exc}"

        return f"✅ 已保存笔记 {note_id} 到分支 {branch['id']}：{branch['title']}"

    def get_branch_notes(self, branch_id: int | None = None) -> str:
        branch = self._resolve_branch(branch_id)
        if branch is None:
            if branch_id is None:
                return "❌ 读取失败：当前没有活跃分支。"
            return f"❌ 读取失败：分支 {branch_id} 不存在。"

        notes = self.connection.execute(
            """
            SELECT id, content, source, created_at
            FROM notes
            WHERE branch_id = ?
            ORDER BY id ASC
            """,
            (int(branch["id"]),),
        ).fetchall()

        if not notes:
            return f"分支 {branch['id']}：{branch['title']} 当前没有笔记。"

        lines = [f"分支 {branch['id']}：{branch['title']} 共有 {len(notes)} 条笔记："]
        for note in notes:
            lines.append(f"- [{note['id']}] {note['content']}（{note['created_at']}）")

        return "\n".join(lines)

    def _resolve_branch(self, branch_id: int | None) -> sqlite3.Row | None:
        if branch_id is None:
            return self.branch_manager.get_current_branch_row()
        return self.branch_manager.get_branch_row(branch_id)
