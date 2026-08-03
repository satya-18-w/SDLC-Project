"""Tests that rate limiting (docs/SECURITY.md §7) actually triggers a 429.

Uses the same isolated-in-memory-DB + `app.dependency_overrides` pattern as
`test_api.py` (pytest imports every test module before running any test, so
a shared engine keyed off env vars would collide across files).
"""
from __future__ import annotations

import os

os.environ["MOCK_LLM"] = "true"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from src.sdlc.api import dependencies  # noqa: E402
from src.sdlc.api.main import app  # noqa: E402
from src.sdlc.api.rate_limit import limiter  # noqa: E402
from src.sdlc.AUTH.deps import SESSION_COOKIE, SessionService  # noqa: E402
from src.sdlc.INFRA.db import Base, get_db  # noqa: E402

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


@pytest.fixture(autouse=True, scope="module")
def _use_isolated_db():
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True)
def _reset_limiter_state():
    # slowapi's in-memory limits storage persists across requests within a
    # process; reset it so tests don't interfere with each other's counts.
    limiter.reset()
    yield


dependencies._executor = None


def _authed_client(sub: str = "ratelimit-test-sub") -> TestClient:
    db = _TestSession()
    svc = SessionService(db)
    user = svc.upsert_user(sub=sub, email=f"{sub}@test.com", name="RL Tester", picture=None)
    session = svc.create_session(user, ttl_seconds=3600)
    db.close()
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, session.id)
    return c


def test_workflow_start_is_rate_limited_after_20_per_minute():
    client = _authed_client()
    statuses = [
        client.post("/api/v1/workflow/start", json={"project_name": f"P{i}"}).status_code
        for i in range(21)
    ]
    assert statuses[:20] == [200] * 20
    assert statuses[20] == 429


def test_auth_login_is_rate_limited_after_10_per_minute():
    anon = TestClient(app)
    statuses = [
        anon.get("/auth/login", follow_redirects=False).status_code for _ in range(11)
    ]
    assert statuses[:10] == [302] * 10
    assert statuses[10] == 429
