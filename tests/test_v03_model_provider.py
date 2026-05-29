from __future__ import annotations

from pathlib import Path

from branch_context_manager.clients.factory import ModelClientFactory
from branch_context_manager.clients.openai_compatible_client import OpenAICompatibleClient
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.model_provider_service import ModelProviderService
from branch_context_manager.core.note_manager import NoteManager
from branch_context_manager.core.summary_manager import SummaryManager
from branch_context_manager.database import initialize_database


def test_lite_features_work_without_api_key(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    branch_manager = BranchManager(connection)
    note_manager = NoteManager(connection)
    summary_manager = SummaryManager(connection)
    model_service = ModelProviderService(connection)

    branch_manager.create_branch("Lite 分支")
    note_result = note_manager.save_note("没有 API Key 也能保存笔记。", 2)
    summary_result = summary_manager.merge_summary_to_main(2, "没有 API Key 也能合并摘要。")
    status = model_service.get_model_status()

    assert "✅ 已保存笔记" in note_result
    assert "没有 API Key 也能保存笔记。" in note_manager.get_branch_notes(2)
    assert summary_result == "✅ 已将分支 2：Lite 分支 的摘要合并到主线"
    assert "没有 API Key 也能合并摘要。" in summary_manager.list_main_summaries()
    assert "Lite Mode" in status
    assert "api_key: 未设置" in status


def test_model_settings_are_initialized(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")

    settings = {
        row["key"]: row["value"]
        for row in connection.execute(
            "SELECT key, value FROM settings WHERE key IN (?, ?, ?, ?)",
            ("schema_version", "model_provider", "model_name", "api_key"),
        ).fetchall()
    }

    assert settings == {
        "schema_version": "9",
        "model_provider": "",
        "model_name": "",
        "api_key": "",
    }


def test_model_status_masks_api_key(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)
    api_key = "sk-ant-test-secret-abcd"

    provider_result = model_service.set_model_provider("anthropic", "claude-test-model")
    key_result = model_service.set_model_api_key("anthropic", api_key)
    status = model_service.get_model_status()

    assert provider_result == "✅ 已设置模型 provider=anthropic, model=claude-test-model"
    assert "sk-ant-****abcd" in key_result
    assert "sk-ant-****abcd" in status
    assert api_key not in key_result
    assert api_key not in status


def test_model_config_can_be_loaded_from_dotenv(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "GITBRANCHMCP_MODEL_PROVIDER=anthropic",
                "GITBRANCHMCP_MODEL_NAME=claude-dotenv",
                "ANTHROPIC_API_KEY=sk-ant-dotenv-secret-abcd",
            ]
        ),
        encoding="utf-8",
    )
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)

    config = model_service.get_model_config()
    status = model_service.get_model_status()

    assert config == {
        "provider": "anthropic",
        "model": "claude-dotenv",
        "api_key": "sk-ant-dotenv-secret-abcd",
        "base_url": "",
    }
    assert "sk-ant-****abcd" in status
    assert "sk-ant-dotenv-secret-abcd" not in status


def test_environment_variables_override_dotenv_and_sqlite(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITBRANCHMCP_MODEL_PROVIDER", "openai-compatible")
    monkeypatch.setenv("GITBRANCHMCP_MODEL_NAME", "qwen-from-env")
    monkeypatch.setenv("GITBRANCHMCP_MODEL_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("GITBRANCHMCP_API_KEY", "env-key-1234")
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "GITBRANCHMCP_MODEL_PROVIDER=anthropic",
                "GITBRANCHMCP_MODEL_NAME=claude-dotenv",
                "ANTHROPIC_API_KEY=sk-ant-dotenv-secret-abcd",
            ]
        ),
        encoding="utf-8",
    )
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)
    model_service.set_model_provider("anthropic", "claude-sqlite")
    model_service.set_model_api_key("anthropic", "sk-ant-sqlite-secret-abcd")

    assert model_service.get_model_config() == {
        "provider": "openai-compatible",
        "model": "qwen-from-env",
        "api_key": "env-key-1234",
        "base_url": "https://example.test/v1",
    }


def test_openai_compatible_config_can_be_loaded_from_dotenv(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "GITBRANCHMCP_MODEL_PROVIDER=openai-compatible",
                "GITBRANCHMCP_MODEL_NAME=qwen-plus",
                "GITBRANCHMCP_MODEL_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1",
                "GITBRANCHMCP_API_KEY=compat-key-1234",
            ]
        ),
        encoding="utf-8",
    )
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)

    config = model_service.get_model_config()
    client = ModelClientFactory.create(
        config["provider"],
        config["api_key"],
        config["base_url"],
    )

    assert config == {
        "provider": "openai-compatible",
        "model": "qwen-plus",
        "api_key": "compat-key-1234",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    }
    assert isinstance(client, OpenAICompatibleClient)


def test_custom_provider_with_base_url_is_allowed_from_dotenv(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "GITBRANCHMCP_MODEL_PROVIDER=qwen",
                "GITBRANCHMCP_MODEL_NAME=qwen-plus",
                "GITBRANCHMCP_MODEL_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1",
                "DASHSCOPE_API_KEY=dashscope-key-1234",
            ]
        ),
        encoding="utf-8",
    )
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)

    result = model_service.set_model_provider("qwen", "qwen-plus")
    config = model_service.get_model_config()

    assert result == "✅ 已设置模型 provider=qwen, model=qwen-plus"
    assert config == {
        "provider": "qwen",
        "model": "qwen-plus",
        "api_key": "dashscope-key-1234",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    }


def test_qwen_provider_uses_dashscope_compatible_default() -> None:
    client = ModelClientFactory.create("qwen", "dashscope-key-1234")

    assert isinstance(client, OpenAICompatibleClient)
    assert client.provider == "qwen"
    assert client.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1"


def test_mock_provider_is_not_supported(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)

    result = model_service.set_model_provider("mock", "mock-v1")

    assert result.startswith("❌ 设置失败：不支持 provider 'mock'")
    assert "当前支持：anthropic, dashscope, openai-compatible, qwen" in result


def test_unsupported_provider_returns_friendly_error(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)

    result = model_service.set_model_provider("unknown", "some-model")

    assert result.startswith("❌ 设置失败：不支持 provider 'unknown'")
    assert "当前支持：anthropic, dashscope, openai-compatible, qwen" in result
    assert "预留：gemini" in result


def test_reserved_provider_returns_friendly_error(tmp_path: Path) -> None:
    connection = initialize_database(tmp_path / "test.db")
    model_service = ModelProviderService(connection)

    result = model_service.set_model_provider("gemini", "gemini-test")

    assert result == "❌ 设置失败：provider 'gemini' 已预留但尚未实现。"
