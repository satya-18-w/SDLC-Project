"""Tests for long-term memory: embeddings, fact write/retrieve, and node
wiring (docs/MEMORY.md).

Uses an isolated in-memory SQLite `sessionmaker` (same pattern as
`tests/test_github_routes.py`) rather than the process-global
`get_sessionmaker()`, so these tests don't collide with other test files'
`DATABASE_URL`/engine state (see the pytest collection-order gotcha noted in
`tests/test_auth.py`).
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.sdlc.INFRA.db import Base
from src.sdlc.LLMS.mock_llm import MockLLM
from src.sdlc.memory.embeddings import MockEmbedder, cosine_similarity
from src.sdlc.memory.service import MemoryService
from src.sdlc.NODES.coding_node import CodingNode
from src.sdlc.NODES.design_document_node import DesignDocumentNode
from src.sdlc.STATE.state import DesignDocument


def _isolated_memory_service() -> MemoryService:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return MemoryService(session_factory, MockEmbedder())


class _RecordingLLM(MockLLM):
    """A MockLLM subclass that records every prompt it was invoked with."""

    prompts: list = []

    def invoke(self, prompt, *args, **kwargs):
        self.prompts.append(prompt)
        return super().invoke(prompt, *args, **kwargs)


# ---------------------------------------------------------------------------
# embeddings.py
# ---------------------------------------------------------------------------
def test_mock_embedder_is_deterministic():
    embedder = MockEmbedder()
    a = embedder.embed("hello world")
    b = embedder.embed("hello world")
    assert a == b


def test_mock_embedder_differs_for_different_text():
    embedder = MockEmbedder()
    a = embedder.embed("hello world")
    b = embedder.embed("goodbye moon")
    assert a != b


def test_cosine_similarity_identical_vectors_is_one():
    embedder = MockEmbedder()
    v = embedder.embed("some fact content")
    assert abs(cosine_similarity(v, v) - 1.0) < 1e-9


def test_cosine_similarity_handles_empty_vectors():
    assert cosine_similarity([], [1.0]) == 0.0
    assert cosine_similarity([1.0], []) == 0.0


# ---------------------------------------------------------------------------
# MemoryService — write + retrieve
# ---------------------------------------------------------------------------
def test_write_then_retrieve_returns_the_fact():
    memory = _isolated_memory_service()
    memory.write_fact(
        owner_sub="user1",
        project_name="Widgets",
        fact_type="decision",
        node="create_design_documents",
        content="Chose SQLAlchemy async over sync for DB access.",
    )
    result = memory.retrieve_context(
        owner_sub="user1", project_name="Widgets", query="database access approach"
    )
    assert "SQLAlchemy async" in result
    assert "[decision]" in result


def test_retrieve_returns_empty_when_no_facts_yet():
    memory = _isolated_memory_service()
    result = memory.retrieve_context(owner_sub="user1", project_name="Widgets", query="anything")
    assert result == ""


def test_retrieve_is_scoped_to_project_unless_cross_project():
    memory = _isolated_memory_service()
    memory.write_fact(
        owner_sub="user1", project_name="ProjectA", fact_type="lesson",
        node="qa_testing", content="Off-by-one error in pagination caused failures.",
    )
    same_project = memory.retrieve_context(
        owner_sub="user1", project_name="ProjectA", query="pagination bugs"
    )
    other_project = memory.retrieve_context(
        owner_sub="user1", project_name="ProjectB", query="pagination bugs"
    )
    cross_project = memory.retrieve_context(
        owner_sub="user1", project_name="ProjectB", query="pagination bugs", cross_project=True
    )
    assert "pagination" in same_project.lower() or "off-by-one" in same_project.lower()
    assert other_project == ""
    assert "off-by-one" in cross_project.lower()


def test_retrieve_filters_by_fact_type():
    memory = _isolated_memory_service()
    memory.write_fact(
        owner_sub="user1", project_name="Widgets", fact_type="warning",
        node="security_review_recommendations", content="SQL string interpolation flagged.",
    )
    memory.write_fact(
        owner_sub="user1", project_name="Widgets", fact_type="lesson",
        node="qa_testing", content="Timezone handling caused flaky tests.",
    )
    only_warnings = memory.retrieve_context(
        owner_sub="user1", project_name="Widgets", query="security", fact_types=["warning"]
    )
    assert "SQL string interpolation" in only_warnings
    assert "Timezone" not in only_warnings


def test_write_fact_ignores_empty_content():
    memory = _isolated_memory_service()
    memory.write_fact(
        owner_sub="user1", project_name="Widgets", fact_type="decision",
        node="create_design_documents", content="   ",
    )
    result = memory.retrieve_context(owner_sub="user1", project_name="Widgets", query="anything")
    assert result == ""


# ---------------------------------------------------------------------------
# Node wiring — context injected into prompts, facts written after generation
# ---------------------------------------------------------------------------
def test_design_document_node_injects_context_and_writes_fact():
    memory = _isolated_memory_service()
    memory.write_fact(
        owner_sub="user1", project_name="Widgets", fact_type="decision",
        node="create_design_documents", content="Use PostgreSQL as the primary datastore.",
    )
    llm = _RecordingLLM()
    llm.prompts = []
    node = DesignDocumentNode(llm, memory=memory)
    state = {
        "owner_sub": "user1",
        "project_name": "Widgets",
        "requirements": ["Users can browse products"],
        "user_stories": None,
        "design_documents_feedback": "",
    }
    node.create_design_documents(state)

    assert any("PostgreSQL as the primary datastore" in p for p in llm.prompts)

    # A new fact was written from this node's own output.
    result = memory.retrieve_context(
        owner_sub="user1", project_name="Widgets", query="functional design", fact_types=["decision"]
    )
    assert result != ""


def test_coding_node_generate_code_injects_context_and_writes_fact():
    memory = _isolated_memory_service()
    memory.write_fact(
        owner_sub="user1", project_name="Widgets", fact_type="convention",
        node="generate_code", content="Always use type hints and dataclasses for models.",
    )
    llm = _RecordingLLM()
    llm.prompts = []
    node = CodingNode(llm, memory=memory)
    state = {
        "owner_sub": "user1",
        "project_name": "Widgets",
        "requirements": ["Users can browse products"],
        "user_stories": None,
        "design_documents": DesignDocument(functional="Functional doc", technical="Technical doc"),
    }
    node.generate_code(state)

    assert any("type hints and dataclasses" in p for p in llm.prompts)


def test_security_review_injects_prior_warnings():
    memory = _isolated_memory_service()
    memory.write_fact(
        owner_sub="user1", project_name="Widgets", fact_type="warning",
        node="security_review_recommendations", content="Watch for hardcoded credentials.",
    )
    llm = _RecordingLLM()
    llm.prompts = []
    node = CodingNode(llm, memory=memory)  # no sandbox -> simulate path
    state = {
        "owner_sub": "user1",
        "project_name": "Widgets",
        "code_generated": "def run(): pass",
    }
    node.security_review_recommendations(state)

    assert any("hardcoded credentials" in p for p in llm.prompts)
