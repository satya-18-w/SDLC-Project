"""MCP server registry (docs/GITHUB_MCP.md §2) — canonical server name to
transport config + tool allowlist. GitHub is the first registered server;
adding another provider means adding another entry here, not touching the
client or agent code."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ServerConfig:
    name: str
    command: str
    args: tuple[str, ...] = ()
    env_vars: tuple[str, ...] = ()  # env var names the subprocess needs (e.g. token)
    allowed_tools: frozenset[str] = field(default_factory=frozenset)


# Tool manifest per docs/GITHUB_MCP.md §3. Destructive tools (e.g.
# `delete_repository`) are deliberately excluded from the allowlist.
GITHUB_TOOL_ALLOWLIST = frozenset(
    {
        "list_repositories",
        "get_repository",
        "read_file",
        "write_file",
        "list_files",
        "search_code",
        "create_branch",
        "commit_push",
        "create_pull_request",
        "add_comment",
    }
)

GITHUB_SERVER = ServerConfig(
    name="github",
    command="npx",
    args=("-y", "@modelcontextprotocol/server-github"),
    env_vars=("GITHUB_PERSONAL_ACCESS_TOKEN",),
    allowed_tools=GITHUB_TOOL_ALLOWLIST,
)

REGISTRY: dict[str, ServerConfig] = {"github": GITHUB_SERVER}
