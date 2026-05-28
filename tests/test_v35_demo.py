from __future__ import annotations

from pathlib import Path

from branch_context_manager.core.demo_manager import DemoManager
from branch_context_manager.core.experience_manager import ExperienceManager
from branch_context_manager.database import initialize_database


def test_create_demo_data(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    manager = DemoManager(connection, tmp_path / "exports")

    result = manager.create_demo_data()

    assert "✅ 已创建 FastAPI 登录系统演示数据。" in result
    assert "开发 FastAPI 登录系统" in result
    assert "JWT 算法选择" in result
    assert "Refresh Token 设计" in result
    assert "密码哈希方案" in result

    branch_count = connection.execute("SELECT COUNT(*) AS count FROM branches").fetchone()["count"]
    note_count = connection.execute("SELECT COUNT(*) AS count FROM notes").fetchone()["count"]
    summary_count = connection.execute("SELECT COUNT(*) AS count FROM summaries").fetchone()["count"]

    assert branch_count == 4
    assert note_count == 9
    assert summary_count == 3


def test_reset_demo_data(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    manager = DemoManager(connection, tmp_path / "exports")
    manager.create_demo_data()

    result = manager.reset_demo_data()

    assert result == "✅ 已重置演示数据：仅保留主线分支。"
    branch_count = connection.execute("SELECT COUNT(*) AS count FROM branches").fetchone()["count"]
    note_count = connection.execute("SELECT COUNT(*) AS count FROM notes").fetchone()["count"]
    summary_count = connection.execute("SELECT COUNT(*) AS count FROM summaries").fetchone()["count"]
    current = connection.execute("SELECT title, is_active FROM branches WHERE is_main = 1").fetchone()

    assert branch_count == 1
    assert note_count == 0
    assert summary_count == 0
    assert current["title"] == "主线"
    assert current["is_active"] == 1


def test_demo_context_overview(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    demo_manager = DemoManager(connection, tmp_path / "exports")
    experience_manager = ExperienceManager(connection)
    demo_manager.create_demo_data()

    result = experience_manager.get_context_overview()

    assert "当前活跃分支：[1] 开发 FastAPI 登录系统（主线）" in result
    assert "Open 分支：1 个" in result
    assert "Merged 分支：3 个" in result
    assert "主线已合并摘要数量：3 条" in result
    assert "RS256" in result
    assert "bcrypt" in result


def test_export_demo_markdown(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    manager = DemoManager(connection, tmp_path / "exports")
    manager.create_demo_data()

    result = manager.export_demo_markdown(str(tmp_path / "demo-export"))

    assert "✅ 已导出演示 Markdown：" in result

    main_file = tmp_path / "demo-export" / "demo-main-decisions.md"
    jwt_file = tmp_path / "demo-export" / "branch-2-JWT-算法选择.md"
    refresh_file = tmp_path / "demo-export" / "branch-3-Refresh-Token-设计.md"
    hash_file = tmp_path / "demo-export" / "branch-4-密码哈希方案.md"

    assert main_file.exists()
    assert jwt_file.exists()
    assert refresh_file.exists()
    assert hash_file.exists()
    assert "RS256" in main_file.read_text(encoding="utf-8")
    assert "Refresh token" in refresh_file.read_text(encoding="utf-8")
    assert "bcrypt" in hash_file.read_text(encoding="utf-8")

