"""Tests for `docker_publish/` (docs/BLUEPRINT_V3.md §7.3).

Three layers, matching `tests/test_sandbox.py`'s convention for Docker-SDK
code: (1) pure Dockerfile-generation logic — no Docker needed; (2)
`DockerPublisher` with a fake docker client (this WSL dev environment has no
daemon, per `test_sandbox.py`'s own note) verifying build/login/push/
smoke-test call shape and error handling; (3) the FastAPI routes with both
the DB and the publisher overridden.
"""
from __future__ import annotations

import os

from cryptography.fernet import Fernet

os.environ["MOCK_LLM"] = "true"
os.environ.setdefault("ENCRYPTION_KEY", Fernet.generate_key().decode())

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from src.sdlc.docker_publish.dockerfile_gen import generate_dockerfile  # noqa: E402
from src.sdlc.docker_publish.service import (  # noqa: E402
    DockerPublisher,
    DockerPublishError,
    connect_registry,
    list_registry_connections,
    revoke_registry_connection,
)
from src.sdlc.INFRA.db import Base  # noqa: E402
from src.sdlc.INFRA.models import User  # noqa: E402

# ---------------------------------------------------------------------------
# dockerfile_gen — pure logic, no Docker involved
# ---------------------------------------------------------------------------
def test_requirements_txt_present_uses_pip_install_dash_r():
    dockerfile = generate_dockerfile({"main.py": "print('hi')", "requirements.txt": "requests\n"})
    assert "COPY requirements.txt ." in dockerfile
    assert "pip install --no-cache-dir -r requirements.txt" in dockerfile


def test_fastapi_detected_without_requirements_installs_fastapi_and_uses_uvicorn_cmd():
    code = "from fastapi import FastAPI\napp = FastAPI()\n"
    dockerfile = generate_dockerfile({"main.py": code})
    assert "pip install --no-cache-dir fastapi" in dockerfile
    assert 'CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]' in dockerfile


def test_flask_detected_installs_flask():
    dockerfile = generate_dockerfile({"main.py": "from flask import Flask\napp = Flask(__name__)\n"})
    assert "pip install --no-cache-dir flask" in dockerfile


def test_plain_script_with_no_known_framework_skips_pip_install():
    dockerfile = generate_dockerfile({"main.py": "print('hello world')\n"})
    assert "pip install" not in dockerfile
    assert 'CMD ["python", "main.py"]' in dockerfile


def test_falls_back_to_first_py_file_alphabetically_when_no_main_py():
    dockerfile = generate_dockerfile({"zzz.py": "pass", "app.py": "pass"})
    assert 'CMD ["python", "app.py"]' in dockerfile


def test_raises_when_no_python_files():
    with pytest.raises(ValueError):
        generate_dockerfile({"README.md": "no code here"})


# ---------------------------------------------------------------------------
# DockerPublisher — build/push/smoke-test orchestration with a fake client
# ---------------------------------------------------------------------------
class _FakeImages:
    def __init__(self, push_entries=None, build_error=None):
        self.build_calls: list[dict] = []
        self.push_calls: list[dict] = []
        self._push_entries = push_entries if push_entries is not None else [{"status": "done"}]
        self._build_error = build_error

    def build(self, **kwargs):
        self.build_calls.append(kwargs)
        if self._build_error:
            raise self._build_error
        return (object(), iter([]))

    def push(self, repository, **kwargs):
        self.push_calls.append({"repository": repository, **kwargs})
        return iter(self._push_entries)


class _FakeContainer:
    def __init__(self, status="running"):
        self.status = status
        self.removed = False

    def reload(self):
        pass

    def remove(self, force=False):
        self.removed = True


class _FakeContainers:
    def __init__(self, container=None, run_error=None):
        self.run_calls: list[dict] = []
        self._container = container or _FakeContainer()
        self._run_error = run_error

    def run(self, image, **kwargs):
        self.run_calls.append({"image": image, **kwargs})
        if self._run_error:
            raise self._run_error
        return self._container


