"""FastAPI dependency providers."""
from __future__ import annotations

from typing import Optional

from loguru import logger

from src.sdlc.GRAPH.graph_builder import GraphBuilder
from src.sdlc.GRAPH.graph_executor import GraphExecutor
from src.sdlc.LLMS.llm_factory import build_llm
from src.sdlc.LLMS.mock_llm import MockLLM
from src.sdlc.api.config import Settings, get_settings
from src.sdlc.mcp.client import MCPClient, ToolCaller
from src.sdlc.mcp.connection import resolve_github_token
from src.sdlc.mcp.fake import FakeGitHubToolCaller

_executor: Optional[GraphExecutor] = None
_github_tool_caller: Optional[ToolCaller] = None


def build_llm_from_settings(settings: Settings):
    if settings.mock_llm:
        logger.warning("Using MOCK LLM - responses are not real.")
        return MockLLM()
    return build_llm(
        provider=settings.llm_provider,
        model=settings.llm_model,
        api_key=settings.llm_api_key,
    )


def build_github_tool_caller(settings: Settings) -> ToolCaller:
    if settings.mock_github_mcp:
        logger.warning("Using MOCK GitHub MCP transport - no real GitHub calls will be made.")
        return FakeGitHubToolCaller()
    return MCPClient()


def get_github_tool_caller() -> ToolCaller:
    """Provide a process-wide singleton GitHub MCP tool caller (real or fake
    per `MOCK_GITHUB_MCP`), shared between the integration routes and the
    codegen/deployment nodes so a mock-mode run sees a consistent fake repo."""
    global _github_tool_caller
    if _github_tool_caller is None:
        _github_tool_caller = build_github_tool_caller(get_settings())
    return _github_tool_caller


def build_executor(settings: Settings) -> GraphExecutor:
    llm = build_llm_from_settings(settings)
    builder = GraphBuilder(
        llm,
        github_tool_caller=get_github_tool_caller(),
        github_token_resolver=resolve_github_token,
    )
    graph = builder.setup_graph()
    return GraphExecutor(graph)


def get_executor() -> GraphExecutor:
    """Provide a process-wide singleton graph executor."""
    global _executor
    if _executor is None:
        settings = get_settings()
        _executor = build_executor(settings)
    return _executor