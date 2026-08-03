"""Tests for the MCP client/allowlist, GitHubPublishAgent, and the
CodingNode's GitHub-publish branching — exercised directly against
`FakeGitHubToolCaller` rather than through `dependencies.py`'s global
singletons (see `tests/conftest.py` note on collection-order pitfalls).
"""
from __future__ import annotations

import pytest

from src.sdlc.LLMS.mock_llm import MockLLM
from src.sdlc.mcp.client import ToolResult
from src.sdlc.mcp.fake import FakeGitHubToolCaller
from src.sdlc.mcp.github_agent import GitHubPublishAgent
from src.sdlc.NODES.coding_node import CodingNode


@pytest.mark.asyncio
async def test_mcp_client_rejects_unknown_server():
    from src.sdlc.mcp.client import MCPClient

    result = await MCPClient().call_tool("bogus", "list_repositories", {})
    assert result.ok is False
    assert "Unknown MCP server" in result.error


@pytest.mark.asyncio
async def test_mcp_client_rejects_disallowed_tool():
    from src.sdlc.mcp.client import MCPClient

    result = await MCPClient().call_tool("github", "delete_repository", {})
    assert result.ok is False
    assert "not allowed" in result.error


@pytest.mark.asyncio
async def test_fake_transport_lists_repositories():
    caller = FakeGitHubToolCaller()
    result = await caller.call_tool("github", "list_repositories", {})
    assert result.ok is True
    assert any(r["full_name"] == "acme/widgets" for r in result.data)


@pytest.mark.asyncio
async def test_github_publish_agent_full_flow():
    caller = FakeGitHubToolCaller()
    agent = GitHubPublishAgent(caller)
    result = await agent.publish(
        task_id="user123:sdlc-abcdef",
        project_name="Shop",
        repo="acme/widgets",
        files={"main.py": "print('hi')"},
        summary_sections={"User Stories": "story text", "Test Cases": ""},
        github_token="fake-token",
    )
    assert result["ok"] is True
    assert result["branch"] == "sdlc-abcdef"
    assert result["pr_url"] == "https://github.com/acme/widgets/pull/1"

    pr = caller.pull_requests[0]
    assert "User Stories" in pr["body"]
    assert "Test Cases" not in pr["body"]  # empty sections are omitted
    assert pr["draft"] is True


@pytest.mark.asyncio
async def test_github_publish_agent_reports_repo_not_found():
    caller = FakeGitHubToolCaller()
    agent = GitHubPublishAgent(caller)
    result = await agent.publish(
        task_id="user123:sdlc-abcdef",
        project_name="Shop",
        repo="nope/does-not-exist",
        files={},
        summary_sections={},
        github_token="fake-token",
    )
    assert result["ok"] is False
    assert "not found" in result["error"]


def test_split_code_files_with_markers():
    code = "# FILE: main.py\nprint(1)\n# FILE: models.py\nclass X: pass\n"
    files = CodingNode._split_code_files(code)
    assert files == {"main.py": "print(1)", "models.py": "class X: pass"}


def test_split_code_files_without_markers_falls_back_to_single_file():
    files = CodingNode._split_code_files("print('no markers here')")
    assert files == {"main.py": "print('no markers here')"}


def test_deployment_publishes_to_github_when_connected():
    node = CodingNode(
        MockLLM(),
        github_tool_caller=FakeGitHubToolCaller(),
        github_token_resolver=lambda owner_sub: "fake-token",
    )
    state = {
        "owner_sub": "user123",
        "project_name": "Shop",
        "github_repo": "acme/widgets",
        "code_generated": "# FILE: main.py\nprint(1)\n",
    }
    result = node.deployment(state)
    assert result["deployment_status"] == "success"
    assert result["github_pr_url"] == "https://github.com/acme/widgets/pull/1"


def test_deployment_falls_back_to_simulation_without_github_connection():
    node = CodingNode(MockLLM())  # no tool_caller/resolver configured
    state = {
        "owner_sub": "user123",
        "project_name": "Shop",
        "github_repo": "acme/widgets",  # repo set, but nothing to publish with
        "code_generated": "print(1)",
    }
    result = node.deployment(state)
    assert result.get("github_pr_url") is None
    assert result["deployment_status"] in ("success", "failed")  # MockLLM-driven simulation


def test_deployment_reports_failure_when_publish_fails():
    node = CodingNode(
        MockLLM(),
        github_tool_caller=FakeGitHubToolCaller(),
        github_token_resolver=lambda owner_sub: "fake-token",
    )
    state = {
        "owner_sub": "user123",
        "project_name": "Shop",
        "github_repo": "nope/does-not-exist",
        "code_generated": "print(1)",
    }
    result = node.deployment(state)
    assert result["deployment_status"] == "failed"
    assert "GitHub publish failed" in result["deployment_feedback"]
