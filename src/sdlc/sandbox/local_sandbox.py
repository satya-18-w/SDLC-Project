"""Unsandboxed local execution — the `MOCK_SANDBOX=1` dev/test transport.

Mirrors the `FakeGitHubToolCaller` / `MockLLM` convention: an explicit,
clearly-labeled stand-in so the app stays runnable without external
infrastructure (here, a Docker daemon). It runs the command directly with the
host's Python interpreter instead of inside a container.

**Not a security boundary.** Generated code executed this way runs with the
same privileges as the server process. Use only for local development/demos
with trusted/self-generated code; production must use `Sandbox`
(docker_sandbox.py), which is what `MOCK_SANDBOX=false` (the default) selects.
"""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

from loguru import logger

from src.sdlc.sandbox.images import PYTHON_IMAGE
from src.sdlc.sandbox.results import DEFAULT_LIMITS, ResourceLimits, SandboxResult, truncate


class LocalSubprocessSandbox:
    """Runs `cmd` as a plain host subprocess with `cwd=checkout`."""

    async def run(
        self,
        task_id: str,
        cmd: list[str],
        checkout: Path,
        *,
        image: str = PYTHON_IMAGE,
        limits: ResourceLimits = DEFAULT_LIMITS,
    ) -> SandboxResult:
        logger.warning(
            f"[mock-sandbox:{task_id}] running {cmd!r} unsandboxed on the host "
            "(MOCK_SANDBOX=true) - do not use with untrusted code in production"
        )
        start = time.monotonic()
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(checkout),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as e:
            return SandboxResult(
                exit_code=-1,
                stdout="",
                stderr=f"Failed to launch command {cmd!r}: {e}",
                duration_s=time.monotonic() - start,
            )

        timed_out = False
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=limits.timeout_s)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            stdout, stderr = b"", b"Sandbox execution timed out"
            timed_out = True

        return SandboxResult(
            exit_code=proc.returncode if proc.returncode is not None else -1,
            stdout=truncate(stdout.decode("utf-8", errors="replace")),
            stderr=truncate(stderr.decode("utf-8", errors="replace")),
            duration_s=time.monotonic() - start,
            timed_out=timed_out,
        )
