"""Tests that real OpenTelemetry spans get created for graph/sandbox/MCP
calls (docs/SECURITY.md §8), not just that the instrumentation code runs
without crashing.

`main.py` already called `trace.set_tracer_provider(...)` once at import
time (app-creation), with zero span processors by default (a genuine no-op -
see `observability/tracing.py`). `TracerProvider.add_span_processor` can be
called repeatedly to *add* more processors to that same global provider, so
this attaches an in-memory exporter to capture spans for assertions without
needing to (and being unable to, since it's one-shot) replace the provider.
"""
from __future__ import annotations

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

# Importing main triggers create_app() -> setup_tracing(), which sets the
# process-global TracerProvider exactly once.
import src.sdlc.api.main  # noqa: F401,E402

from src.sdlc.LLMS.mock_llm import MockLLM  # noqa: E402
from src.sdlc.mcp.fake import FakeGitHubToolCaller  # noqa: E402
from src.sdlc.NODES.coding_node import CodingNode  # noqa: E402
from src.sdlc.sandbox.local_sandbox import LocalSubprocessSandbox  # noqa: E402

_exporter = InMemorySpanExporter()
trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(_exporter))


@pytest.fixture(autouse=True)
def _clear_spans():
    _exporter.clear()
    yield


def _span_names() -> list[str]:
    return [s.name for s in _exporter.get_finished_spans()]


def test_graph_start_workflow_emits_a_span(executor):
    executor.start_workflow("Traced", [], owner_sub="trace-test-sub")
    assert "graph.start_workflow" in _span_names()


def test_graph_advance_emits_a_span(executor):
    from src.sdlc.utils import constants as C

    tid = executor.start_workflow("Traced2", [], owner_sub="trace-test-sub")["task_id"]
    executor.submit_requirements(tid, ["r"], owner_sub="trace-test-sub")
    _exporter.clear()
    executor.submit_review(tid, C.REVIEW_USER_STORIES, C.APPROVED, owner_sub="trace-test-sub")
    assert "graph.advance" in _span_names()


@pytest.mark.asyncio
async def test_fake_mcp_call_emits_a_span():
    caller = FakeGitHubToolCaller()
    await caller.call_tool("github", "list_repositories", {})
    names = _span_names()
    assert "mcp.call_tool" in names
    span = next(s for s in _exporter.get_finished_spans() if s.name == "mcp.call_tool")
    assert span.attributes["mcp.server"] == "github"
    assert span.attributes["mcp.tool"] == "list_repositories"


def test_sandbox_run_emits_a_span():
    node = CodingNode(MockLLM(), sandbox=LocalSubprocessSandbox())
    state = {"owner_sub": "trace-test-sub", "project_name": "Traced3"}
    node.security_review_recommendations({**state, "code_generated": "print(1)\n"})
    span_names = _span_names()
    assert "sandbox.run" in span_names
    span = next(s for s in _exporter.get_finished_spans() if s.name == "sandbox.run")
    assert span.attributes["sandbox_backend"] == "LocalSubprocessSandbox"
