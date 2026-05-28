"""Demo data helpers for Free Mode showcase."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.export_manager import ExportManager
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager


class DemoManager:
    """Create, reset, and export the FastAPI login-system demo dataset."""

    def __init__(self, connection: sqlite3.Connection, export_dir: Path | None = None) -> None:
        self.connection = connection
        self.branch_manager = BranchManager(connection)
        self.note_manager = NoteManager(connection)
        self.summary_manager = SummaryManager(connection)
        self.export_manager = ExportManager(connection, export_dir)

    def reset_demo_data(self) -> str:
        """Reset the local database to a clean mainline for demo purposes."""
        main = self.branch_manager.get_main_branch_row()
        if main is None:
            return "❌ 重置演示数据失败：找不到主线分支。"

        try:
            with self.connection:
                self.connection.execute("DELETE FROM summaries")
                self.connection.execute("DELETE FROM notes")
                self.connection.execute("DELETE FROM branches WHERE is_main = 0")
                self.connection.execute(
                    """
                    UPDATE branches
                    SET
                        title = '主线',
                        description = '默认主线分支',
                        status = 'open',
                        is_active = 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE is_main = 1
                    """
                )
                self.connection.execute(
                    "DELETE FROM sqlite_sequence WHERE name IN ('branches', 'notes', 'summaries')"
                )
        except sqlite3.Error as exc:
            return f"❌ 重置演示数据失败：数据库错误：{exc}"

        return "✅ 已重置演示数据：仅保留主线分支。"

    def create_demo_data(self) -> str:
        """Create the FastAPI login-system demo dataset."""
        reset_result = self.reset_demo_data()
        if reset_result.startswith("❌"):
            return reset_result

        main = self.branch_manager.get_main_branch_row()
        if main is None:
            return "❌ 创建演示数据失败：找不到主线分支。"

        try:
            with self.connection:
                self.connection.execute(
                    """
                    UPDATE branches
                    SET title = ?, description = ?, is_active = 1, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        "开发 FastAPI 登录系统",
                        "演示主线：设计一个 FastAPI 登录与认证系统。",
                        int(main["id"]),
                    ),
                )
        except sqlite3.Error as exc:
            return f"❌ 创建演示数据失败：数据库错误：{exc}"

        jwt_id = self._create_branch(
            "JWT 算法选择",
            "比较 HS256 与 RS256，确定登录系统的 JWT 签名算法。",
        )
        refresh_id = self._create_branch(
            "Refresh Token 设计",
            "设计 refresh token 的存储、撤销和轮换策略。",
        )
        hash_id = self._create_branch(
            "密码哈希方案",
            "比较 bcrypt、argon2 等密码哈希方案并选择 V1 默认方案。",
        )

        self._add_notes(
            jwt_id,
            [
                "HS256 配置简单，但所有服务共享同一个密钥，泄漏后影响面较大。",
                "RS256 支持私钥签名、公钥验证，更适合多服务验证 token 的架构。",
                "V1 选择 RS256，后续通过环境变量或密钥文件配置私钥和公钥。",
            ],
        )
        self._add_notes(
            refresh_id,
            [
                "Refresh token 需要服务端可撤销，因此不应只做无状态 JWT。",
                "Refresh token 只在数据库保存哈希值，避免数据库泄漏后直接可用。",
                "登录刷新时采用 token rotation，并记录 revoked_at 支持主动登出。",
            ],
        )
        self._add_notes(
            hash_id,
            [
                "bcrypt 生态成熟，FastAPI / passlib 集成简单，适合作为 V1 默认方案。",
                "argon2 安全性优秀，但部署依赖和参数调优成本略高，可作为后续增强。",
                "V1 使用 bcrypt，并保留未来迁移 password_hash_version 的字段空间。",
            ],
        )

        self.summary_manager.merge_summary_to_main(
            jwt_id,
            "认证系统 JWT 签名算法采用 RS256：服务端使用私钥签名，各服务可用公钥验证。",
        )
        self.summary_manager.merge_summary_to_main(
            refresh_id,
            "Refresh token 采用数据库存储哈希值并支持 rotation、revoked_at 和主动登出。",
        )
        self.summary_manager.merge_summary_to_main(
            hash_id,
            "密码哈希方案采用 bcrypt 作为 V1 默认实现，并为后续算法迁移保留版本字段。",
        )

        self.branch_manager.switch_branch(int(main["id"]))
        return (
            "✅ 已创建 FastAPI 登录系统演示数据。\n"
            f"主线：开发 FastAPI 登录系统\n"
            f"分支：{jwt_id} JWT 算法选择，{refresh_id} Refresh Token 设计，{hash_id} 密码哈希方案\n"
            "主线结论：认证系统采用 RS256 + refresh token 数据库存储 + bcrypt。"
        )

    def export_demo_markdown(self, output_path: str | None = None) -> str:
        """Export mainline and demo branches as Markdown files."""
        base_dir = Path(output_path) if output_path else Path("exports") / "demo"
        base_dir.mkdir(parents=True, exist_ok=True)

        expected_titles = [
            "JWT 算法选择",
            "Refresh Token 设计",
            "密码哈希方案",
        ]
        branches = self.connection.execute(
            """
            SELECT id, title
            FROM branches
            WHERE title IN (?, ?, ?)
            ORDER BY id ASC
            """,
            expected_titles,
        ).fetchall()

        if len(branches) < 3:
            return "❌ 导出演示 Markdown 失败：请先调用 create_demo_data。"

        results = [self.export_manager.export_main_markdown(str(base_dir / "demo-main-decisions.md"))]
        for branch in branches:
            results.append(self.export_manager.export_branch_markdown(int(branch["id"]), str(base_dir)))

        lines = ["✅ 已导出演示 Markdown："]
        for result in results:
            lines.append(f"- {result.removeprefix('✅ 已导出 Markdown：')}")
        return "\n".join(lines)

    def _create_branch(self, title: str, description: str) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO branches (title, description, parent_id, status, is_main, is_active)
            VALUES (?, ?, 1, 'open', 0, 0)
            """,
            (title, description),
        )
        self.connection.commit()
        return int(cursor.lastrowid)

    def _add_notes(self, branch_id: int, notes: list[str]) -> None:
        for note in notes:
            self.note_manager.save_note(note, branch_id)

