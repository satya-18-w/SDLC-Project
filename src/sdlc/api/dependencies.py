"""FastAPI dependency providers."""
from __future__ import annotations

from typing import Optional

from loguru import logger

from src.sdlc.GRAPH.graph_builder import GraphBuilder
from src.sdlc.GRAPH.graph_executor import GraphExecutor
from src.sdlc.LLMS.llm_factory import build_llm
from src.sdlc.LLMS.mock_llm import MockLLM
from src.sdlc.api.config import Settings, get_settings
from src.sdlc.docker_publish.service import DockerPublisher
from src.sdlc.mcp.client import MCPClient, ToolCaller
from src.sdlc.mcp.connection import resolve_github_token
from src.sdlc.mcp.fake import FakeGitHubToolCaller
from src.sdlc.memory.embeddings import Embedder, GeminiEmbedder, MockEmbedder
from src.sdlc.memory.service import MemoryService
from src.sdlc.observability.cost import TrackedLLM
from src.sdlc.sandbox.base import SandboxRunner
from src.sdlc.sandbox.docker_sandbox import Sandbox
from src.sdlc.sandbox.local_sandbox import LocalSubprocessSandbox

_executor: Optional[GraphExecutor] = None
_github_tool_caller: Optional[ToolCaller] = None
_sandbox: Optional[SandboxRunner] = None
_memory_service: Optional[MemoryService] = None
_mcp_client: Optional[MCPClient] = None
_docker_publisher: Optional[DockerPublisher] = None


def build_llm_from_settings(settings: Settings):
    if settings.mock_llm:
        logger.warning("Using MOCK LLM - responses are not real.")
        llm = MockLLM()
    else:
        llm = build_llm(
            provider=settings.llm_provider,
            model=settings.llm_model,
            api_key=settings.llm_api_key,
        )
    return TrackedLLM(llm)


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


def get_mcp_client() -> MCPClient:
    """Provide a process-wide singleton real MCP client for the generic
    connector framework (docs/BLUEPRINT_V3.md §7.2) — Slack/Postgres/
    Filesystem etc. Unlike `get_github_tool_caller`, this has no fake/mock
    variant: there's no dedicated demo flow for user-configured servers, so
    a `test`/`call` against one always spawns the real `npx` subprocess."""
    global _mcp_client
    if _mcp_client is None:
        _mcp_client = MCPClient()
    return _mcp_client


def get_docker_publisher() -> DockerPublisher:
    """Provide a process-wide singleton Docker publisher (docs/BLUEPRINT_V3.md
    §7.3) — same lazy-client-singleton shape as `get_sandbox`, but for
    building/pushing a real deploy image rather than sandboxed execution."""
    global _docker_publisher
    if _docker_publisher is None:
        _docker_publisher = DockerPublisher()
    return _docker_publisher


def build_sandbox(settings: Settings) -> SandboxRunner:
    if settings.mock_sandbox:
        logger.warning("Using MOCK sandbox - code runs unsandboxed on the host, dev/demo only.")
        return LocalSubprocessSandbox()
    return Sandbox()


def get_sandbox() -> SandboxRunner:
    """Provide a process-wide singleton sandbox runner (real or mock per
    `MOCK_SANDBOX`), shared between codegen's QA/security nodes."""
    global _sandbox
    if _sandbox is None:
        _sandbox = build_sandbox(get_settings())
    return _sandbox


def build_embedder(settings: Settings) -> Embedder:
    if settings.mock_llm or not settings.google_api_key:
        logger.warning("Using MOCK embeddings - no real semantic similarity, dev/test only.")
        return MockEmbedder()
    return GeminiEmbedder(api_key=settings.google_api_key)


def build_memory_service(settings: Settings) -> MemoryService:
    from src.sdlc.INFRA.db import get_sessionmaker

    return MemoryService(get_sessionmaker(), build_embedder(settings))


def get_memory_service() -> MemoryService:
    """Provide a process-wide singleton memory service, shared between the
    codegen/design/security/QA nodes that read and write long-term facts."""
    global _memory_service
    if _memory_service is None:
        _memory_service = build_memory_service(get_settings())
    return _memory_service


def build_executor(settings: Settings) -> GraphExecutor:
    llm = build_llm_from_settings(settings)
    builder = GraphBuilder(
        llm,
        github_tool_caller=get_github_tool_caller(),
        github_token_resolver=resolve_github_token,
        sandbox=get_sandbox(),
        memory=get_memory_service(),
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