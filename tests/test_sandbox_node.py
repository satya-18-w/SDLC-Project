"""Tests for CodingNode's QA/security-review wiring to the sandbox (Phase 3).

Uses `LocalSubprocessSandbox` (the `MOCK_SANDBOX=1` transport) so these run
without Docker, exactly like `tests/test_github_mcp.py` uses
`FakeGitHubToolCaller` instead of a real MCP subprocess.
"""
from __future__ import annotations

from src.sdlc.LLMS.mock_llm import MockLLM
from src.sdlc.sandbox.base import SandboxUnavailableError
from src.sdlc.sandbox.local_sandbox import LocalSubprocessSandbox
from src.sdlc.NODES.coding_node import CodingNode

CODE_WITH_ONE_FAILING_TEST = {
    "code": "# FILE: main.py\ndef add(a, b):\n    return a + b\n",
    "tests": (
        "from main import add\n\n"
        "def test_add_ok():\n    assert add(1, 2) == 3\n\n"
        "def test_add_wrong():\n    assert add(1, 2) == 4\n"
    ),
}

CODE_WITH_SECURITY_ISSUES = (
    "# FILE: main.py\n"
    "import subprocess\n\n"
    "PASSWORD = 'hunter2'\n\n"
    "def run(cmd):\n"
    "    return subprocess.call(cmd, shell=True)\n"
)


class _RaisingSandbox:
    async def run(self, *args, **kwargs):
        raise SandboxUnavailableError("docker daemon unreachable")


def _base_state(**overrides) -> dict:
    state = {
        "owner_sub": "user123",
        "project_name": "Widgets",
    }
    state.update(overrides)
    return state


# ---------------------------------------------------------------------------
# qa_testing
# ---------------------------------------------------------------------------
def test_qa_testing_runs_real_pytest_and_reports_per_case_results():
    node = CodingNode(MockLLM(), sandbox=LocalSubprocessSandbox())
    state = _base_state(
        code_generated=CODE_WITH_ONE_FAILING_TEST["code"],
        test_cases=CODE_WITH_ONE_FAILING_TEST["tests"],
    )
    result = node.qa_testing(state)

    assert result["qa_testing_sandbox_used"] is True
    results = result["qa_testing_results"]
    by_name = {r["name"]: r["passed"] for r in results}
    assert by_name.get("test_generated::test_add_ok") is True
    assert by_name.get("test_generated::test_add_wrong") is False
    assert result["qa_testing_comments"]  # LLM summary still produced


def test_qa_testing_falls_back_to_simulation_without_sandbox():
    node = CodingNode(MockLLM())  # no sandbox configured
    state = _base_state(
        code_generated=CODE_WITH_ONE_FAILING_TEST["code"],
        test_cases=CODE_WITH_ONE_FAILING_TEST["tests"],
    )
    result = node.qa_testing(state)

    assert result["qa_testing_sandbox_used"] is False
    assert "qa_testing_results" not in result


def test_qa_testing_falls_back_when_sandbox_unavailable():
    node = CodingNode(MockLLM(), sandbox=_RaisingSandbox())
    state = _base_state(
        code_generated=CODE_WITH_ONE_FAILING_TEST["code"],
        test_cases=CODE_WITH_ONE_FAILING_TEST["tests"],
    )
    result = node.qa_testing(state)

    assert result["qa_testing_sandbox_used"] is False


# ---------------------------------------------------------------------------
# security_review_recommendations
# ---------------------------------------------------------------------------
def test_security_review_runs_real_bandit_scan_and_finds_issues():
    node = CodingNode(MockLLM(), sandbox=LocalSubprocessSandbox())
    state = _base_state(code_generated=CODE_WITH_SECURITY_ISSUES)
    result = node.security_review_recommendations(state)

    assert result["security_scan_sandbox_used"] is True
    findings = result["security_scan_results"]
    assert len(findings) > 0
    test_ids = {f["test_id"] for f in findings}
    assert test_ids  # bandit found at least one real issue (e.g. B602/B105)
    assert result["security_recommendations"]  # LLM write-up still produced


def test_security_review_falls_back_to_simulation_without_sandbox():
    node = CodingNode(MockLLM())  # no sandbox configured
    state = _base_state(code_generated=CODE_WITH_SECURITY_ISSUES)
    result = node.security_review_recommendations(state)

    assert result["security_scan_sandbox_used"] is False
    assert "security_scan_results" not in result


def test_security_review_falls_back_when_sandbox_unavailable():
    node = CodingNode(MockLLM(), sandbox=_RaisingSandbox())
    state = _base_state(code_generated=CODE_WITH_SECURITY_ISSUES)
    result = node.security_review_recommendations(state)

    assert result["security_scan_sandbox_used"] is False
