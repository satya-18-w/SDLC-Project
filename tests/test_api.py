"""API integration tests using FastAPI TestClient with the mock LLM."""
import os

os.environ["MOCK_LLM"] = "true"
os.environ["LLM_PROVIDER"] = "groq"

from fastapi.testclient import TestClient  # noqa: E402

from src.sdlc.api import dependencies  # noqa: E402
from src.sdlc.api.main import app  # noqa: E402
from src.sdlc.utils import constants as C  # noqa: E402

# Rebuild the executor deterministically against the mock LLM.
dependencies._executor = None
client = TestClient(app)

ALL_REVIEWS = [
    C.REVIEW_USER_STORIES,
    C.REVIEW_DESIGN_DOCUMENTS,
    C.REVIEW_CODE,
    C.REVIEW_SECURITY_RECOMMENDATIONS,
    C.REVIEW_TEST_CASES,
    C.REVIEW_QA_TESTING,
]


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_full_flow():
    r = client.post("/api/v1/start", json={"project_name": "Shop", "requirements": ["cart"]})
    assert r.status_code == 200
    task_id = r.json()["task_id"]
    assert task_id.startswith("sdlc-")

    r = client.post(
        "/api/v1/requirements",
        json={"task_id": task_id, "requirements": ["browse", "checkout"]},
    )
    assert r.status_code == 200
    assert r.json()["state"]["next_node"] == C.REVIEW_USER_STORIES

    for review_type in ALL_REVIEWS:
        r = client.post(
            "/api/v1/review",
            json={"task_id": task_id, "review_type": review_type, "status": "approved"},
        )
        assert r.status_code == 200, r.text

    r = client.get(f"/api/v1/status/{task_id}")
    assert r.status_code == 200
    assert r.json()["state"]["next_node"] == C.END


def test_requirements_validation():
    r = client.post("/api/v1/requirements", json={"task_id": "x", "requirements": []})
    assert r.status_code == 422


def test_review_validation():
    r = client.post(
        "/api/v1/review",
        json={"task_id": "x", "review_type": "bogus", "status": "approved"},
    )
    assert r.status_code == 400

    tid = client.post("/api/v1/start", json={"project_name": "S"}).json()["task_id"]
    r = client.post(
        "/api/v1/review",
        json={"task_id": tid, "review_type": C.REVIEW_CODE, "status": "feedback"},
    )
    assert r.status_code == 400
    assert "feedback is required" in r.json()["detail"]


def test_missing_task_returns_404():
    r = client.get("/api/v1/status/nope")
    assert r.status_code == 404


def test_artifact_download():
    tid = client.post("/api/v1/start", json={"project_name": "A"}).json()["task_id"]
    client.post("/api/v1/requirements", json={"task_id": tid, "requirements": ["r"]})
    for rt in ALL_REVIEWS:
        client.post("/api/v1/review", json={"task_id": tid, "review_type": rt, "status": "approved"})

    r = client.get(f"/api/v1/artifacts/{tid}/Generated_Code")
    assert r.status_code == 200

    r = client.get(f"/api/v1/artifacts/{tid}/DoesNotExist")
    assert r.status_code == 404