"""Auth flow tests: OIDC exchange/verification are monkeypatched so the whole
suite runs offline, matching the project's MOCK_LLM=1 philosophy."""
import os

os.environ["MOCK_LLM"] = "true"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import pytest  # noqa: E402

from src.sdlc.api.config import Settings, get_settings  # noqa: E402
from src.sdlc.INFRA.db import Base, get_db  # noqa: E402

from src.sdlc.api.main import app  # noqa: E402
from src.sdlc.AUTH.deps import SESSION_COOKIE  # noqa: E402
from src.sdlc.AUTH.oauth import GoogleOAuthClient  # noqa: E402

# Wire in an isolated in-memory DB and fixed test settings via
# dependency_overrides rather than env vars + lru_cache.cache_clear(): pytest
# imports every test module before running any test, so a shared, env-driven
# singleton would get repointed by whichever test file collects last.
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


_test_settings = Settings(
    google_client_id="test-client-id",
    google_client_secret="test-client-secret",
    google_redirect_uri="http://localhost:8000/auth/callback",
)


@pytest.fixture(autouse=True, scope="module")
def _use_isolated_overrides():
    """`app` is a process-wide singleton shared with test_api.py; bracket this
    module's *execution* window (not collection time) so overrides don't leak
    across files. See the matching fixture in test_api.py for why."""
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = lambda: _test_settings
    yield
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_settings, None)


client = TestClient(app)

FAKE_CLAIMS = {
    "sub": "google-user-1",
    "email": "person@example.com",
    "name": "Person",
    "picture": "https://example.com/p.png",
}


@pytest.fixture(autouse=True)
def _patch_google(monkeypatch):
    monkeypatch.setattr(
        GoogleOAuthClient, "exchange_code", lambda self, **kw: {"id_token": "fake"}
    )
    monkeypatch.setattr(
        GoogleOAuthClient,
        "verify_id_token",
        lambda self, id_token, *, nonce: {**FAKE_CLAIMS, "nonce": nonce},
    )


def _login_and_get_session_cookie() -> str:
    login_resp = client.get("/auth/login", follow_redirects=False)
    assert login_resp.status_code == 302
    assert "accounts.google.com" in login_resp.headers["location"]
    pending_cookie = login_resp.cookies.get("sdlc_oauth_pending")
    assert pending_cookie

    import http.cookies
    import json

    # Cookie values containing JSON get RFC-quoted (backslash/octal escapes);
    # round-trip through SimpleCookie to get the raw string back.
    jar = http.cookies.SimpleCookie()
    jar.load(f"sdlc_oauth_pending={pending_cookie}")
    pending = json.loads(jar["sdlc_oauth_pending"].value)
    callback_resp = client.get(
        "/auth/callback",
        params={"code": "fake-code", "state": pending["state"]},
        follow_redirects=False,
    )
    assert callback_resp.status_code == 302
    assert callback_resp.headers["location"].endswith("/dashboard")
    session_cookie = callback_resp.cookies.get(SESSION_COOKIE)
    assert session_cookie
    return session_cookie


def test_login_redirects_to_google():
    resp = client.get("/auth/login", follow_redirects=False)
    assert resp.status_code == 302
    assert "accounts.google.com" in resp.headers["location"]
    assert "code_challenge=" in resp.headers["location"]


def test_callback_rejects_state_mismatch():
    client.get("/auth/login", follow_redirects=False)
    resp = client.get(
        "/auth/callback", params={"code": "x", "state": "bogus"}, follow_redirects=False
    )
    assert resp.status_code == 400


def test_full_login_flow_and_me():
    session_cookie = _login_and_get_session_cookie()
    client.cookies.set(SESSION_COOKIE, session_cookie)

    me_resp = client.get("/api/v1/me")
    assert me_resp.status_code == 200
    body = me_resp.json()
    assert body["email"] == FAKE_CLAIMS["email"]
    assert body["sub"] == FAKE_CLAIMS["sub"]


def test_me_requires_auth():
    anon = TestClient(app)
    resp = anon.get("/api/v1/me")
    assert resp.status_code == 401


def test_logout_revokes_session():
    session_cookie = _login_and_get_session_cookie()
    client.cookies.set(SESSION_COOKIE, session_cookie)

    logout_resp = client.post("/auth/logout")
    assert logout_resp.status_code == 204

    me_resp = client.get("/api/v1/me")
    assert me_resp.status_code == 401
