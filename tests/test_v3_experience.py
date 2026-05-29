from __future__ import annotations

from pathlib import Path

from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.experience_manager import ExperienceManager
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


def test_get_workflow_prompt(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    manager = ExperienceManager(connection)

    result = manager.get_workflow_prompt()

    assert "Branch Context Manager MCP 使用规则" in result
    assert "调用 `create_branch`" in result
    assert "主动调用 `save_note`" in result
    assert "调用 `merge_summary_to_main`" in result
    assert "调用 `route_user_message(message=用户原话)`" in result
    assert "主线交给宿主模型回答" in result
    assert "不要把普通聊天" in result


def test_get_context_overview(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    summary_manager = SummaryManager(connection)
    experience_manager = ExperienceManager(connection)

    branch_manager.create_branch("JWT 鉴权")
    branch_manager.switch_branch(2)
    note_manager.save_note("JWT 适合无状态 API 鉴权。")
    summary_manager.merge_summary_to_main(2, "主线采用 JWT 作为 API 鉴权方案。")

    result = experience_manager.get_context_overview()

    assert "项目上下文总览：" in result
    assert "当前活跃分支：[1] 主线" in result
    assert "Open 分支：1 个" in result
    assert "Merged 分支：1 个" in result
    assert "主线已合并摘要数量：1 条" in result
    assert "JWT 适合无状态 API 鉴权。" in result
    assert "主线采用 JWT 作为 API 鉴权方案。" in result


def test_suggest_branch_workflow_on_main(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    manager = ExperienceManager(connection)

    result = manager.suggest_branch_workflow()

    assert "当前在主线" in result
    assert "调用 `create_branch` 创建分支" in result
    assert "调用 `export_main_markdown`" in result


def test_suggest_branch_workflow_on_branch(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    manager = ExperienceManager(connection)
    branch_manager.create_branch("数据库设计")
    branch_manager.switch_branch(2)

    result = manager.suggest_branch_workflow()

    assert "当前在分支：[2] 数据库设计" in result
    assert "调用 `save_note` 保存" in result
    assert "调用 `merge_summary_to_main`" in result
    assert "调用 `switch_branch` 切回主线" in result
