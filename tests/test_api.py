"""API integration tests using FastAPI TestClient with the mock LLM.

Auth is exercised via a directly-created session (bypassing the Google
redirect dance, which `test_auth.py` already covers) so these tests focus on
the workflow route contract itself.
"""
import os

os.environ["MOCK_LLM"] = "true"
os.environ["LLM_PROVIDER"] = "groq"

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
from src.sdlc.utils import constants as C  # noqa: E402

# Isolated in-memory DB wired in via dependency_overrides rather than the
# DATABASE_URL env var: pytest imports every test module before running any
# test, so a shared lru_cache'd engine keyed off an env var would get
# repointed by whichever test file collects last (see test_auth.py).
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
    """`app` is a process-wide singleton shared with test_auth.py, and both
    files' module-level code runs at collection time (before any test runs);
    the last override written would otherwise win for everyone. Bracket this
    module's *execution* window instead so overrides don't leak across files
    (pytest runs one module's tests to completion before the next).
    """
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True)
def _reset_limiter_state():
    # slowapi's in-memory limits storage persists across requests within a
    # process, so this module's own many /workflow/start calls (well past
    # its 20/minute cap) would otherwise carry over and start 429ing
    # whichever test file happens to run next in the same pytest session.
    # Same pattern as test_rate_limit.py's own fixture.
    limiter.reset()
    yield


# Rebuild the executor deterministically against the mock LLM.
dependencies._executor = None

ALL_REVIEWS = [
    C.REVIEW_USER_STORIES,
    C.REVIEW_DESIGN_DOCUMENTS,
    C.REVIEW_CODE,
    C.REVIEW_SECURITY_RECOMMENDATIONS,
    C.REVIEW_TEST_CASES,
    C.REVIEW_QA_TESTING,
]


def _authed_client(sub: str = "test-sub-api") -> TestClient:
    db = _TestSession()
    svc = SessionService(db)
    user = svc.upsert_user(sub=sub, email=f"{sub}@test.com", name="API Tester", picture=None)
    session = svc.create_session(user, ttl_seconds=3600)
    db.close()
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, session.id)
    return c


client = _authed_client()


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_usage_route_requires_auth_and_returns_a_snapshot():
    anon = TestClient(app)
    assert anon.get("/api/v1/usage").status_code == 401

    r = client.get("/api/v1/usage")
    assert r.status_code == 200
    body = r.json()
    assert "call_count" in body
    assert "estimated_prompt_tokens" in body


def test_workflow_routes_require_auth():
    anon = TestClient(app)
    r = anon.post("/api/v1/workflow/start", json={"project_name": "X"})
    assert r.status_code == 401


def test_full_flow():
    r = client.post("/api/v1/workflow/start", json={"project_name": "Shop", "requirements": ["cart"]})
    assert r.status_code == 200
    task_id = r.json()["task_id"]
    assert ":sdlc-" in task_id

    r = client.post(
        f"/api/v1/workflow/{task_id}/requirements",
        json={"requirements": ["browse", "checkout"]},
    )
    assert r.status_code == 200
    assert r.json()["state"]["next_node"] == C.REVIEW_USER_STORIES

    for review_type in ALL_REVIEWS:
        r = client.post(
            f"/api/v1/workflow/{task_id}/review",
            json={"review_type": review_type, "status": "approved"},
        )
        assert r.status_code == 200, r.text

    r = client.get(f"/api/v1/workflow/{task_id}")
    assert r.status_code == 200
    assert r.json()["state"]["next_node"] == C.END

    r = client.get(f"/api/v1/workflow/{task_id}/status")
    assert r.status_code == 200
    assert r.json()["state"]["next_node"] == C.END


def test_requirements_validation():
    task_id = client.post("/api/v1/workflow/start", json={"project_name": "V"}).json()["task_id"]
    r = client.post(f"/api/v1/workflow/{task_id}/requirements", json={"requirements": []})
    assert r.status_code == 422


