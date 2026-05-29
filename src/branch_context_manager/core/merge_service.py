"""Summary merge workflow for GitBranchMCP."""

from __future__ import annotations

import json
import sqlite3

from branch_context_manager.clients.factory import ModelClientFactory
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.message_graph_service import MessageGraphService
from branch_context_manager.core.model_provider_service import ModelProviderService


class MergeService:
    """Summarize branch diffs and merge summaries into target branches."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.branch_manager = BranchManager(connection)
        self.graph = MessageGraphService(connection)
        self.model_provider_service = ModelProviderService(connection)

    def summarize_branch_diff(self, source_branch_id: int) -> str:
        try:
            return self.generate_summary_draft(source_branch_id)
        except ValueError as exc:
            return f"❌ 摘要失败：{exc}"
        except RuntimeError as exc:
            return f"❌ 摘要失败：{exc}"

    def generate_summary_draft(self, source_branch_id: int) -> str:
        source_branch = self.branch_manager.get_branch_row(source_branch_id)
        if source_branch is None:
            raise ValueError(f"来源分支 {source_branch_id} 不存在。")
        if source_branch["fork_node_id"] is None:
            raise ValueError(f"分支 {source_branch_id} 没有 fork_node_id，无法计算 diff。")

        diff_nodes = self.graph.get_branch_diff(source_branch_id)
        if not diff_nodes:
            return f"分支 {source_branch_id} 自 fork 后没有新增消息，无需生成摘要。"

        config = self.model_provider_service.get_model_config(
            workspace_id=(
                int(source_branch["workspace_id"])
                if source_branch["workspace_id"] is not None
                else None
            )
        )
        provider = config["provider"]
        model = config["model"]
        api_key = config["api_key"]
        base_url = config["base_url"]
        error = self._validate_model_config(provider, model, api_key, base_url, "摘要失败")
        if error is not None:
            raise ValueError(error.removeprefix("❌ 摘要失败："))

        messages = [
            {
                "role": "system",
                "content": (
                    "You summarize Git-like branch diffs for a software project. "
                    "Return a concise structured merge summary with decisions, "
                    "rationale, risks, and follow-up items when present. "
                    "Use Chinese when the source content is Chinese."
                ),
            },
            {
                "role": "user",
                "content": self._format_summary_prompt(source_branch, diff_nodes),
            },
        ]

        try:
            client = (
                ModelClientFactory.create(provider, api_key, base_url)
                if base_url
                else ModelClientFactory.create(provider, api_key)
            )
            return client.chat(messages=messages, model=model).strip()
        except Exception as exc:
            raise RuntimeError(self._redact_secret(str(exc), api_key)) from exc

    def merge_summary(
        self,
        source_branch_id: int,
        summary_content: str,
        target_branch_id: int | None = None,
    ) -> sqlite3.Row:
        source_branch = self.branch_manager.get_branch_row(source_branch_id)
        if source_branch is None:
            raise ValueError(f"来源分支 {source_branch_id} 不存在。")

        summary_content = summary_content.strip()
        if not summary_content:
            raise ValueError("summary_content 不能为空。")

        if target_branch_id is None:
            target_branch = self.branch_manager.get_main_branch_row(
                int(source_branch["workspace_id"])
                if source_branch["workspace_id"] is not None
                else None
            )
            if target_branch is None:
                raise ValueError("找不到主线分支。")
            target_branch_id = int(target_branch["id"])
        else:
            target_branch = self.branch_manager.get_branch_row(target_branch_id)
            if target_branch is None:
                raise ValueError(f"目标分支 {target_branch_id} 不存在。")

        metadata = {
            "source_branch_id": source_branch_id,
            "source_branch_title": source_branch["title"],
            "summary_content": summary_content,
        }
        content = summary_content
        source_head_node_id = source_branch["head_node_id"]
        target_base_node_id = target_branch["head_node_id"]

        with self.connection:
            summary_message_id = self.graph.append_message(
                int(target_branch_id),
                "summary",
                content,
                node_type="merge_summary",
                message_type="merge_summary",
                metadata=json.dumps(metadata, ensure_ascii=False),
            )
            cursor = self.connection.execute(
                """
                INSERT INTO merges (
                    workspace_id,
                    source_branch_id,
                    target_branch_id,
                    source_head_node_id,
                    target_base_node_id,
                    merge_node_id,
                    summary_message_id,
                    merge_type,
                    summary,
                    summary_content,
                    status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'summary', ?, ?, 'merged')
                """,
                (
                    target_branch["workspace_id"],
                    source_branch_id,
                    target_branch_id,
                    source_head_node_id,
                    target_base_node_id,
                    summary_message_id,
                    summary_message_id,
                    summary_content,
                    summary_content,
                ),
            )
            merge_id = int(cursor.lastrowid)
            self.connection.execute(
                """
                INSERT INTO summaries (
                    workspace_id, source_branch_id, target_branch_id, content
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    target_branch["workspace_id"],
                    source_branch_id,
                    target_branch_id,
                    summary_content,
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

        row = self.connection.execute("SELECT * FROM merges WHERE id = ?", (merge_id,)).fetchone()
        if row is None:
            raise RuntimeError("merge 记录写入失败。")
        return row

    def merge_branch_summary(
        self,
        source_branch_id: int,
        target_branch_id: int | None = None,
        summary: str | None = None,
    ) -> str:
        source_branch = self.branch_manager.get_branch_row(source_branch_id)
        if source_branch is None:
            return f"❌ 合并失败：来源分支 {source_branch_id} 不存在。"

        if target_branch_id is None:
            target_branch = self.branch_manager.get_main_branch_row(
                int(source_branch["workspace_id"])
                if source_branch["workspace_id"] is not None
                else None
            )
            if target_branch is None:
                return "❌ 合并失败：找不到主线分支。"
            target_branch_id = int(target_branch["id"])
        else:
            target_branch = self.branch_manager.get_branch_row(target_branch_id)
            if target_branch is None:
                return f"❌ 合并失败：目标分支 {target_branch_id} 不存在。"

        merge_summary = summary.strip() if summary is not None else ""
        if not merge_summary:
            generated = self.summarize_branch_diff(source_branch_id)
            if generated.startswith("❌"):
                return generated.replace("摘要失败", "合并失败", 1)
            merge_summary = generated.strip()
        if not merge_summary:
            return "❌ 合并失败：摘要内容不能为空。"

        source_head_node_id = source_branch["head_node_id"]
        target_base_node_id = target_branch["head_node_id"]

        try:
            row = self.merge_summary(source_branch_id, merge_summary, target_branch_id)
            merge_node_id = int(row["summary_message_id"])
        except sqlite3.Error as exc:
            return f"❌ 合并失败：数据库错误：{exc}"
        except ValueError as exc:
            return f"❌ 合并失败：{exc}"

        return (
            f"✅ 已将分支 {source_branch_id}：{source_branch['title']} 的 summary "
            f"merge 到分支 {target_branch_id}：{target_branch['title']}，"
            f"merge_node_id={merge_node_id}"
        )

    def _append_merge_summary_node(self, target_branch_id: int, summary: str) -> int:
        target_branch = self.branch_manager.get_branch_row(target_branch_id)
        if target_branch is None:
            raise ValueError(f"target branch {target_branch_id} does not exist")

        cursor = self.connection.execute(
            """
            INSERT INTO message_nodes (
                workspace_id, parent_id, branch_id, role, content, node_type, message_type
            )
            VALUES (?, ?, ?, 'summary', ?, 'merge_summary', 'merge_summary')
            """,
            (
                target_branch["workspace_id"],
                target_branch["head_node_id"],
                target_branch_id,
                summary,
            ),
        )
        merge_node_id = int(cursor.lastrowid)
        self.connection.execute(
            """
            UPDATE branches
            SET head_node_id = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (merge_node_id, target_branch_id),
        )
        return merge_node_id

    def get_merge_history(self) -> str:
        rows = self.connection.execute(
            """
            SELECT
                m.id,
                m.source_branch_id,
                m.target_branch_id,
                m.merge_type,
                COALESCE(m.summary_content, m.summary) AS summary,
                m.created_at,
                source.title AS source_title,
                target.title AS target_title
            FROM merges m
            LEFT JOIN branches source ON source.id = m.source_branch_id
            LEFT JOIN branches target ON target.id = m.target_branch_id
            ORDER BY m.created_at ASC, m.id ASC
            """
        ).fetchall()
        if not rows:
            return "暂无 merge history。"

        lines = [f"Merge history：共 {len(rows)} 条"]
        for row in rows:
            source = self._branch_label(row["source_branch_id"], row["source_title"])
            target = self._branch_label(row["target_branch_id"], row["target_title"])
            lines.append(
                f"- [{row['id']}] {source} -> {target} | "
                f"type={row['merge_type']} | {row['created_at']}\n  {row['summary']}"
            )
        return "\n".join(lines)

    def _validate_model_config(
        self,
        provider: str,
        model: str,
        api_key: str,
        base_url: str,
        prefix: str,
    ) -> str | None:
        if not provider:
            return f"❌ {prefix}：尚未设置 model_provider。请先调用 set_model_provider。"
        if not model:
            return f"❌ {prefix}：尚未设置 model_name。请先调用 set_model_provider。"
        if provider == "openai-compatible" and not base_url:
            return f"❌ {prefix}：尚未设置 OpenAI-compatible base_url。请在 .env 设置 GITBRANCHMCP_MODEL_BASE_URL。"
        if provider not in ModelClientFactory.SUPPORTED_PROVIDERS and not base_url:
            return f"❌ {prefix}：不支持 model_provider '{provider}'。"
        if not api_key:
            return f"❌ {prefix}：尚未设置 API Key。Lite 功能仍可继续使用。"
        return None

    @staticmethod
    def _format_diff_for_summary(
        source_branch: sqlite3.Row,
        diff_nodes: list,
    ) -> str:
        lines = [
            f"Source branch: [{source_branch['id']}] {source_branch['title']}",
            f"Fork node: {source_branch['fork_node_id']}",
            "Diff messages:",
        ]
        for node in diff_nodes:
            lines.append(
                f"- node={node.id}, parent={node.parent_id}, "
                f"role={node.role}, type={node.node_type}\n  {node.content}"
            )
        return "\n".join(lines)

    def _format_summary_prompt(
        self,
        source_branch: sqlite3.Row,
        diff_nodes: list,
    ) -> str:
        starred = self.connection.execute(
            """
            SELECT id, role, content
            FROM message_nodes
            WHERE branch_id = ? AND is_starred = 1
            ORDER BY id ASC
            """,
            (int(source_branch["id"]),),
        ).fetchall()
        notes = self.connection.execute(
            """
            SELECT id, content
            FROM notes
            WHERE branch_id = ?
            ORDER BY id ASC
            """,
            (int(source_branch["id"]),),
        ).fetchall()

        lines = [
            self._format_diff_for_summary(source_branch, diff_nodes),
            "",
            "Starred messages:",
        ]
        if starred:
            for row in starred:
                lines.append(f"- message={row['id']}, role={row['role']}\n  {row['content']}")
        else:
            lines.append("- none")

        lines.append("")
        lines.append("Branch notes:")
        if notes:
            for row in notes:
                lines.append(f"- note={row['id']}\n  {row['content']}")
        else:
            lines.append("- none")

        return "\n".join(lines)

    @staticmethod
    def _branch_label(branch_id: int | None, title: str | None) -> str:
        if branch_id is None:
            return "已删除分支"
        if title is None:
            return f"分支 {branch_id}（已删除）"
        return f"分支 {branch_id}：{title}"

    @staticmethod
    def _redact_secret(message: str, secret: str) -> str:
        if not secret:
            return message
        return message.replace(secret, ModelProviderService.mask_api_key(secret))
