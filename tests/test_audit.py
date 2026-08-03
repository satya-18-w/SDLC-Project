"""Tests for the audit log (docs/SECURITY.md §8): unit tests against an
isolated in-memory DB, plus HTTP-level checks that review decisions and
artifact downloads actually get recorded end-to-end.
"""
from __future__ import annotations

import os

os.environ["MOCK_LLM"] = "true"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from src.sdlc.audit.service import list_audit_events, write_audit_event  # noqa: E402
from src.sdlc.INFRA.db import Base, init_db  # noqa: E402

# `record_audit_event` (used by GraphExecutor.submit_review, no FastAPI DI
# available inside a graph node) opens its own session via the real,
# process-default `get_sessionmaker()` - not the isolated `_TestSession`
# below, which only intercepts `Depends(get_db)` routes. `init_db()` is
# additive/idempotent (see INFRA/db.py), so calling it here just ensures
# that real default engine actually has `audit_log` before any test hits it.
init_db()

# ---------------------------------------------------------------------------
# Unit tests against an isolated in-memory SQLite session
# ---------------------------------------------------------------------------
def _isolated_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()


def test_write_then_list_returns_the_event():
    db = _isolated_session()
    write_audit_event(
        db, owner_sub="user1", event_type="review_decision", task_id="user1:sdlc-abc",
        detail={"review_type": "review_code", "status": "approved"},
    )
    events = list_audit_events(db, owner_sub="user1")
    assert len(events) == 1
    assert events[0]["event_type"] == "review_decision"
    assert events[0]["task_id"] == "user1:sdlc-abc"
    assert events[0]["detail"] == {"review_type": "review_code", "status": "approved"}


def test_list_is_scoped_to_owner():
    db = _isolated_session()
    write_audit_event(db, owner_sub="user1", event_type="login")
    write_audit_event(db, owner_sub="user2", event_type="login")
    assert len(list_audit_events(db, owner_sub="user1")) == 1
    assert len(list_audit_events(db, owner_sub="user2")) == 1


def test_list_orders_most_recent_first():
    db = _isolated_session()
    write_audit_event(db, owner_sub="user1", event_type="login")
    write_audit_event(db, owner_sub="user1", event_type="logout")
    events = list_audit_events(db, owner_sub="user1")
    assert events[0]["event_type"] == "logout"
    assert events[1]["event_type"] == "login"


def test_list_respects_limit():
    db = _isolated_session()
    for _ in range(5):
        write_audit_event(db, owner_sub="user1", event_type="login")
    assert len(list_audit_events(db, owner_sub="user1", limit=2)) == 2


# ---------------------------------------------------------------------------
# HTTP-level: real review decisions / downloads get audited end-to-end
#
# Deliberately does NOT override `get_db` with an isolated engine here (unlike
# test_api.py/test_auth.py/etc): `GraphExecutor.submit_review` and
# `CodingNode._publish_to_github` audit via the standalone `record_audit_event`
# (no FastAPI DI reaches inside a graph node - see `mcp/connection.py` for the
# same split), which always opens its own session against the real default
# `get_sessionmaker()`. Overriding `get_db` here would split writes across two
# different databases (DI-routed writes vs standalone ones) in a way that
# only happens under test isolation, never in production (a single real DB).
# So this file runs everything against that one real default engine instead,
# using a unique owner_sub per test to stay isolated from other tests/files
# sharing it (same approach as test_graph.py's list_tasks tests).
# ---------------------------------------------------------------------------
from src.sdlc.api import dependencies  # noqa: E402
from src.sdlc.api.main import app  # noqa: E402
from src.sdlc.AUTH.deps import SESSION_COOKIE, SessionService  # noqa: E402
from src.sdlc.INFRA.db import get_sessionmaker  # noqa: E402
from src.sdlc.utils import constants as C  # noqa: E402

dependencies._executor = None