def test_review_validation():
    r = client.post(
        "/api/v1/workflow/does-not-exist/review",
        json={"review_type": "bogus", "status": "approved"},
    )
    assert r.status_code == 400

    tid = client.post("/api/v1/workflow/start", json={"project_name": "S"}).json()["task_id"]
    r = client.post(
        f"/api/v1/workflow/{tid}/review",
        json={"review_type": C.REVIEW_CODE, "status": "feedback"},
    )
    assert r.status_code == 400
    assert "feedback is required" in r.json()["detail"]


def test_missing_task_returns_404():
    r = client.get("/api/v1/workflow/test-sub-api:does-not-exist")
    assert r.status_code == 404


def test_other_users_task_returns_403():
    other = _authed_client(sub="someone-else")
    tid = client.post("/api/v1/workflow/start", json={"project_name": "Mine"}).json()["task_id"]
    r = other.get(f"/api/v1/workflow/{tid}")
    assert r.status_code == 403


def test_artifact_download():
    tid = client.post("/api/v1/workflow/start", json={"project_name": "A"}).json()["task_id"]
    client.post(f"/api/v1/workflow/{tid}/requirements", json={"requirements": ["r"]})
    for rt in ALL_REVIEWS:
        client.post(f"/api/v1/workflow/{tid}/review", json={"review_type": rt, "status": "approved"})

    r = client.get(f"/api/v1/workflow/{tid}/artifacts/Generated_Code")
    assert r.status_code == 200

    r = client.get(f"/api/v1/workflow/{tid}/artifacts/DoesNotExist")
    assert r.status_code == 404


def _reach_code_review(project_name: str) -> str:
    """Walks a task far enough (past generate_code) that `code_generated` is
    populated, without approving the code_review gate itself."""
    tid = client.post("/api/v1/workflow/start", json={"project_name": project_name}).json()["task_id"]
    client.post(f"/api/v1/workflow/{tid}/requirements", json={"requirements": ["r"]})
    for rt in (C.REVIEW_USER_STORIES, C.REVIEW_DESIGN_DOCUMENTS):
        client.post(f"/api/v1/workflow/{tid}/review", json={"review_type": rt, "status": "approved"})
    return tid


def test_list_code_files_empty_before_code_generated():
    tid = client.post("/api/v1/workflow/start", json={"project_name": "NoCode"}).json()["task_id"]
    r = client.get(f"/api/v1/workflow/{tid}/files")
    assert r.status_code == 200
    assert r.json()["files"] == []


def test_list_code_files_returns_generated_files():
    tid = _reach_code_review("Files")
    r = client.get(f"/api/v1/workflow/{tid}/files")
    assert r.status_code == 200
    files = r.json()["files"]
    # MockLLM's canned response has no "# FILE:" markers, so split_code_files
    # falls back to a single main.py - a real provider would return several.
    assert files == [{"name": "main.py", "content": files[0]["content"]}]
    assert files[0]["content"]


def test_save_code_file_persists_without_advancing_graph():
    tid = _reach_code_review("SaveFile")

    # Leading/trailing blank lines are intentionally normalized away by the
    # split/join round-trip (matching split_code_files's own behavior) - use
    # content with none so both responses below are unambiguous.
    r = client.post(f"/api/v1/workflow/{tid}/files/main.py", json={"content": "# edited\nprint(1)"})
    assert r.status_code == 200, r.text
    assert r.json()["files"] == [{"name": "main.py", "content": "# edited\nprint(1)"}]

    # graph position unchanged - still parked at code_review, not advanced.
    state = client.get(f"/api/v1/workflow/{tid}").json()["state"]
    assert state["next_node"] == C.CODE_REVIEW

    # re-fetch reflects the persisted edit (round-tripped through code_generated).
    refetched = client.get(f"/api/v1/workflow/{tid}/files").json()["files"]
    assert refetched == [{"name": "main.py", "content": "# edited\nprint(1)"}]


