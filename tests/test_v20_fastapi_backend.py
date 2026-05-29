from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import create_app
from branch_context_manager.clients.base import BaseModelClient
from branch_context_manager.clients.factory import ModelClientFactory


class ApiTestClient(BaseModelClient):
    last_messages: list[dict] = []

    def chat(self, messages: list[dict], model: str) -> str:
        self.__class__.last_messages = [dict(message) for message in messages]
        return f"api reply from {model}: {len(messages)} message(s)"


def make_client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(tmp_path / "branchflow-api.db"))


def test_api_creates_workspace(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    response = client.post(
        "/api/workspaces",
        json={"name": "API Workspace", "description": "Created through HTTP"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "API Workspace"
    assert body["description"] == "Created through HTTP"
    assert body["id"] > 0


def test_api_creates_branch(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    workspace_id = client.post("/api/workspaces", json={"name": "Branches"}).json()["id"]

    response = client.post(
        f"/api/workspaces/{workspace_id}/branches",
        json={"title": "HTTP Branch", "description": "Branch from API"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["workspace_id"] == workspace_id
    assert body["title"] == "HTTP Branch"
    assert body["is_main"] is False


def test_api_renames_and_deletes_branch(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    workspace_id = client.post("/api/workspaces", json={"name": "Branch Edits"}).json()["id"]
    branch_id = client.post(
        f"/api/workspaces/{workspace_id}/branches",
        json={"title": "Draft Branch", "description": "before"},
    ).json()["id"]

    renamed = client.patch(
        f"/api/branches/{branch_id}",
        json={"title": "Renamed Branch", "description": "after"},
    )
    deleted = client.delete(f"/api/branches/{branch_id}")
    branches_after_delete = client.get(f"/api/workspaces/{workspace_id}/branches").json()

    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Renamed Branch"
    assert renamed.json()["description"] == "after"
    assert deleted.status_code == 204
    assert branch_id not in [branch["id"] for branch in branches_after_delete]


def test_api_branch_chat_uses_mock_model_client(tmp_path: Path, monkeypatch) -> None:
    client = make_client(tmp_path)
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": ApiTestClient(),
    )
    client.post(
        "/api/settings/model",
        json={
            "provider": "anthropic",
            "model": "claude-api-test",
            "api_key": "sk-ant-test-secret-abcd",
        },
    )
    workspace_id = client.post("/api/workspaces", json={"name": "Chat"}).json()["id"]
    branch_id = client.post(
        f"/api/workspaces/{workspace_id}/branches",
        json={"title": "Chat Branch"},
    ).json()["id"]

    response = client.post(
        f"/api/branches/{branch_id}/chat",
        json={"message": "hello branch"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["branch_id"] == branch_id
    assert body["user_message"]["content"] == "hello branch"
    assert body["assistant_message"]["content"] == "api reply from claude-api-test: 1 message(s)"
    assert [message["content"] for message in ApiTestClient.last_messages] == ["hello branch"]


def test_api_forks_branch_from_message(tmp_path: Path, monkeypatch) -> None:
    client = make_client(tmp_path)
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": ApiTestClient(),
    )
    client.post(
        "/api/settings/model",
        json={
            "provider": "anthropic",
            "model": "claude-api-test",
            "api_key": "sk-ant-test-secret-abcd",
        },
    )
    workspace_id = client.post("/api/workspaces", json={"name": "Fork"}).json()["id"]
    branch_id = client.post(
        f"/api/workspaces/{workspace_id}/branches",
        json={"title": "Source Branch"},
    ).json()["id"]
    chat_body = client.post(
        f"/api/branches/{branch_id}/chat",
        json={"message": "fork from here"},
    ).json()
    message_id = chat_body["user_message"]["id"]

    response = client.post(
        f"/api/messages/{message_id}/fork",
        json={
            "name": "forked-branch",
            "title": "Forked Branch",
            "description": "From selected message",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Forked Branch"
    assert body["parent_id"] == branch_id
    assert body["fork_node_id"] == message_id
    assert body["head_node_id"] == message_id
    assert body["is_active"] is True


def test_api_main_and_fork_branch_chat_are_isolated(tmp_path: Path, monkeypatch) -> None:
    client = make_client(tmp_path)
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": ApiTestClient(),
    )
    client.post(
        "/api/settings/model",
        json={
            "provider": "anthropic",
            "model": "claude-api-test",
            "api_key": "sk-ant-test-secret-abcd",
        },
    )

    workspaces = client.get("/api/workspaces").json()
    default_workspace_id = workspaces[0]["id"]
    branches = client.get(f"/api/workspaces/{default_workspace_id}/branches").json()
    main_id = next(branch["id"] for branch in branches if branch["is_main"])

    client.post(f"/api/branches/{main_id}/chat", json={"message": "A"})
    b_response = client.post(f"/api/branches/{main_id}/chat", json={"message": "B"}).json()
    b_message_id = b_response["user_message"]["id"]

    fork_response = client.post(
        f"/api/messages/{b_message_id}/fork",
        json={"name": "jwt", "title": "JWT 分支", "description": "验证分支隔离"},
    )
    assert fork_response.status_code == 201
    jwt_id = fork_response.json()["id"]

    client.post(f"/api/branches/{jwt_id}/chat", json={"message": "D"})
    main_messages_before_c = client.get(f"/api/branches/{main_id}/messages").json()
    client.post(f"/api/branches/{main_id}/chat", json={"message": "C"})
    main_messages_after_c = client.get(f"/api/branches/{main_id}/messages").json()
    jwt_messages_after_c = client.get(f"/api/branches/{jwt_id}/messages").json()

    assert [message["content"] for message in main_messages_before_c if message["role"] == "user"] == [
        "A",
        "B",
    ]
    assert [message["content"] for message in main_messages_after_c if message["role"] == "user"] == [
        "A",
        "B",
        "C",
    ]
    assert [message["content"] for message in jwt_messages_after_c if message["role"] == "user"] == [
        "A",
        "B",
        "D",
    ]
    assert "C" not in [message["content"] for message in jwt_messages_after_c]


def test_model_settings_masks_api_key(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    response = client.post(
        "/api/settings/model",
        json={
            "provider": "anthropic",
            "model": "claude-api-test",
            "api_key": "sk-ant-test-secret-abcd",
            "temperature": 0.2,
            "max_tokens": 512,
        },
    )
    get_response = client.get("/api/settings/model")

    assert response.status_code == 200
    assert response.json()["api_key"] == "sk-ant-****abcd"
    assert get_response.json()["api_key"] == "sk-ant-****abcd"
    assert get_response.json()["temperature"] == 0.2
    assert get_response.json()["max_tokens"] == 512


def test_workspace_model_settings_override_global_config(tmp_path: Path, monkeypatch) -> None:
    captured: dict[str, str] = {}

    class CapturingClient(BaseModelClient):
        def chat(self, messages: list[dict], model: str) -> str:
            captured["model"] = model
            return f"workspace model reply from {model}"

    def create_client(provider: str, api_key: str = "", base_url: str = "") -> BaseModelClient:
        captured["provider"] = provider
        captured["api_key"] = api_key
        captured["base_url"] = base_url
        return CapturingClient()

    client = make_client(tmp_path)
    monkeypatch.setattr(ModelClientFactory, "create", create_client)
    client.post(
        "/api/settings/model",
        json={
            "provider": "anthropic",
            "model": "global-model",
            "api_key": "global-key-1234",
        },
    )
    workspace_id = client.post("/api/workspaces", json={"name": "Workspace Model"}).json()["id"]

    workspace_config = client.post(
        f"/api/settings/workspaces/{workspace_id}/model",
        json={
            "provider": "anthropic",
            "model": "workspace-model",
            "api_key": "workspace-key-1234",
            "temperature": 0.1,
            "max_tokens": 256,
        },
    )
    fetched_config = client.get(f"/api/settings/workspaces/{workspace_id}/model")
    branch_id = client.post(
        f"/api/workspaces/{workspace_id}/branches",
        json={"title": "Workspace Config Branch"},
    ).json()["id"]
    chat = client.post(f"/api/branches/{branch_id}/chat", json={"message": "use workspace"})

    assert workspace_config.status_code == 200
    assert workspace_config.json()["scope"] == "workspace"
    assert workspace_config.json()["api_key"] == "work****1234"
    assert fetched_config.json()["model"] == "workspace-model"
    assert fetched_config.json()["scope"] == "workspace"
    assert fetched_config.json()["temperature"] == 0.1
    assert fetched_config.json()["max_tokens"] == 256
    assert chat.status_code == 200
    assert chat.json()["assistant_message"]["content"] == "workspace model reply from workspace-model"
    assert captured == {
        "provider": "anthropic",
        "api_key": "workspace-key-1234",
        "base_url": "",
        "model": "workspace-model",
    }


def test_star_unstar_and_reference_branch_message_to_main(
    tmp_path: Path,
    monkeypatch,
) -> None:
    client = make_client(tmp_path)
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": ApiTestClient(),
    )
    client.post(
        "/api/settings/model",
        json={
            "provider": "anthropic",
            "model": "claude-api-test",
            "api_key": "sk-ant-test-secret-abcd",
        },
    )

    workspace_id = client.get("/api/workspaces").json()[0]["id"]
    branches = client.get(f"/api/workspaces/{workspace_id}/branches").json()
    main_id = next(branch["id"] for branch in branches if branch["is_main"])

    client.post(f"/api/branches/{main_id}/chat", json={"message": "A"})
    b_message = client.post(f"/api/branches/{main_id}/chat", json={"message": "B"}).json()[
        "user_message"
    ]
    jwt = client.post(
        f"/api/messages/{b_message['id']}/fork",
        json={"name": "jwt", "title": "JWT 分支"},
    ).json()
    jwt_id = jwt["id"]
    d_message = client.post(f"/api/branches/{jwt_id}/chat", json={"message": "D"}).json()[
        "user_message"
    ]
    source_before_reference = client.get(f"/api/workspaces/{workspace_id}/branches").json()
    jwt_head_before_reference = next(
        branch["head_node_id"] for branch in source_before_reference if branch["id"] == jwt_id
    )

    starred = client.post(f"/api/messages/{d_message['id']}/star")
    workspace_starred = client.get(f"/api/workspaces/{workspace_id}/starred")
    unstarred = client.delete(f"/api/messages/{d_message['id']}/star")

    assert starred.status_code == 200
    assert starred.json()["is_starred"] is True
    assert d_message["id"] in [message["id"] for message in workspace_starred.json()]
    assert unstarred.status_code == 200
    assert unstarred.json()["is_starred"] is False

    reference = client.post(
        f"/api/messages/{d_message['id']}/reference-to-main",
        json={"quoted_content": "JWT 分支里的 D 决策", "user_note": "引用给主线"},
    )

    assert reference.status_code == 201
    reference_body = reference.json()
    assert reference_body["source_branch_id"] == jwt_id
    assert reference_body["source_message_id"] == d_message["id"]
    assert reference_body["target_branch_id"] == main_id
    assert reference_body["quoted_content"] == "JWT 分支里的 D 决策"

    main_messages = client.get(f"/api/branches/{main_id}/messages").json()
    reference_message = main_messages[-1]
    assert reference_message["id"] == reference_body["target_message_id"]
    assert reference_message["message_type"] == "branch_reference"
    assert reference_message["node_type"] == "branch_reference"
    assert "来自分支「JWT 分支」的引用" in reference_message["content"]
    assert "JWT 分支里的 D 决策" in reference_message["content"]
    assert "D" not in [
        message["content"]
        for message in main_messages
        if message["message_type"] == "normal" and message["role"] == "user"
    ]

    branches_after_reference = client.get(f"/api/workspaces/{workspace_id}/branches").json()
    main_head_after_reference = next(
        branch["head_node_id"] for branch in branches_after_reference if branch["id"] == main_id
    )
    jwt_head_after_reference = next(
        branch["head_node_id"] for branch in branches_after_reference if branch["id"] == jwt_id
    )
    assert main_head_after_reference == reference_message["id"]
    assert jwt_head_after_reference == jwt_head_before_reference


def test_summarize_merge_and_search_history(tmp_path: Path, monkeypatch) -> None:
    class SummaryDraftClient(BaseModelClient):
        last_messages: list[dict] = []

        def chat(self, messages: list[dict], model: str) -> str:
            self.__class__.last_messages = [dict(message) for message in messages]
            return "JWT 分支摘要草稿：保留 jwt-search-token 决策。"

    client = make_client(tmp_path)
    monkeypatch.setattr(
        ModelClientFactory,
        "create",
        lambda provider, api_key="", base_url="": SummaryDraftClient(),
    )
    client.post(
        "/api/settings/model",
        json={
            "provider": "anthropic",
            "model": "claude-api-test",
            "api_key": "sk-ant-test-secret-abcd",
        },
    )

    workspace_id = client.get("/api/workspaces").json()[0]["id"]
    branches = client.get(f"/api/workspaces/{workspace_id}/branches").json()
    main_id = next(branch["id"] for branch in branches if branch["is_main"])
    client.post(f"/api/branches/{main_id}/chat", json={"message": "A"})
    b_message = client.post(f"/api/branches/{main_id}/chat", json={"message": "B"}).json()[
        "user_message"
    ]
    jwt = client.post(
        f"/api/messages/{b_message['id']}/fork",
        json={"name": "jwt-search-token", "title": "JWT Search Branch"},
    ).json()
    jwt_id = jwt["id"]
    d_message = client.post(
        f"/api/branches/{jwt_id}/chat",
        json={"message": "D jwt-search-token branch decision"},
    ).json()["user_message"]
    client.post(f"/api/messages/{d_message['id']}/star")

    summarize = client.post(f"/api/branches/{jwt_id}/summarize")

    assert summarize.status_code == 200
    summary_draft = summarize.json()["summary_draft"]
    assert "jwt-search-token" in summary_draft
    main_messages_before_merge = client.get(f"/api/branches/{main_id}/messages").json()
    assert all(message["message_type"] != "merge_summary" for message in main_messages_before_merge)
    prompt = SummaryDraftClient.last_messages[-1]["content"]
    assert "Diff messages:" in prompt
    assert "Starred messages:" in prompt
    assert "Branch notes:" in prompt

    merge = client.post(
        f"/api/branches/{jwt_id}/merge",
        json={"summary_content": "确认合并 jwt-search-token 摘要。"},
    )

    assert merge.status_code == 200
    merge_body = merge.json()
    assert merge_body["source_branch_id"] == jwt_id
    assert merge_body["target_branch_id"] == main_id
    assert merge_body["status"] == "merged"

    main_messages_after_merge = client.get(f"/api/branches/{main_id}/messages").json()
    merge_message = main_messages_after_merge[-1]
    assert merge_message["id"] == merge_body["summary_message_id"]
    assert merge_message["message_type"] == "merge_summary"
    assert merge_message["node_type"] == "merge_summary"
    assert merge_message["content"] == "确认合并 jwt-search-token 摘要。"
    assert "JWT Search Branch" in merge_message["metadata"]
    assert "D jwt-search-token branch decision" not in [
        message["content"]
        for message in main_messages_after_merge
        if message["message_type"] == "normal" and message["role"] == "user"
    ]

    branches_after_merge = client.get(f"/api/workspaces/{workspace_id}/branches").json()
    jwt_after_merge = next(branch for branch in branches_after_merge if branch["id"] == jwt_id)
    assert jwt_after_merge["status"] == "merged"

    search_message = client.get(
        f"/api/workspaces/{workspace_id}/search",
        params={"q": "branch decision"},
    )
    search_branch = client.get(
        f"/api/workspaces/{workspace_id}/search",
        params={"q": "JWT Search Branch"},
    )
    search_merge = client.get(
        f"/api/workspaces/{workspace_id}/search",
        params={"q": "确认合并"},
    )

    assert any(result["type"] == "message" for result in search_message.json())
    assert any(result["type"] == "branch" for result in search_branch.json())
    assert any(result["type"] == "merge" for result in search_merge.json())


@pytest.mark.skip(reason="demo feature removed")
def test_branchflow_demo_data_generation(tmp_path: Path) -> None:
    pytest.skip("demo feature removed")
