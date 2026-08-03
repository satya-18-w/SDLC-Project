"""FastAPI dependency providers."""
from __future__ import annotations

from typing import Optional

from loguru import logger

from src.sdlc.GRAPH.graph_builder import GraphBuilder
from src.sdlc.GRAPH.graph_executor import GraphExecutor
from src.sdlc.LLMS.llm_factory import build_llm
from src.sdlc.LLMS.mock_llm import MockLLM
from src.sdlc.api.config import Settings, get_settings

_executor: Optional[GraphExecutor] = None


def build_llm_from_settings(settings: Settings):
    if settings.mock_llm:
        logger.warning("Using MOCK LLM - responses are not real.")
        return MockLLM()
    return build_llm(
        provider=settings.llm_provider,
        model=settings.llm_model,
        api_key=settings.llm_api_key,
    )


def build_executor(settings: Settings) -> GraphExecutor:
    llm = build_llm_from_settings(settings)
    builder = GraphBuilder(llm)
    graph = builder.setup_graph()
    return GraphExecutor(graph)


def get_executor() -> GraphExecutor:
    """Provide a process-wide singleton graph executor."""
    global _executor
    if _executor is None:
        settings = get_settings()
        _executor = build_executor(settings)
    return _executor