class _FakeDockerClient:
    def __init__(self, *, push_entries=None, build_error=None, container=None, run_error=None):
        self.images = _FakeImages(push_entries=push_entries, build_error=build_error)
        self.containers = _FakeContainers(container=container, run_error=run_error)
        self.login_calls: list[dict] = []

    def login(self, **kwargs):
        self.login_calls.append(kwargs)


class _Connection:
    """Stand-in for `DockerRegistryConnection` — avoids a real DB row for
    pure service-layer tests."""

    def __init__(self, registry, username, encrypted_token):
        self.registry = registry
        self.username = username
        self.token = encrypted_token


def _encrypted(token: str) -> str:
    from src.sdlc.INFRA.encryption import get_encryptor

    return get_encryptor().encrypt(token)


def _publisher_with(client) -> DockerPublisher:
    publisher = DockerPublisher()
    publisher._client = client
    return publisher


FILES = {"main.py": "print('hello')\n"}


def test_publish_dockerhub_omits_registry_kwarg_and_uses_username_prefixed_repo():
    client = _FakeDockerClient()
    publisher = _publisher_with(client)
    connection = _Connection("dockerhub", "alice", _encrypted("hunter2"))

    result = publisher.publish(task_id="t1", project_name="My App", files=FILES, connection=connection)

    assert result["ok"] is True
    assert result["image"] == "alice/my-app:latest"
    assert client.images.build_calls[0]["tag"] == "alice/my-app:latest"
    assert "registry" not in client.login_calls[0]
    assert client.login_calls[0] == {"username": "alice", "password": "hunter2"}
    assert client.images.push_calls[0]["repository"] == "alice/my-app"


def test_publish_ghcr_prefixes_host_and_passes_registry_to_login():
    client = _FakeDockerClient()
    publisher = _publisher_with(client)
    connection = _Connection("ghcr", "bob", _encrypted("ghp_abc"))

    result = publisher.publish(task_id="t2", project_name="Widgets!", files=FILES, connection=connection, tag="v1")

    assert result["image"] == "ghcr.io/bob/widgets:v1"
    assert client.login_calls[0]["registry"] == "ghcr.io"
    assert client.images.push_calls[0]["repository"] == "ghcr.io/bob/widgets"
    assert client.images.push_calls[0]["tag"] == "v1"


def test_publish_raises_when_daemon_unavailable(monkeypatch):
    publisher = DockerPublisher()
    monkeypatch.setattr(
        publisher, "_get_client", lambda: (_ for _ in ()).throw(DockerPublishError("no docker socket"))
    )
    connection = _Connection("dockerhub", "alice", _encrypted("x"))
    with pytest.raises(DockerPublishError):
        publisher.publish(task_id="t3", project_name="P", files=FILES, connection=connection)


def test_publish_raises_when_build_fails():
    from docker.errors import DockerException

    client = _FakeDockerClient(build_error=DockerException("bad Dockerfile"))
    publisher = _publisher_with(client)
    connection = _Connection("dockerhub", "alice", _encrypted("x"))
    with pytest.raises(DockerPublishError, match="build failed"):
        publisher.publish(task_id="t4", project_name="P", files=FILES, connection=connection)


def test_publish_raises_when_push_reports_error():
    client = _FakeDockerClient(push_entries=[{"error": "denied: permission_denied"}])
    publisher = _publisher_with(client)
    connection = _Connection("dockerhub", "alice", _encrypted("x"))
    with pytest.raises(DockerPublishError, match="permission_denied"):
        publisher.publish(task_id="t5", project_name="P", files=FILES, connection=connection)


def test_publish_raises_with_no_entrypoint():
    client = _FakeDockerClient()
    publisher = _publisher_with(client)
    connection = _Connection("dockerhub", "alice", _encrypted("x"))
    with pytest.raises(DockerPublishError):
        publisher.publish(task_id="t6", project_name="P", files={"README.md": "x"}, connection=connection)


