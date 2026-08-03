"""Tests for the sandbox module (docs/SANDBOX.md).

Real-Docker tests are skipped when no daemon is reachable (Phase 3's own DoD:
"sandbox.run unit-tested (skipped if daemon unavailable)") - true in this WSL
dev environment, which has no Docker Desktop integration. `LocalSubprocessSandbox`
(the `MOCK_SANDBOX=1` dev transport) needs no Docker and is always exercised.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.sdlc.sandbox.base import SandboxUnavailableError
from src.sdlc.sandbox.docker_sandbox import Sandbox, docker_daemon_available
from src.sdlc.sandbox.local_sandbox import LocalSubprocessSandbox
from src.sdlc.sandbox.results import ResourceLimits, parse_junit_xml, truncate

# ---------------------------------------------------------------------------
# results.py — pure parsing helpers
# ---------------------------------------------------------------------------
JUNIT_MIXED = """<?xml version="1.0"?>
<testsuites>
  <testsuite name="pytest" tests="3" failures="1" errors="0">
    <testcase classname="test_generated" name="test_ok" time="0.001" />
    <testcase classname="test_generated" name="test_bad" time="0.001">
      <failure message="assert 1 == 2">AssertionError</failure>
    </testcase>
    <testcase classname="test_generated" name="test_skip" time="0.0">
      <skipped message="not applicable" />
    </testcase>
  </testsuite>
</testsuites>
"""


def test_parse_junit_xml_extracts_pass_fail_skip():
    cases = parse_junit_xml(JUNIT_MIXED)
    by_name = {c.name: c for c in cases}
    assert by_name["test_generated::test_ok"].passed is True
    assert by_name["test_generated::test_bad"].passed is False
    assert "assert 1 == 2" in by_name["test_generated::test_bad"].message
    assert by_name["test_generated::test_skip"].passed is False


def test_parse_junit_xml_handles_empty_and_malformed():
    assert parse_junit_xml("") == []
    assert parse_junit_xml("not xml") == []


def test_truncate_leaves_short_text_untouched():
    assert truncate("hello") == "hello"


def test_truncate_caps_long_text():
    text = "x" * 100
    result = truncate(text, limit=10)
    assert len(result.encode("utf-8")) <= 10 + len("\n... [truncated]")
    assert result.endswith("[truncated]")


# ---------------------------------------------------------------------------
# LocalSubprocessSandbox — the always-available mock transport
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_local_sandbox_runs_a_real_command(tmp_path: Path):
    sandbox = LocalSubprocessSandbox()
    result = await sandbox.run("task-1", ["python3", "-c", "print('hello-sandbox')"], tmp_path)
    assert result.exit_code == 0
    assert "hello-sandbox" in result.stdout


@pytest.mark.asyncio
async def test_local_sandbox_reports_nonzero_exit_code(tmp_path: Path):
    sandbox = LocalSubprocessSandbox()
    result = await sandbox.run("task-2", ["python3", "-c", "import sys; sys.exit(3)"], tmp_path)
    assert result.exit_code == 3


@pytest.mark.asyncio
async def test_local_sandbox_times_out(tmp_path: Path):
    sandbox = LocalSubprocessSandbox()
    result = await sandbox.run(
        "task-3",
        ["python3", "-c", "import time; time.sleep(5)"],
        tmp_path,
        limits=ResourceLimits(timeout_s=1),
    )
    assert result.timed_out is True
    assert result.exit_code != 0


@pytest.mark.asyncio
async def test_local_sandbox_runs_pytest_against_a_checkout(tmp_path: Path):
    (tmp_path / "test_sample.py").write_text(
        "def test_pass():\n    assert True\n\n\ndef test_fail():\n    assert False\n"
    )
    sandbox = LocalSubprocessSandbox()
    result = await sandbox.run(
        "task-4",
        [
            "sh", "-c",
            "python3 -m pytest -q --junitxml=/tmp/report.xml; ec=$?; "
            "printf '\\n---JUNIT-XML---\\n'; cat /tmp/report.xml; exit $ec",
        ],
        tmp_path,
    )
    assert result.exit_code != 0  # one failing test

    _, _, xml_part = result.stdout.partition("---JUNIT-XML---")
    cases = parse_junit_xml(xml_part)
    passed = {c.name: c.passed for c in cases}
    assert passed.get("test_sample::test_pass") is True
    assert passed.get("test_sample::test_fail") is False


# ---------------------------------------------------------------------------
# Real Docker sandbox — skipped entirely when no daemon is reachable
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not docker_daemon_available(), reason="Docker daemon not available")
@pytest.mark.asyncio
async def test_docker_sandbox_runs_hello_world(tmp_path: Path):
    sandbox = Sandbox()
    result = await sandbox.run("task-docker", ["echo", "hello"], tmp_path, image="python:3.12-slim")
    assert result.exit_code == 0
    assert "hello" in result.stdout


def test_docker_sandbox_raises_when_daemon_unreachable(monkeypatch):
    sandbox = Sandbox()
    monkeypatch.setattr(
        sandbox, "_get_client", lambda: (_ for _ in ()).throw(SandboxUnavailableError("no docker socket"))
    )
    with pytest.raises(SandboxUnavailableError):
        sandbox._run_sync("task-x", ["echo", "hi"], Path("."), "python:3.12-slim", ResourceLimits())
