"""Shared test fixtures."""
import pytest

from src.sdlc.GRAPH.graph_builder import GraphBuilder
from src.sdlc.GRAPH.graph_executor import GraphExecutor
from src.sdlc.LLMS.mock_llm import MockLLM


@pytest.fixture
def executor() -> GraphExecutor:
    return GraphExecutor(GraphBuilder(MockLLM()).setup_graph())


@pytest.fixture
def run_to_review(executor):
    """Start a workflow and return a helper to advance through the review gates."""
    def _advance(task_id, review_type, status="approved", feedback="", owner_sub="test-user-sub"):
        return executor.submit_review(task_id, review_type, status, feedback, owner_sub=owner_sub)

    return _advance
