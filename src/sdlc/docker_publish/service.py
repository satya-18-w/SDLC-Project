"""Registry connection storage + real build/push/smoke-test orchestration
(docs/BLUEPRINT_V3.md §7.3). Mirrors `sandbox/docker_sandbox.py::Sandbox`'s
lazy-client pattern, but builds a full deploy image from a completed run's
generated code rather than executing inside a locked-down sandbox.
"""
from __future__ import annotations

import re
import tempfile
import time
from pathlib import Path

from loguru import logger
from sqlalchemy.orm import Session

from src.sdlc.docker_publish.dockerfile_gen import generate_dockerfile
from src.sdlc.INFRA.encryption import get_encryptor
from src.sdlc.INFRA.models import DockerRegistryConnection, User

# `None` host means "omit registry=... " when calling the Docker SDK, which
# defaults to Docker Hub; GHCR needs the host passed explicitly for both
# login and the image repository prefix.
REGISTRY_HOSTS: dict[str, str | None] = {
    "dockerhub": None,
    "ghcr": "ghcr.io",
}


class DockerPublishError(RuntimeError):
    """Raised for any build/push/registry failure — surfaced as an explicit
    operational error rather than a silent fallback (docs/SANDBOX.md §7's
    posture, mirrored here since this is also a real external side effect)."""


def _slug(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower() or "project"


def connect_registry(
    db: Session, user: User, *, registry: str, username: str, token: str
) -> DockerRegistryConnection:
    if registry not in REGISTRY_HOSTS:
        raise ValueError(f"Unknown registry: {registry!r}")
    encrypted = get_encryptor().encrypt(token)
    connection = (
        db.query(DockerRegistryConnection).filter_by(owner_id=user.id, registry=registry).one_or_none()
    )
    if connection is None:
        connection = DockerRegistryConnection(
            owner_id=user.id, registry=registry, username=username, token=encrypted
        )
        db.add(connection)
    else:
        connection.username = username
        connection.token = encrypted
    db.commit()
    db.refresh(connection)
    return connection


def list_registry_connections(db: Session, user: User) -> list[DockerRegistryConnection]:
    return (
        db.query(DockerRegistryConnection)
        .filter_by(owner_id=user.id)
        .order_by(DockerRegistryConnection.created_at.desc())
        .all()
    )


def get_registry_connection(db: Session, user: User, registry: str) -> DockerRegistryConnection | None:
    return db.query(DockerRegistryConnection).filter_by(owner_id=user.id, registry=registry).one_or_none()


def revoke_registry_connection(db: Session, user: User, registry: str) -> bool:
    connection = get_registry_connection(db, user, registry)
    if connection is None:
        return False
    db.delete(connection)
    db.commit()
    return True


class DockerPublisher:
    """Builds and pushes a real container image for a completed run."""

    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import docker

            client = docker.from_env()
            client.ping()
        except Exception as e:  # noqa: BLE001 - docker.errors.DockerException or ImportError
            raise DockerPublishError(f"Docker daemon is not available: {e}") from e
        self._client = client
        return client

    def publish(
        self,
        *,
        task_id: str,
        project_name: str,
        files: dict[str, str],
        connection: DockerRegistryConnection,
        tag: str = "latest",
    ) -> dict:
        from docker.errors import DockerException

        client = self._get_client()
        token = get_encryptor().decrypt(connection.token)
        host = REGISTRY_HOSTS[connection.registry]
        repo = f"{host + '/' if host else ''}{connection.username}/{_slug(project_name)}"
        image_tag = f"{repo}:{tag}"

        try:
            dockerfile = generate_dockerfile(files)
        except ValueError as e:
            raise DockerPublishError(str(e)) from e

        logger.info(f"[docker-publish:{task_id}] building {image_tag}")
        with tempfile.TemporaryDirectory(prefix="sdlc-docker-") as tmp:
            build_dir = Path(tmp)
            for name, content in files.items():
                path = build_dir / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content or "", encoding="utf-8")
            (build_dir / "Dockerfile").write_text(dockerfile, encoding="utf-8")

            try:
                client.images.build(path=str(build_dir), tag=image_tag, rm=True)
            except DockerException as e:
                raise DockerPublishError(f"Image build failed: {e}") from e

        login_kwargs = {"username": connection.username, "password": token}
        if host:
            login_kwargs["registry"] = host
        try:
            client.login(**login_kwargs)
        except DockerException as e:
            raise DockerPublishError(f"Registry login failed: {e}") from e

        try:
            for entry in client.images.push(repo, tag=tag, stream=True, decode=True):
                if "error" in entry:
                    raise DockerPublishError(f"Registry push failed: {entry['error']}")
        except DockerException as e:
            raise DockerPublishError(f"Registry push failed: {e}") from e

        smoke_test_passed = self._smoke_test(client, image_tag, task_id)
        logger.info(f"[docker-publish:{task_id}] published {image_tag} (smoke test: {smoke_test_passed})")
        return {"ok": True, "image": image_tag, "smoke_test_passed": smoke_test_passed}

    def _smoke_test(self, client, image_tag: str, task_id: str) -> bool:
        """Best-effort: the container starts and doesn't crash immediately.
        Runs with no network and dropped capabilities (docs/SANDBOX.md's
        isolation posture) since this executes a stranger's generated
        Dockerfile for real, not just builds it."""
        from docker.errors import DockerException

        container = None
        try:
            container = client.containers.run(
                image_tag,
                detach=True,
                network_mode="none",
                mem_limit="256m",
                cap_drop=["ALL"],
                security_opt=["no-new-privileges"],
            )
            time.sleep(2)
            container.reload()
            return container.status == "running"
        except DockerException as e:
            logger.warning(f"[docker-publish:{task_id}] smoke test failed to start: {e}")
            return False
        finally:
            if container is not None:
                try:
                    container.remove(force=True)
                except DockerException:
                    pass