def test_smoke_test_true_when_container_running():
    client = _FakeDockerClient(container=_FakeContainer(status="running"))
    publisher = _publisher_with(client)
    connection = _Connection("dockerhub", "alice", _encrypted("x"))
    result = publisher.publish(task_id="t7", project_name="P", files=FILES, connection=connection)
    assert result["smoke_test_passed"] is True
    assert client.containers.run_calls[0]["network_mode"] == "none"


def test_smoke_test_false_when_container_exits_immediately():
    client = _FakeDockerClient(container=_FakeContainer(status="exited"))
    publisher = _publisher_with(client)
    connection = _Connection("dockerhub", "alice", _encrypted("x"))
    result = publisher.publish(task_id="t8", project_name="P", files=FILES, connection=connection)
    assert result["ok"] is True  # smoke-test failure doesn't fail the publish itself
    assert result["smoke_test_passed"] is False


def test_smoke_test_false_when_container_fails_to_start():
    from docker.errors import DockerException

    client = _FakeDockerClient(run_error=DockerException("no such image"))
    publisher = _publisher_with(client)
    connection = _Connection("dockerhub", "alice", _encrypted("x"))
    result = publisher.publish(task_id="t9", project_name="P", files=FILES, connection=connection)
    assert result["smoke_test_passed"] is False


# ---------------------------------------------------------------------------
# Registry connection CRUD (service layer, real in-memory DB)
# ---------------------------------------------------------------------------
@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = Session()
    yield session
    session.close()


@pytest.fixture()
def user(db_session):
    u = User(sub="docker-crud-user", email="docker-crud@test.com", name="Docker Tester")
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u


def test_connect_registry_rejects_unknown_registry(db_session, user):
    with pytest.raises(ValueError):
        connect_registry(db_session, user, registry="bogus", username="x", token="y")


def test_connect_registry_creates_then_upserts_on_reconnect(db_session, user):
    connect_registry(db_session, user, registry="dockerhub", username="alice", token="tok1")
    connections = list_registry_connections(db_session, user)
    assert len(connections) == 1
    assert connections[0].username == "alice"

    connect_registry(db_session, user, registry="dockerhub", username="alice2", token="tok2")
    connections = list_registry_connections(db_session, user)
    assert len(connections) == 1  # upserted, not duplicated
    assert connections[0].username == "alice2"


def test_revoke_registry_connection(db_session, user):
    connect_registry(db_session, user, registry="ghcr", username="bob", token="tok")
    assert revoke_registry_connection(db_session, user, "ghcr") is True
    assert list_registry_connections(db_session, user) == []
    assert revoke_registry_connection(db_session, user, "ghcr") is False


# ---------------------------------------------------------------------------
# Routes — DB + publisher both overridden
# ---------------------------------------------------------------------------
from src.sdlc.api import dependencies  # noqa: E402
from src.sdlc.api.dependencies import get_docker_publisher  # noqa: E402
from src.sdlc.api.main import app  # noqa: E402
from src.sdlc.AUTH.deps import SESSION_COOKIE, SessionService  # noqa: E402
from src.sdlc.INFRA.db import get_db  # noqa: E402
from src.sdlc.utils import constants as C  # noqa: E402

_route_engine = create_engine(
    "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
Base.metadata.create_all(_route_engine)
_RouteSession = sessionmaker(bind=_route_engine, autoflush=False, expire_on_commit=False)


def _override_get_db():
    db = _RouteSession()
    try:
        yield db
    finally:
        db.close()


class _FakePublisher:
    def __init__(self, *, ok=True, error="simulated failure"):
        self.calls: list[dict] = []
        self._ok = ok
        self._error = error

    def publish(self, **kwargs):
        self.calls.append(kwargs)
        if not self._ok:
            raise DockerPublishError(self._error)
        return {"ok": True, "image": "alice/proj:latest", "smoke_test_passed": True}


_fake_publisher = _FakePublisher()


@pytest.fixture(autouse=True, scope="module")
def _use_isolated_overrides():
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_docker_publisher] = lambda: _fake_publisher
    dependencies._executor = None
    yield
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_docker_publisher, None)


