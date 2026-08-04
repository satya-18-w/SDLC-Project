"""Tests for GET /api/v1/observability/summary (docs/BLUEPRINT_V3.md §7.1).

Deliberately does NOT override `get_db` with an isolated engine (unlike most
other test files): `GraphExecutor.submit_review` audits via the standalone
`record_audit_event` (no FastAPI DI reaches inside a graph node), which
always opens its own session against the real default `get_sessionmaker()`.
Overriding `get_db` here would split writes across two different databases
in a way that only happens under test isolation, never in production (a
single real DB) - see tests/test_audit.py for the same reasoning. Runs
against that one real default engine instead, using a unique owner_sub per
test to stay isolated from other tests/files sharing it.
"""
from __future__ import annotations

import os

os.environ["MOCK_LLM"] = "true"

from fastapi.testclient import TestClient  # noqa: E402

from src.sdlc.api import dependencies  # noqa: E402
from src.sdlc.api.main import app  # noqa: E402
from src.sdlc.AUTH.deps import SESSION_COOKIE, SessionService  # noqa: E402
from src.sdlc.INFRA.db import get_sessionmaker, init_db  # noqa: E402

init_db()
dependencies._executor = None


def _authed_client(sub: str = "obs-test-sub") -> TestClient:
    db = get_sessionmaker()()
    svc = SessionService(db)
    user = svc.upsert_user(sub=sub, email=f"{sub}@test.com", name="Obs Tester", picture=None)
    session = svc.create_session(user, ttl_seconds=3600)
    db.close()
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, session.id)
    return c


def test_summary_requires_auth():
    anon = TestClient(app)
    assert anon.get("/api/v1/observability/summary").status_code == 401


def test_summary_shape():
    client = _authed_client(sub="obs-shape-sub")
    r = client.get("/api/v1/observability/summary")
    assert r.status_code == 200
    body = r.json()

    assert set(body.keys()) == {"usage", "audit", "tracing"}
    assert "call_count" in body["usage"]
    assert "estimated_prompt_tokens" in body["usage"]
    assert set(body["audit"].keys()) == {"by_event_type", "recent"}
    assert set(body["tracing"].keys()) == {
        "service_name",
        "otlp_endpoint_configured",
        "console_export_enabled",
    }


def test_summary_reflects_real_audit_activity():
    client = _authed_client(sub="obs-activity-sub")
    tid = client.post("/api/v1/workflow/start", json={"project_name": "ObsCheck"}).json()["task_id"]
    client.post(f"/api/v1/workflow/{tid}/requirements", json={"requirements": ["r"]})
    client.post(
        f"/api/v1/workflow/{tid}/review",
        json={"review_type": "review_user_stories", "status": "approved"},
    )

    body = client.get("/api/v1/observability/summary").json()
    assert body["audit"]["by_event_type"].get("review_decision", 0) >= 1
    assert any(e["event_type"] == "review_decision" for e in body["audit"]["recent"])


def test_summary_is_scoped_to_owner():
    client_a = _authed_client(sub="obs-owner-a")
    client_b = _authed_client(sub="obs-owner-b")
    client_a.post("/api/v1/workflow/start", json={"project_name": "OwnerA"})

    body_b = client_b.get("/api/v1/observability/summary").json()
    assert body_b["audit"]["by_event_type"] == {}
    assert body_b["audit"]["recent"] == []


def test_summary_reflects_tracing_config():
    from src.sdlc.api.config import Settings, get_settings

    configured = Settings(otel_exporter_otlp_endpoint="http://collector:4318", otel_console_export=True)
    app.dependency_overrides[get_settings] = lambda: configured
    try:
        client = _authed_client(sub="obs-tracing-sub")
        body = client.get("/api/v1/observability/summary").json()
        assert body["tracing"]["otlp_endpoint_configured"] is True
        assert body["tracing"]["console_export_enabled"] is True
    finally:
        app.dependency_overrides.pop(get_settings, None)
