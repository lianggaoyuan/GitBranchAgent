"""Branch management business logic."""

from __future__ import annotations

import sqlite3


class BranchManager:
    """Manage branch lifecycle and active branch state."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create_branch(
        self,
        title: str,
        description: str | None = None,
        parent_id: int | None = None,
    ) -> str:
        title = title.strip()
        if not title:
            return "❌ 分支标题不能为空。"

        if parent_id is not None and self.get_branch_row(parent_id) is None:
            return f"❌ 创建失败：分支 {parent_id} 不存在。"

        if parent_id is None:
            current = self.get_current_branch_row()
            parent_id = int(current["id"]) if current is not None else None

        try:
            with self.connection:
                cursor = self.connection.execute(
                    """
                    INSERT INTO branches (title, description, parent_id, status, is_main, is_active)
                    VALUES (?, ?, ?, 'open', 0, 0)
                    """,
                    (title, description, parent_id),
                )
                branch_id = int(cursor.lastrowid)
        except sqlite3.Error as exc:
            return f"❌ 创建分支失败：数据库错误：{exc}"

        return f"✅ 已创建分支 {branch_id}：{title}"

    def switch_branch(self, branch_id: int) -> str:
        branch = self.get_branch_row(branch_id)
        if branch is None:
            return f"❌ 切换失败：分支 {branch_id} 不存在。"

        try:
            with self.connection:
                self.connection.execute("UPDATE branches SET is_active = 0")
                self.connection.execute(
                    """
                    UPDATE branches
                    SET is_active = 1, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (branch_id,),
                )
        except sqlite3.Error as exc:
            return f"❌ 切换分支失败：数据库错误：{exc}"

        return f"✅ 已切换到分支 {branch_id}：{branch['title']}"

    def reset_to_main(self) -> str:
        main_branch = self.get_main_branch_row()
        if main_branch is None:
            return "❌ 重置失败：找不到主线分支。"
        return self.switch_branch(int(main_branch["id"]))

    def get_current_branch(self) -> str:
        branch = self.get_current_branch_row()
        if branch is None:
            return "❌ 当前没有活跃分支。"

        marker = "（主线）" if branch["is_main"] else ""
        description = branch["description"] or "无描述"
        return (
            f"当前分支：{branch['title']}{marker}\n"
            f"ID：{branch['id']}\n"
            f"状态：{branch['status']}\n"
            f"描述：{description}"
        )

    def list_branches(self) -> str:
        rows = self.connection.execute(
            """
            SELECT
                b.id,
                b.title,
                b.description,
                b.status,
                b.is_main,
                b.is_active,
                b.created_at,
                COUNT(n.id) AS note_count
            FROM branches b
            LEFT JOIN notes n ON n.branch_id = b.id
            GROUP BY b.id
            ORDER BY b.is_main DESC, b.id ASC
            """
        ).fetchall()

        if not rows:
            return "暂无分支。"

        lines = ["分支列表："]
        for row in rows:
            active = "当前" if row["is_active"] else "非当前"
            main = "主线" if row["is_main"] else "分支"
            lines.append(
                f"- [{row['id']}] {row['title']} | {main} | {active} | "
                f"状态：{row['status']} | 笔记：{row['note_count']} 条"
            )

        return "\n".join(lines)

    def rename_branch(self, branch_id: int, new_title: str) -> str:
        new_title = new_title.strip()
        if not new_title:
            return "❌ 新分支标题不能为空。"

        branch = self.get_branch_row(branch_id)
        if branch is None:
            return f"❌ 重命名失败：分支 {branch_id} 不存在。"
        if branch["is_main"]:
            return "❌ 重命名失败：主线不能重命名。"

        try:
            with self.connection:
                self.connection.execute(
                    """
                    UPDATE branches
                    SET title = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (new_title, branch_id),
                )
        except sqlite3.Error as exc:
            return f"❌ 重命名分支失败：数据库错误：{exc}"

        return f"✅ 已将分支 {branch_id} 重命名为：{new_title}"

    def delete_branch(self, branch_id: int) -> str:
        branch = self.get_branch_row(branch_id)
        if branch is None:
            return f"❌ 删除失败：分支 {branch_id} 不存在。"
        if branch["is_main"]:
            return "❌ 删除失败：主线不能删除。"

        main_branch = self.get_main_branch_row()
        if main_branch is None:
            return "❌ 删除失败：找不到主线分支。"

        was_active = bool(branch["is_active"])

        try:
            with self.connection:
                self.connection.execute(
                    "UPDATE branches SET parent_id = NULL WHERE parent_id = ?",
                    (branch_id,),
                )
                self.connection.execute(
                    "UPDATE summaries SET source_branch_id = NULL WHERE source_branch_id = ?",
                    (branch_id,),
                )
                self.connection.execute("DELETE FROM notes WHERE branch_id = ?", (branch_id,))
                self.connection.execute("DELETE FROM branches WHERE id = ?", (branch_id,))

                if was_active:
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
            return f"❌ 删除分支失败：数据库错误：{exc}"

        if was_active:
            return f"✅ 已删除分支 {branch_id}：{branch['title']}，当前分支已切回主线。"
        return f"✅ 已删除分支 {branch_id}：{branch['title']}"

    def get_branch_row(self, branch_id: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM branches WHERE id = ?",
            (branch_id,),
        ).fetchone()

    def get_current_branch_row(self) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM branches WHERE is_active = 1 ORDER BY id LIMIT 1"
        ).fetchone()

    def get_main_branch_row(self) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM branches WHERE is_main = 1 ORDER BY id LIMIT 1"
        ).fetchone()
