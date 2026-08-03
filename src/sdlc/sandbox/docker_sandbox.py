"""Real Docker-isolated execution service (docs/SANDBOX.md §2-3).

This is the *only* code path that talks to the Docker daemon; nodes call
`Sandbox.run(...)` and never invoke `docker` directly. Container contract per
the docs: no network, read-only root + `:ro` checkout mount, tmpfs `/tmp`,
dropped capabilities, bounded CPU/memory, hard timeout.
"""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

from loguru import logger

from src.sdlc.sandbox.base import SandboxUnavailableError
from src.sdlc.sandbox.images import PYTHON_IMAGE
from src.sdlc.sandbox.results import DEFAULT_LIMITS, ResourceLimits, SandboxResult, truncate


def docker_daemon_available() -> bool:
    """Best-effort synchronous check, for `pytest.mark.skipif` in tests."""
    try:
        import docker

        docker.from_env().ping()
        return True
    except Exception:  # noqa: BLE001 - any failure means "not available"
        return False


class Sandbox:
    """Runs a command inside a locked-down, disposable Docker container."""

    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import docker
            from docker.errors import DockerException

            client = docker.from_env()
            client.ping()
        except Exception as e:  # noqa: BLE001 - docker.errors.DockerException or ImportError
            raise SandboxUnavailableError(f"Docker daemon is not available: {e}") from e
        self._client = client
        return client

    async def run(
        self,
        task_id: str,
        cmd: list[str],
        checkout: Path,
        *,
        image: str = PYTHON_IMAGE,
        limits: ResourceLimits = DEFAULT_LIMITS,
    ) -> SandboxResult:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._run_sync, task_id, cmd, checkout, image, limits)

    def _run_sync(
        self, task_id: str, cmd: list[str], checkout: Path, image: str, limits: ResourceLimits
    ) -> SandboxResult:
        from docker.errors import DockerException, ImageNotFound

        client = self._get_client()
        logger.info(f"[sandbox:{task_id}] running {cmd!r} (image={image})")

        start = time.monotonic()
        container = None
        try:
            container = client.containers.run(
                image,
                cmd,
                detach=True,
                mem_limit=limits.memory,
                nano_cpus=int(limits.cpus * 1_000_000_000),
                network_mode="none",
                read_only=True,
                tmpfs={"/tmp": "size=64m"},
                cap_drop=["ALL"],
                security_opt=["no-new-privileges"],
                user="nobody",
                volumes={str(checkout.resolve()): {"bind": "/workspace", "mode": "ro"}},
                working_dir="/workspace",
            )
        except ImageNotFound as e:
            raise SandboxUnavailableError(
                f"Sandbox image {image!r} not found; build it first "
                "(see src/sdlc/sandbox/images.py)."
            ) from e
        except DockerException as e:
            raise SandboxUnavailableError(f"Failed to start sandbox container: {e}") from e

        timed_out = False
        try:
            wait_result = container.wait(timeout=limits.timeout_s)
            exit_code = wait_result.get("StatusCode", -1)
        except Exception:  # noqa: BLE001 - requests.exceptions.ReadTimeout on timeout
            timed_out = True
            exit_code = -1
            try:
                container.kill()
            except DockerException:
                pass

        try:
            stdout = container.logs(stdout=True, stderr=False).decode("utf-8", errors="replace")
            stderr = container.logs(stdout=False, stderr=True).decode("utf-8", errors="replace")
        finally:
            try:
                container.remove(force=True)
            except DockerException:
                pass

        if timed_out:
            stderr = (stderr + "\nSandbox execution timed out").strip()

        return SandboxResult(
            exit_code=exit_code,
            stdout=truncate(stdout),
            stderr=truncate(stderr),
            duration_s=time.monotonic() - start,
            timed_out=timed_out,
        )
