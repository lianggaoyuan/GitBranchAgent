"""Git-like conversation message graph service."""

from __future__ import annotations

import sqlite3

from branch_context_manager.models import MessageNode


class MessageGraphService:
    """Manage branch-local message DAG nodes and context reconstruction."""

    ALLOWED_ROLES = {"user", "assistant", "system", "summary"}

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create_branch_from_head(
        self,
        name: str,
        title: str | None = None,
        description: str | None = None,
    ) -> int:
        branch_title = (title or name).strip()
        if not branch_title:
            raise ValueError("branch title must not be empty")

        active_branch = self._get_active_branch()
        if active_branch is None:
            raise ValueError("no active branch")

        parent_branch_id = int(active_branch["id"])
        workspace_id = int(active_branch["workspace_id"])
        fork_node_id = active_branch["head_node_id"]

        with self.connection:
            self.connection.execute("UPDATE branches SET is_active = 0")
            cursor = self.connection.execute(
                """
                INSERT INTO branches (
                    title,
                    workspace_id,
                    description,
                    parent_id,
                    status,
                    is_main,
                    is_active,
                    fork_node_id,
                    head_node_id
                )
                VALUES (?, ?, ?, ?, 'open', 0, 1, ?, ?)
                """,
                (
                    branch_title,
                    workspace_id,
                    description,
                    parent_branch_id,
                    fork_node_id,
                    fork_node_id,
                ),
            )
            branch_id = int(cursor.lastrowid)

        return branch_id

    def create_branch_from_message(
        self,
        message_id: int,
        title: str,
        description: str | None = None,
    ) -> int:
        branch_title = title.strip()
        if not branch_title:
            raise ValueError("branch title must not be empty")

        row = self.connection.execute(
            """
            SELECT
                m.id,
                m.branch_id,
                b.workspace_id
            FROM message_nodes m
            JOIN branches b ON b.id = m.branch_id
            WHERE m.id = ?
            """,
            (message_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"message node {message_id} does not exist")

        with self.connection:
            self.connection.execute("UPDATE branches SET is_active = 0")
            cursor = self.connection.execute(
                """
                INSERT INTO branches (
                    workspace_id,
                    title,
                    description,
                    parent_id,
                    status,
                    is_main,
                    is_active,
                    fork_node_id,
                    head_node_id
                )
                VALUES (?, ?, ?, ?, 'open', 0, 1, ?, ?)
                """,
                (
                    row["workspace_id"],
                    branch_title,
                    description,
                    row["branch_id"],
                    message_id,
                    message_id,
                ),
            )
            branch_id = int(cursor.lastrowid)

        return branch_id

    def append_message_node(
        self,
        branch_id: int | None,
        role: str,
        content: str,
    ) -> int:
        role = role.strip()
        if role not in self.ALLOWED_ROLES:
            allowed = ", ".join(sorted(self.ALLOWED_ROLES))
            raise ValueError(f"role must be one of: {allowed}")

        branch = self._resolve_branch(branch_id)
        if branch is None:
            if branch_id is None:
                raise ValueError("no active branch")
            raise ValueError(f"branch {branch_id} does not exist")

        return self.append_message(int(branch["id"]), role, content)

    def append_message(
        self,
        branch_id: int,
        role: str,
        content: str,
        node_type: str = "message",
        message_type: str = "normal",
        metadata: str | None = None,
    ) -> int:
        role = role.strip()
        content = content.strip()
        node_type = node_type.strip() or "message"

        if not role:
            raise ValueError("role must not be empty")
        if not content:
            raise ValueError("content must not be empty")

        branch = self._get_branch(branch_id)
        if branch is None:
            raise ValueError(f"branch {branch_id} does not exist")

        parent_id = branch["head_node_id"]

        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO message_nodes (
                    workspace_id,
                    parent_id,
                    branch_id,
                    role,
                    content,
                    node_type,
                    message_type,
                    metadata
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    branch["workspace_id"],
                    parent_id,
                    branch_id,
                    role,
                    content,
                    node_type,
                    message_type,
                    metadata,
                ),
            )
            node_id = int(cursor.lastrowid)
            self.update_branch_head(branch_id, node_id)

        return node_id

    def get_node(self, node_id: int) -> MessageNode | None:
        row = self.connection.execute(
            """
            SELECT id, parent_id, branch_id, role, content, node_type, metadata, created_at
            , message_type, is_starred
            FROM message_nodes
            WHERE id = ?
            """,
            (node_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_node(row)

    def get_branch_head(self, branch_id: int) -> MessageNode | None:
        branch = self._get_branch(branch_id)
        if branch is None or branch["head_node_id"] is None:
            return None
        return self.get_node(int(branch["head_node_id"]))

    def get_branch_log(self, branch_id: int | None = None) -> list[MessageNode]:
        branch = self._resolve_branch(branch_id)
        if branch is None:
            if branch_id is None:
                raise ValueError("no active branch")
            raise ValueError(f"branch {branch_id} does not exist")
        if branch["head_node_id"] is None:
            return []

        return self.get_ancestor_chain(int(branch["head_node_id"]))

    def get_branch_diff(self, branch_id: int) -> list[MessageNode]:
        branch = self._get_branch(branch_id)
        if branch is None:
            raise ValueError(f"branch {branch_id} does not exist")
        if branch["fork_node_id"] is None or branch["head_node_id"] is None:
            return []

        chain = self.get_ancestor_chain(int(branch["head_node_id"]))
        fork_node_id = int(branch["fork_node_id"])
        for index, node in enumerate(chain):
            if node.id == fork_node_id:
                return chain[index + 1 :]
        return []

    def get_branch_context_preview(self, branch_id: int | None = None) -> str:
        branch = self._resolve_branch(branch_id)
        if branch is None:
            if branch_id is None:
                return "❌ 预览失败：当前没有活跃分支。"
            return f"❌ 预览失败：分支 {branch_id} 不存在。"

        log = self.get_branch_log(int(branch["id"]))
        if not log:
            return f"分支 {branch['id']}：{branch['title']} 当前没有 message_nodes。"

        recent = log[-5:]
        lines = [
            f"分支 {branch['id']}：{branch['title']} 上下文预览",
            f"消息数量：{len(log)}",
            f"起点：节点 {log[0].id} | {log[0].role} | {self._shorten(log[0].content)}",
            f"终点：节点 {log[-1].id} | {log[-1].role} | {self._shorten(log[-1].content)}",
            "最近消息：",
        ]
        for node in recent:
            lines.append(
                f"- [{node.id}] {node.role} | {node.node_type} | "
                f"{self._shorten(node.content)}"
            )

        return "\n".join(lines)

    def update_branch_head(self, branch_id: int, node_id: int) -> None:
        branch = self._get_branch(branch_id)
        if branch is None:
            raise ValueError(f"branch {branch_id} does not exist")

        node = self.get_node(node_id)
        if node is None:
            raise ValueError(f"message node {node_id} does not exist")

        self.connection.execute(
            """
            UPDATE branches
            SET head_node_id = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (node_id, branch_id),
        )

    def get_ancestor_chain(self, node_id: int) -> list[MessageNode]:
        chain: list[MessageNode] = []
        seen: set[int] = set()
        current_id: int | None = node_id

        while current_id is not None:
            if current_id in seen:
                raise ValueError(f"cycle detected at message node {current_id}")
            seen.add(current_id)

            node = self.get_node(current_id)
            if node is None:
                break

            chain.append(node)
            current_id = node.parent_id

        chain.reverse()
        return chain

    def build_context(self, branch_id: int) -> list[dict[str, str]]:
        branch = self._get_branch(branch_id)
        if branch is None:
            raise ValueError(f"branch {branch_id} does not exist")
        if branch["head_node_id"] is None:
            return []

        chain = self.get_ancestor_chain(int(branch["head_node_id"]))
        return [
            {"role": node.role, "content": node.content}
            for node in chain
            if node.node_type in {"message", "merge_summary"}
        ]

    def format_branch_log(self, branch_id: int | None = None) -> str:
        try:
            branch = self._resolve_branch(branch_id)
            if branch is None:
                if branch_id is None:
                    return "❌ 读取失败：当前没有活跃分支。"
                return f"❌ 读取失败：分支 {branch_id} 不存在。"

            log = self.get_branch_log(int(branch["id"]))
        except ValueError as exc:
            return f"❌ 读取失败：{exc}"

        if not log:
            return f"分支 {branch['id']}：{branch['title']} 当前没有 message_nodes。"

        lines = [f"分支 {branch['id']}：{branch['title']} log：共 {len(log)} 个节点"]
        for node in log:
            lines.append(
                f"- [{node.id}] parent={node.parent_id} role={node.role} "
                f"type={node.node_type}\n  {node.content}"
            )
        return "\n".join(lines)

    def format_branch_diff(self, branch_id: int) -> str:
        branch = self._get_branch(branch_id)
        if branch is None:
            return f"❌ Diff 失败：分支 {branch_id} 不存在。"
        if branch["fork_node_id"] is None:
            return f"分支 {branch['id']}：{branch['title']} 没有 fork_node_id，diff 为空。"

        diff = self.get_branch_diff(branch_id)
        if not diff:
            return (
                f"分支 {branch['id']}：{branch['title']} 自 fork 节点 "
                f"{branch['fork_node_id']} 之后没有新增消息。"
            )

        lines = [
            f"分支 {branch['id']}：{branch['title']} diff："
            f"fork_node_id={branch['fork_node_id']}，新增 {len(diff)} 个节点"
        ]
        for node in diff:
            lines.append(
                f"- [{node.id}] parent={node.parent_id} role={node.role} "
                f"type={node.node_type}\n  {node.content}"
            )
        return "\n".join(lines)

    def _resolve_branch(self, branch_id: int | None) -> sqlite3.Row | None:
        if branch_id is None:
            return self._get_active_branch()
        return self._get_branch(branch_id)

    def _get_branch(self, branch_id: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM branches WHERE id = ?",
            (branch_id,),
        ).fetchone()

    def _get_active_branch(self) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM branches WHERE is_active = 1 ORDER BY id LIMIT 1"
        ).fetchone()

    @staticmethod
    def _shorten(content: str, limit: int = 80) -> str:
        normalized = " ".join(content.split())
        if len(normalized) <= limit:
            return normalized
        return normalized[: limit - 3] + "..."

    @staticmethod
    def _row_to_node(row: sqlite3.Row) -> MessageNode:
        return MessageNode(
            id=int(row["id"]),
            parent_id=int(row["parent_id"]) if row["parent_id"] is not None else None,
            branch_id=int(row["branch_id"]),
            role=row["role"],
            content=row["content"],
            node_type=row["node_type"],
            metadata=row["metadata"],
            created_at=row["created_at"],
            message_type=row["message_type"],
            is_starred=bool(row["is_starred"]),
        )