def test_save_code_file_unknown_filename_returns_404():
    tid = _reach_code_review("Unknown")
    r = client.post(f"/api/v1/workflow/{tid}/files/does_not_exist.py", json={"content": "x"})
    assert r.status_code == 404


def test_save_code_file_before_code_generated_returns_404():
    tid = client.post("/api/v1/workflow/start", json={"project_name": "TooEarly"}).json()["task_id"]
    r = client.post(f"/api/v1/workflow/{tid}/files/main.py", json={"content": "x"})
    assert r.status_code == 404


def test_save_code_file_other_users_task_returns_403():
    other = _authed_client(sub="files-other-user")
    tid = _reach_code_review("Owner")
    r = other.post(f"/api/v1/workflow/{tid}/files/main.py", json={"content": "x"})
    assert r.status_code == 403


def test_save_code_file_nested_filename():
    """Exercises the {filename:path} route match for a name containing '/'.
    MockLLM's own output always falls back to a flat main.py, so a nested
    name is injected directly into the store first."""
    from src.sdlc.cache.redis_cache import get_state_from_store, save_state_to_store

    tid = _reach_code_review("Nested")
    state = get_state_from_store(tid)
    state["code_generated"] = "# FILE: models/user.py\nclass User: pass\n"
    save_state_to_store(tid, state)

    r = client.post(
        f"/api/v1/workflow/{tid}/files/models/user.py",
        json={"content": "class User:\n    id: int"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["files"] == [{"name": "models/user.py", "content": "class User:\n    id: int"}]


def test_resume_returns_live_state():
    tid = client.post("/api/v1/workflow/start", json={"project_name": "R"}).json()["task_id"]
    r = client.post(f"/api/v1/workflow/{tid}/resume")
    assert r.status_code == 200
    assert r.json()["state"]["next_node"] == C.GET_USER_REQUIREMENTS


def test_delete_task():
    tid = client.post("/api/v1/workflow/start", json={"project_name": "D"}).json()["task_id"]
    r = client.delete(f"/api/v1/workflow/{tid}")
    assert r.status_code == 204
    r = client.get(f"/api/v1/workflow/{tid}")
    assert r.status_code == 404


def test_list_workflows_returns_only_this_users_tasks():
    other = _authed_client(sub="list-owner-other")
    mine = _authed_client(sub="list-owner-mine")

    tid = mine.post("/api/v1/workflow/start", json={"project_name": "Mine"}).json()["task_id"]
    other.post("/api/v1/workflow/start", json={"project_name": "Theirs"})

    r = mine.get("/api/v1/workflow")
    assert r.status_code == 200
    items = r.json()["items"]
    task_ids = {item["task_id"] for item in items}
    assert tid in task_ids
    assert all(t.startswith("list-owner-mine:") for t in task_ids)


def test_list_workflows_requires_auth():
    anon = TestClient(app)
    r = anon.get("/api/v1/workflow")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_stream_emits_interrupt_then_done():
    # Exercise the SSE generator directly rather than through a live HTTP
    # streaming response: a long-lived StreamingResponse doesn't play well
    # with the test clients' sync-over-async wrapper, and the generator is
    # the actual unit of behavior worth pinning down here.
    from src.sdlc.api.routers.workflow import workflow_sse_events

    tid = client.post("/api/v1/workflow/start", json={"project_name": "Stream"}).json()["task_id"]
    gen = workflow_sse_events(dependencies.get_executor(), tid, owner_sub="test-sub-api", poll_every_s=0.01)
    try:
        first = await anext(gen)
        assert first.startswith("event: interrupt\n")
        assert C.GET_USER_REQUIREMENTS in first

        client.post(
            f"/api/v1/workflow/{tid}/requirements", json={"requirements": ["r"]}
        )
        for rt in ALL_REVIEWS:
            client.post(f"/api/v1/workflow/{tid}/review", json={"review_type": rt, "status": "approved"})

        second = await anext(gen)
        assert second.startswith("event: done\n")
    finally:
        await gen.aclose()
