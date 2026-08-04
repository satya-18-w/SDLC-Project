"""MCP client boundary (docs/GITHUB_MCP.md §2) — the only code path agents
and the executor use to reach an MCP server. Enforces the registry's tool
allowlist and normalizes results to a common `ToolResult` shape."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Protocol

from src.sdlc.mcp.registry import REGISTRY, ServerConfig
from src.sdlc.observability.tracing import get_tracer

_tracer = get_tracer()


@dataclass
class ToolResult:
    ok: bool
    data: Any = None
    error: str | None = None


class ToolCaller(Protocol):
    """Structural interface agents depend on; `MCPClient` and any fake used
    in tests both satisfy it, so agent code never imports a transport."""

    async def call_tool(
        self,
        server: str,
        tool: str,
        args: dict,
        *,
        env_overrides: dict[str, str] | None = None,
        extra_args: list[str] | None = None,
    ) -> ToolResult: ...


class MCPClient:
    """Real MCP client: opens a stdio session to the registered server's
    subprocess per call using the official `mcp` SDK.

    Per-call `env_overrides` carries the caller's own token (e.g. a decrypted
    per-user GitHub access token) into the subprocess environment without the
    client ever holding it beyond that single call. `extra_args` does the
    same for servers whose registry entry declares `credential_delivery="arg"`
    (e.g. Postgres, which takes its connection string as argv, not env).
    """

    def __init__(self, registry: dict[str, ServerConfig] | None = None) -> None:
        self.registry = registry if registry is not None else REGISTRY

    async def call_tool(
        self,
        server: str,
        tool: str,
        args: dict,
        *,
        env_overrides: dict[str, str] | None = None,
        extra_args: list[str] | None = None,
    ) -> ToolResult:
        with _tracer.start_as_current_span(
            "mcp.call_tool", attributes={"mcp.server": server, "mcp.tool": tool}
        ):
            config = self.registry.get(server)
            if config is None:
                return ToolResult(ok=False, error=f"Unknown MCP server: {server!r}")
            if tool not in config.allowed_tools:
                return ToolResult(ok=False, error=f"Tool {tool!r} is not allowed for server {server!r}")

            try:
                from mcp import ClientSession, StdioServerParameters
                from mcp.client.stdio import stdio_client

                env = {**os.environ, **(env_overrides or {})}
                params = StdioServerParameters(
                    command=config.command,
                    args=[*config.args, *(extra_args or [])],
                    env=env,
                )
                async with stdio_client(params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.call_tool(tool, args)
                        return ToolResult(
                            ok=not getattr(result, "is_error", False),
                            data=getattr(result, "structured_content", None)
                            or [c.model_dump() for c in getattr(result, "content", [])],
                        )
            except Exception as e:  # noqa: BLE001 - surface as an operational ToolResult, never a silent fallback
                return ToolResult(ok=False, error=str(e))
