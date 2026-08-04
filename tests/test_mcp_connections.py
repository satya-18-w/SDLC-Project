"""Tests for the /api/v1/integrations/mcp/* generic connector routes
(docs/BLUEPRINT_V3.md §7.2).

Same isolated-in-memory-DB + `app.dependency_overrides` pattern as
test_github_routes.py. `get_mcp_client` is overridden with a small fake
`ToolCaller` (not `FakeGitHubToolCaller`, which only knows GitHub's tools) so
`/test` is exercised without spawning a real `npx` subprocess.
"""
import os

from cryptography.fernet import Fernet

os.environ["MOCK_LLM"] = "true"
os.environ.setdefault("ENCRYPTION_KEY", Fernet.generate_key().decode())

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from src.sdlc.api.dependencies import get_mcp_client  # noqa: E402
from src.sdlc.api.main import app  # noqa: E402
from src.sdlc.AUTH.deps import SESSION_COOKIE, SessionService  # noqa: E402
from src.sdlc.INFRA.db import Base, get_db  # noqa: E402
from src.sdlc.mcp.client import ToolResult  # noqa: E402

_engine = create_engine(
    "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
Base.metadata.create_all(_engine)
_TestSession = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)


def _override_get_db():
    db = _TestSession()
    try:
        yield db
    finally:
        db.close()


class _FakeToolCaller:
    """Records the kwargs each call arrived with, so tests can assert
    `credential_delivery` was resolved into the right shape (env vs arg)."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.fail_servers: set[str] = set()

    async def call_tool(self, server, tool, args, *, env_overrides=None, extra_args=None):
        self.calls.append(
            {"server": server, "tool": tool, "args": args, "env_overrides": env_overrides, "extra_args": extra_args}
        )
        if server in self.fail_servers:
            return ToolResult(ok=False, error="simulated failure")
        return ToolResult(ok=True, data={})


_fake_tool_caller = _FakeToolCaller()


@pytest.fixture(autouse=True, scope="module")
def _use_isolated_overrides():
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_mcp_client] = lambda: _fake_tool_caller
    yield
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_mcp_client, None)


def _authed_client(sub: str = "mcp-test-user") -> TestClient:
    db = _TestSession()
    session = SessionService(db).create_session(
        SessionService(db).upsert_user(sub=sub, email=f"{sub}@test.com", name="MCP Tester", picture=None),
        ttl_seconds=3600,
    )
    db.close()
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, session.id)
    return c


client = _authed_client()


def test_routes_require_auth():
    anon = TestClient(app)
    assert anon.get("/api/v1/integrations/mcp").status_code == 401
    assert anon.post("/api/v1/integrations/mcp", json={}).status_code == 401


def test_catalog_lists_configurable_servers_not_github():
    r = client.get("/api/v1/integrations/mcp/catalog")
    assert r.status_code == 200
    types = {entry["server_type"] for entry in r.json()}
    assert types == {"slack", "postgres", "filesystem"}


def test_create_rejects_unknown_server_type():
    r = client.post(
        "/api/v1/integrations/mcp", json={"server_type": "github", "name": "x", "credentials": {}}
    )
    assert r.status_code == 400


def test_create_rejects_missing_credential_fields():
    r = client.post(
        "/api/v1/integrations/mcp",
        json={"server_type": "slack", "name": "My Slack", "credentials": {"SLACK_BOT_TOKEN": "xoxb-1"}},
    )
    assert r.status_code == 422


def test_create_list_delete_slack_connection():
    r = client.post(
        "/api/v1/integrations/mcp",
        json={
            "server_type": "slack",
            "name": "Team Slack",
            "credentials": {"SLACK_BOT_TOKEN": "xoxb-1", "SLACK_TEAM_ID": "T123"},
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body["server_type"] == "slack" and body["name"] == "Team Slack"
    connection_id = body["id"]

    r = client.get("/api/v1/integrations/mcp")
    assert any(c["id"] == connection_id for c in r.json())

    r = client.delete(f"/api/v1/integrations/mcp/{connection_id}")
    assert r.status_code == 204
    assert not any(c["id"] == connection_id for c in client.get("/api/v1/integrations/mcp").json())


def test_connections_are_scoped_to_owner():
    other = _authed_client(sub="mcp-owner-other")
    other.post(
        "/api/v1/integrations/mcp",
        json={
            "server_type": "filesystem",
            "name": "Repo",
            "credentials": {"root_path": "/tmp"},
        },
    )
    assert client.get("/api/v1/integrations/mcp").json() == []


def test_test_connection_env_delivery_calls_with_env_overrides():
    r = client.post(
        "/api/v1/integrations/mcp",
        json={
            "server_type": "slack",
            "name": "Env Slack",
            "credentials": {"SLACK_BOT_TOKEN": "xoxb-env", "SLACK_TEAM_ID": "T999"},
        },
    )
    connection_id = r.json()["id"]

    r = client.post(f"/api/v1/integrations/mcp/{connection_id}/test")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "error": None}

    call = _fake_tool_caller.calls[-1]
    assert call["server"] == "slack"
    assert call["env_overrides"] == {"SLACK_BOT_TOKEN": "xoxb-env", "SLACK_TEAM_ID": "T999"}
    assert call["extra_args"] is None


def test_test_connection_arg_delivery_calls_with_extra_args():
    r = client.post(
        "/api/v1/integrations/mcp",
        json={
            "server_type": "postgres",
            "name": "Prod DB",
            "credentials": {"connection_string": "postgresql://u:p@host/db"},
        },
    )
    connection_id = r.json()["id"]

    r = client.post(f"/api/v1/integrations/mcp/{connection_id}/test")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "error": None}

    call = _fake_tool_caller.calls[-1]
    assert call["server"] == "postgres"
    assert call["extra_args"] == ["postgresql://u:p@host/db"]
    assert call["env_overrides"] is None


def test_test_connection_surfaces_failure():
    _fake_tool_caller.fail_servers.add("filesystem")
    r = client.post(
        "/api/v1/integrations/mcp",
        json={
            "server_type": "filesystem",
            "name": "Local repo",
            "credentials": {"root_path": "/tmp/repo"},
        },
    )
    connection_id = r.json()["id"]

    r = client.post(f"/api/v1/integrations/mcp/{connection_id}/test")
    assert r.status_code == 200
    assert r.json() == {"ok": False, "error": "simulated failure"}


def test_test_connection_requires_existing_connection():
    r = client.post("/api/v1/integrations/mcp/does-not-exist/test")
    assert r.status_code == 404


def test_delete_requires_existing_connection():
    r = client.delete("/api/v1/integrations/mcp/does-not-exist")
    assert r.status_code == 404


def test_credentials_are_encrypted_at_rest():
    from src.sdlc.INFRA.models import McpConnection

    r = client.post(
        "/api/v1/integrations/mcp",
        json={
            "server_type": "slack",
            "name": "Check Encryption",
            "credentials": {"SLACK_BOT_TOKEN": "xoxb-secret-value", "SLACK_TEAM_ID": "T1"},
        },
    )
    connection_id = r.json()["id"]

    db = _TestSession()
    row = db.query(McpConnection).filter_by(id=connection_id).one()
    assert "xoxb-secret-value" not in row.credentials
    db.close()
