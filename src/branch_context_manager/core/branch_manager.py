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
        workspace_id: int | None = None,
    ) -> str:
        try:
            branch = self.create_branch_row(title, description, parent_id, workspace_id)
        except ValueError as exc:
            return f"❌ 创建失败：{exc}"
        except sqlite3.Error as exc:
            return f"❌ 创建分支失败：数据库错误：{exc}"

        branch_id = int(branch["id"])
        title = branch["title"]
        return (
            f"✅ 已创建分支 {branch_id}：{title}\n"
            f"{self._branch_chat_instruction(branch_id, title)}"
        )

    def create_branch_row(
        self,
        title: str,
        description: str | None = None,
        parent_id: int | None = None,
        workspace_id: int | None = None,
    ) -> sqlite3.Row:
        title = title.strip()
        if not title:
            raise ValueError("分支标题不能为空")

        parent_branch = None
        if parent_id is not None:
            parent_branch = self.get_branch_row(parent_id)
            if parent_branch is None:
                raise ValueError(f"分支 {parent_id} 不存在")

        if parent_id is None and workspace_id is not None:
            parent_branch = self.get_main_branch_row(workspace_id)
            parent_id = int(parent_branch["id"]) if parent_branch is not None else None
        elif parent_id is None:
            current = self.get_current_branch_row()
            parent_id = int(current["id"]) if current is not None else None
            parent_branch = current

        if workspace_id is None and parent_branch is not None:
            workspace_id = int(parent_branch["workspace_id"])
        if workspace_id is None:
            workspace_id = self._get_default_workspace_id()
        if self._get_workspace_row(workspace_id) is None:
            raise ValueError(f"workspace {workspace_id} 不存在")
        if (
            parent_branch is not None
            and parent_branch["workspace_id"] is not None
            and int(parent_branch["workspace_id"]) != workspace_id
        ):
            raise ValueError("parent branch 不属于指定 workspace")

        fork_node_id = None
        if parent_branch is not None:
            fork_node_id = parent_branch["head_node_id"]

        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO branches (
                    workspace_id, title, description, parent_id, status, is_main, is_active,
                    fork_node_id, head_node_id
                )
                VALUES (?, ?, ?, ?, 'open', 0, 0, ?, ?)
                """,
                (workspace_id, title, description, parent_id, fork_node_id, fork_node_id),
            )
            branch_id = int(cursor.lastrowid)

        branch = self.get_branch_row(branch_id)
        if branch is None:
            raise RuntimeError("failed to create branch")
        return branch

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

        result = f"✅ 已切换到分支 {branch_id}：{branch['title']}"
        if branch["is_main"]:
            return result
        return f"{result}\n{self._branch_chat_instruction(branch_id, branch['title'])}"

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

    def list_branches(self, workspace_id: int | None = None) -> str:
        params: tuple[int, ...] = ()
        workspace_filter = ""
        if workspace_id is not None:
            workspace_filter = "WHERE b.workspace_id = ?"
            params = (workspace_id,)

        rows = self.connection.execute(
            f"""
            SELECT
                b.id,
                b.workspace_id,
                b.title,
                b.description,
                b.status,
                b.is_main,
                b.is_active,
                b.created_at,
                COUNT(n.id) AS note_count
            FROM branches b
            LEFT JOIN notes n ON n.branch_id = b.id
            {workspace_filter}
            GROUP BY b.id
            ORDER BY b.workspace_id ASC, b.is_main DESC, b.id ASC
            """,
            params,
        ).fetchall()

        if not rows:
            return "暂无分支。"

        lines = ["分支列表："]
        for row in rows:
            active = "当前" if row["is_active"] else "非当前"
            main = "主线" if row["is_main"] else "分支"
            lines.append(
                f"- [{row['id']}] {row['title']} | workspace={row['workspace_id']} | "
                f"{main} | {active} | "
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

    def update_branch(
        self,
        branch_id: int,
        title: str | None = None,
        description: str | None = None,
    ) -> sqlite3.Row | None:
        branch = self.get_branch_row(branch_id)
        if branch is None:
            return None
        if branch["is_main"] and title is not None and title.strip() != branch["title"]:
            raise ValueError("主线不能重命名")

        next_title = branch["title"] if title is None else title.strip()
        if not next_title:
            raise ValueError("分支标题不能为空")
        next_description = branch["description"] if description is None else description

        with self.connection:
            self.connection.execute(
                """
                UPDATE branches
                SET title = ?, description = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (next_title, next_description, branch_id),
            )
        return self.get_branch_row(branch_id)

    def delete_branch(self, branch_id: int) -> str:
        branch = self.get_branch_row(branch_id)
        if branch is None:
            return f"❌ 删除失败：分支 {branch_id} 不存在。"
        if branch["is_main"]:
            return "❌ 删除失败：主线不能删除。"

        main_branch = self.get_main_branch_row(
            int(branch["workspace_id"]) if branch["workspace_id"] is not None else None
        )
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

    def get_main_branch_row(self, workspace_id: int | None = None) -> sqlite3.Row | None:
        if workspace_id is None:
            active_branch = self.get_current_branch_row()
            if active_branch is not None and active_branch["workspace_id"] is not None:
                workspace_id = int(active_branch["workspace_id"])
        if workspace_id is None:
            workspace_id = self._get_default_workspace_id()

        return self.connection.execute(
            """
            SELECT * FROM branches
            WHERE is_main = 1 AND workspace_id = ?
            ORDER BY id
            LIMIT 1
            """,
            (workspace_id,),
        ).fetchone()

    def ensure_main_branch(self, workspace_id: int) -> sqlite3.Row:
        workspace = self._get_workspace_row(workspace_id)
        if workspace is None:
            raise ValueError(f"workspace {workspace_id} does not exist")

        main_branch = self.get_main_branch_row(workspace_id)
        if main_branch is not None:
            return main_branch

        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO branches (
                    workspace_id, title, description, status, is_main, is_active
                )
                VALUES (?, ?, ?, 'open', 1, 0)
                """,
                (workspace_id, "主线", "默认主线分支"),
            )
            branch_id = int(cursor.lastrowid)

        branch = self.get_branch_row(branch_id)
        if branch is None:
            raise RuntimeError("failed to create main branch")
        return branch

    def _get_default_workspace_id(self) -> int:
        row = self.connection.execute(
            """
            SELECT id FROM workspaces
            WHERE name = 'Default Workspace'
            ORDER BY id
            LIMIT 1
            """
        ).fetchone()
        if row is not None:
            return int(row["id"])

        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO workspaces (name, description)
                VALUES (?, ?)
                """,
                ("Default Workspace", "Default workspace for existing GitBranchMCP data."),
            )
        return int(cursor.lastrowid)

    def _get_workspace_row(self, workspace_id: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM workspaces WHERE id = ?",
            (workspace_id,),
        ).fetchone()

    @staticmethod
    def _branch_chat_instruction(branch_id: int, title: str) -> str:
        return (
            f"路由要求：当前已在普通分支 {branch_id}：{title}。如果用户原始请求在创建或切换分支后"
            "还包含普通问题、追问、代码讨论或“回答...”等要求，必须立刻继续调用 "
            "`answer_in_current_branch(message=切换后需要回答的用户问题)`"
            "（等价规则：`route_user_message(message=用户原话)`），由配置的 API 模型"
            "（例如 Qwen）回答。不要由宿主模型 Claude 自己回答普通分支问题。"
            "后续用户再发普通消息时，也应先调用 `answer_in_current_branch`。"
            "如果用户只是创建或切换分支，则只展示本结果。"
        )
