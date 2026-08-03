"""Tests for the /api/v1/integrations/github/* routes.

Uses the same isolated-in-memory-DB + `app.dependency_overrides` pattern as
test_api.py/test_auth.py (see tests/test_auth.py for why: pytest imports
every test module before running any test, so a shared, env-driven singleton
would get repointed by whichever test file collects last).
"""
import os

from cryptography.fernet import Fernet

os.environ["MOCK_LLM"] = "true"
# get_encryptor() reads this directly (not via FastAPI DI, since it's also
# used from inside graph nodes) - any valid key is fine, no isolation needed.
os.environ.setdefault("ENCRYPTION_KEY", Fernet.generate_key().decode())

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from src.sdlc.api.dependencies import get_github_tool_caller  # noqa: E402
from src.sdlc.api.main import app  # noqa: E402
from src.sdlc.AUTH.deps import SessionService  # noqa: E402
from src.sdlc.INFRA.db import Base, get_db  # noqa: E402
from src.sdlc.mcp.fake import FakeGitHubToolCaller  # noqa: E402
from src.sdlc.mcp.github_oauth import GitHubOAuthClient  # noqa: E402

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


_fake_tool_caller = FakeGitHubToolCaller()


@pytest.fixture(autouse=True, scope="module")
def _use_isolated_overrides():
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_github_tool_caller] = lambda: _fake_tool_caller
    yield
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_github_tool_caller, None)


def _authed_client(sub: str = "gh-test-user") -> TestClient:
    db = _TestSession()
    session = SessionService(db).create_session(
        SessionService(db).upsert_user(sub=sub, email=f"{sub}@test.com", name="GH Tester", picture=None),
        ttl_seconds=3600,
    )
    db.close()
    from src.sdlc.AUTH.deps import SESSION_COOKIE

    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, session.id)
    return c


client = _authed_client()


@pytest.fixture(autouse=True)
def _patch_github_oauth(monkeypatch):
    monkeypatch.setattr(
        GitHubOAuthClient, "exchange_code", lambda self, code: {"access_token": f"tok-for-{code}"}
    )
    monkeypatch.setattr(
        GitHubOAuthClient, "get_authenticated_user", lambda self, token: {"login": "octocat"}
    )


def test_status_when_not_connected():
    r = client.get("/api/v1/integrations/github/status")
    assert r.status_code == 200
    assert r.json() == {"connected": False, "username": None}


def test_connect_then_status_then_repos_then_revoke():
    r = client.post("/api/v1/integrations/github/connect", json={"code": "abc123"})
    assert r.status_code == 200
    assert r.json() == {"connected": True, "username": "octocat"}

    r = client.get("/api/v1/integrations/github/status")
    assert r.status_code == 200
    assert r.json() == {"connected": True, "username": "octocat"}

    r = client.get("/api/v1/integrations/github/repos")
    assert r.status_code == 200
    repos = r.json()["repos"]
    assert any(repo["full_name"] == "acme/widgets" and repo["owner"] == "acme" for repo in repos)

    r = client.delete("/api/v1/integrations/github")
    assert r.status_code == 204

    r = client.get("/api/v1/integrations/github/status")
    assert r.json() == {"connected": False, "username": None}


def test_repos_requires_connection():
    other = _authed_client(sub="gh-not-connected")
    r = other.get("/api/v1/integrations/github/repos")
    assert r.status_code == 400


def test_login_redirects_to_github_with_state_cookie():
    r = client.get("/api/v1/integrations/github/login", follow_redirects=False)
    assert r.status_code == 302
    location = r.headers["location"]
    assert location.startswith("https://github.com/login/oauth/authorize?")
    assert "sdlc_github_oauth_pending" in r.cookies

    state = r.cookies["sdlc_github_oauth_pending"]
    assert f"state={state}" in location


def test_callback_exchanges_code_and_redirects_to_frontend():
    login_resp = client.get("/api/v1/integrations/github/login", follow_redirects=False)
    state = login_resp.cookies["sdlc_github_oauth_pending"]
    client.cookies.set("sdlc_github_oauth_pending", state)

    r = client.get(
        f"/api/v1/integrations/github/callback?code=xyz789&state={state}", follow_redirects=False
    )
    assert r.status_code == 302
    assert r.headers["location"].endswith("/settings?github=connected")

    status = client.get("/api/v1/integrations/github/status")
    assert status.json() == {"connected": True, "username": "octocat"}
    client.delete("/api/v1/integrations/github")  # reset for other tests


def test_callback_rejects_mismatched_state():
    client.get("/api/v1/integrations/github/login", follow_redirects=False)
    client.cookies.set("sdlc_github_oauth_pending", "some-valid-looking-state")

    r = client.get(
        "/api/v1/integrations/github/callback?code=xyz789&state=wrong-state", follow_redirects=False
    )
    assert r.status_code == 400


def test_integrations_require_auth():
    anon = TestClient(app)
    r = anon.get("/api/v1/integrations/github/status")
    assert r.status_code == 401