def _authed_client(sub: str = "docker-route-user") -> TestClient:
    db = _RouteSession()
    session = SessionService(db).create_session(
        SessionService(db).upsert_user(sub=sub, email=f"{sub}@test.com", name="Docker Tester", picture=None),
        ttl_seconds=3600,
    )
    db.close()
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, session.id)
    return c


client = _authed_client()


def _run_to_code_review(c: TestClient) -> str:
    task_id = c.post("/api/v1/workflow/start", json={"project_name": "DockerCheck"}).json()["task_id"]
    c.post(f"/api/v1/workflow/{task_id}/requirements", json={"requirements": ["r"]})
    for review_type in (C.REVIEW_USER_STORIES, C.REVIEW_DESIGN_DOCUMENTS):
        r = c.post(f"/api/v1/workflow/{task_id}/review", json={"review_type": review_type, "status": "approved"})
        assert r.status_code == 200, r.text
    return task_id


def test_docker_routes_require_auth():
    anon = TestClient(app)
    assert anon.get("/api/v1/integrations/docker/status").status_code == 401


def test_connect_status_revoke():
    r = client.post(
        "/api/v1/integrations/docker/connect",
        json={"registry": "dockerhub", "username": "alice", "token": "tok"},
    )
    assert r.status_code == 200
    assert r.json() == {"registry": "dockerhub", "username": "alice"}

    r = client.get("/api/v1/integrations/docker/status")
    assert any(c["registry"] == "dockerhub" for c in r.json())

    r = client.delete("/api/v1/integrations/docker/dockerhub")
    assert r.status_code == 204
    assert client.get("/api/v1/integrations/docker/status").json() == []


def test_connect_rejects_unknown_registry():
    r = client.post(
        "/api/v1/integrations/docker/connect",
        json={"registry": "quay", "username": "alice", "token": "tok"},
    )
    assert r.status_code == 400


def test_publish_requires_connected_registry():
    task_id = _run_to_code_review(client)
    r = client.post(f"/api/v1/integrations/docker/publish/{task_id}", json={"registry": "ghcr"})
    assert r.status_code == 400
    assert "No connected" in r.json()["detail"]


def test_publish_requires_generated_code():
    client.post(
        "/api/v1/integrations/docker/connect",
        json={"registry": "dockerhub", "username": "alice", "token": "tok"},
    )
    task_id = client.post("/api/v1/workflow/start", json={"project_name": "NoCode"}).json()["task_id"]
    r = client.post(f"/api/v1/integrations/docker/publish/{task_id}", json={"registry": "dockerhub"})
    assert r.status_code == 400
    assert "no generated code" in r.json()["detail"]


def test_publish_success_calls_publisher_and_returns_image():
    task_id = _run_to_code_review(client)
    r = client.post(f"/api/v1/integrations/docker/publish/{task_id}", json={"registry": "dockerhub"})
    assert r.status_code == 200
    body = r.json()
    assert body == {"ok": True, "image": "alice/proj:latest", "smoke_test_passed": True, "error": None}

    call = _fake_publisher.calls[-1]
    assert call["task_id"] == task_id
    assert "main.py" in call["files"]


def test_publish_failure_returns_ok_false_without_500():
    failing = _FakePublisher(ok=False, error="registry unreachable")
    app.dependency_overrides[get_docker_publisher] = lambda: failing
    try:
        task_id = _run_to_code_review(client)
        r = client.post(f"/api/v1/integrations/docker/publish/{task_id}", json={"registry": "dockerhub"})
        assert r.status_code == 200
        assert r.json() == {"ok": False, "image": None, "smoke_test_passed": None, "error": "registry unreachable"}
    finally:
        app.dependency_overrides[get_docker_publisher] = lambda: _fake_publisher


def test_publish_requires_owned_task():
    task_id = _run_to_code_review(client)
    other = _authed_client(sub="docker-other-user")
    other.post(
        "/api/v1/integrations/docker/connect",
        json={"registry": "dockerhub", "username": "eve", "token": "tok"},
    )
    r = other.post(f"/api/v1/integrations/docker/publish/{task_id}", json={"registry": "dockerhub"})
    assert r.status_code == 403
