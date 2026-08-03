"""Common interface implemented by both the real and mock sandbox runners."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from src.sdlc.sandbox.images import PYTHON_IMAGE
from src.sdlc.sandbox.results import DEFAULT_LIMITS, ResourceLimits, SandboxResult


class SandboxUnavailableError(RuntimeError):
    """Raised when the sandbox backend cannot execute the request at all.

    Per docs/SANDBOX.md §7, this must propagate as an explicit operational
    error rather than being swallowed into a silent LLM-simulated fallback.
    """


class SandboxRunner(Protocol):
    async def run(
        self,
        task_id: str,
        cmd: list[str],
        checkout: Path,
        *,
        image: str = PYTHON_IMAGE,
        limits: ResourceLimits = DEFAULT_LIMITS,
    ) -> SandboxResult: ...