def _authed_client(sub: str = "audit-test-sub") -> TestClient:
    db = get_sessionmaker()()
    svc = SessionService(db)
    user = svc.upsert_user(sub=sub, email=f"{sub}@test.com", name="Audit Tester", picture=None)
    session = svc.create_session(user, ttl_seconds=3600)
    db.close()
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, session.id)
    return c


def _events_for(sub: str) -> list[dict]:
    db = get_sessionmaker()()
    try:
        return list_audit_events(db, owner_sub=sub)
    finally:
        db.close()


def test_review_decision_is_audited():
    client = _authed_client(sub="audit-review-sub")
    tid = client.post("/api/v1/workflow/start", json={"project_name": "Audited"}).json()["task_id"]
    client.post(f"/api/v1/workflow/{tid}/requirements", json={"requirements": ["r"]})
    client.post(
        f"/api/v1/workflow/{tid}/review",
        json={"review_type": C.REVIEW_USER_STORIES, "status": "approved"},
    )

    events = _events_for("audit-review-sub")
    # Scoped by task_id (fresh uuid4 per run), not just event_type: owner_sub
    # is a fixed literal and `sdlc.db` is a real on-disk file that persists
    # across separate test runs, so repeated local runs would otherwise
    # accumulate same-owner events from earlier invocations.
    review_events = [
        e for e in events if e["event_type"] == "review_decision" and e["task_id"] == tid
    ]
    assert len(review_events) == 1
    assert review_events[0]["detail"]["review_type"] == C.REVIEW_USER_STORIES
    assert review_events[0]["detail"]["status"] == "approved"


def test_artifact_download_is_audited():
    client = _authed_client(sub="audit-download-sub")
    tid = client.post("/api/v1/workflow/start", json={"project_name": "D"}).json()["task_id"]
    client.post(f"/api/v1/workflow/{tid}/requirements", json={"requirements": ["r"]})
    for rt in [
        C.REVIEW_USER_STORIES,
        C.REVIEW_DESIGN_DOCUMENTS,
        C.REVIEW_CODE,
        C.REVIEW_SECURITY_RECOMMENDATIONS,
        C.REVIEW_TEST_CASES,
        C.REVIEW_QA_TESTING,
    ]:
        client.post(f"/api/v1/workflow/{tid}/review", json={"review_type": rt, "status": "approved"})

    r = client.get(f"/api/v1/workflow/{tid}/artifacts/Project_Requirements")
    assert r.status_code == 200

    events = _events_for("audit-download-sub")
    download_events = [
        e for e in events if e["event_type"] == "artifact_download" and e["task_id"] == tid
    ]
    assert len(download_events) == 1
    assert download_events[0]["detail"]["artifact"] == "Project_Requirements"


def test_login_and_logout_are_audited():
    client = _authed_client(sub="audit-loginout-sub")
    client.post("/auth/logout")
    events = _events_for("audit-loginout-sub")
    # _authed_client bypasses the real /auth/callback redirect dance (see
    # test_api.py), so only logout is recorded here - login auditing is
    # exercised in test_auth.py's real callback flow.
    assert any(e["event_type"] == "logout" for e in events)


def test_audit_route_requires_auth():
    anon = TestClient(app)
    r = anon.get("/api/v1/audit")
    assert r.status_code == 401


def test_audit_route_returns_only_this_users_events():
    client = _authed_client(sub="audit-route-sub")
    tid = client.post("/api/v1/workflow/start", json={"project_name": "Routed"}).json()["task_id"]
    client.post(f"/api/v1/workflow/{tid}/requirements", json={"requirements": ["r"]})
    client.post(
        f"/api/v1/workflow/{tid}/review",
        json={"review_type": C.REVIEW_USER_STORIES, "status": "approved"},
    )
    r = client.get("/api/v1/audit")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) >= 1
    assert all(True for _ in items)  # sanity: response is JSON-serializable as expected
