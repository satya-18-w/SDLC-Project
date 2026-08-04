"""MCP server registry (docs/GITHUB_MCP.md §2, docs/BLUEPRINT_V3.md §7.2) —
canonical server name to transport config + tool allowlist. GitHub is the
first registered server, with its own dedicated OAuth flow
(mcp/github_oauth.py, api/routers/integrations.py); adding another provider
means adding another entry here, not touching the client or agent code.

`user_configurable=True` entries are additionally exposed through the
generic connector framework (mcp/connections.py,
api/routers/mcp_connections.py) - servers that only need static credentials
(a bot token, a connection string) rather than a full OAuth dance.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CredentialField:
    """One value a user-configurable server needs, and how to collect it."""

    key: str
    label: str
    secret: bool = True


@dataclass(frozen=True)
class ServerConfig:
    name: str
    command: str
    args: tuple[str, ...] = ()
    env_vars: tuple[str, ...] = ()  # env var names the subprocess needs (e.g. token)
    allowed_tools: frozenset[str] = field(default_factory=frozenset)

    # --- generic connector framework metadata (docs/BLUEPRINT_V3.md §7.2) ---
    user_configurable: bool = False
    display_name: str = ""
    description: str = ""
    credential_fields: tuple[CredentialField, ...] = ()
    # "env": credential_fields become env_overrides (most servers, e.g. Slack's
    #        bot token). "arg": credential_fields' values are appended as
    #        trailing CLI args in order (e.g. Postgres, which takes its
    #        connection string as an argv, not an env var).
    credential_delivery: str = "env"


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

# Community-maintained (Anthropic's reference implementation was archived to
# modelcontextprotocol/servers-archived), but still a real, installable
# server - included as the first notification connector per
# docs/BLUEPRINT_V3.md §7.2's recommendation.
SLACK_TOOL_ALLOWLIST = frozenset(
    {
        "list_channels",
        "post_message",
        "reply_to_thread",
        "add_reaction",
        "get_channel_history",
        "get_users",
    }
)

SLACK_SERVER = ServerConfig(
    name="slack",
    command="npx",
    args=("-y", "@modelcontextprotocol/server-slack"),
    allowed_tools=SLACK_TOOL_ALLOWLIST,
    user_configurable=True,
    display_name="Slack",
    description="Post review-gate and completion notifications to a channel.",
    credential_fields=(
        CredentialField("SLACK_BOT_TOKEN", "Bot token (xoxb-...)"),
        CredentialField("SLACK_TEAM_ID", "Team ID (T...)"),
    ),
    credential_delivery="env",
)

# Read-only by convention (docs/BLUEPRINT_V3.md §7.2) - the allowlist only
# exposes `query`, and the operator is responsible for connecting with a
# read-only database role; this server itself doesn't enforce that.
POSTGRES_TOOL_ALLOWLIST = frozenset({"query"})

POSTGRES_SERVER = ServerConfig(
    name="postgres",
    command="npx",
    args=("-y", "@modelcontextprotocol/server-postgres"),
    allowed_tools=POSTGRES_TOOL_ALLOWLIST,
    user_configurable=True,
    display_name="Postgres",
    description="Read-only schema introspection so generated code matches an existing database.",
    credential_fields=(CredentialField("connection_string", "Connection string (postgresql://...)"),),
    credential_delivery="arg",
)

FILESYSTEM_TOOL_ALLOWLIST = frozenset(
    {"read_file", "list_directory", "search_files", "get_file_info"}
)

FILESYSTEM_SERVER = ServerConfig(
    name="filesystem",
    command="npx",
    args=("-y", "@modelcontextprotocol/server-filesystem"),
    allowed_tools=FILESYSTEM_TOOL_ALLOWLIST,
    user_configurable=True,
    display_name="Filesystem",
    description="Import an existing local codebase as context for a new run.",
    credential_fields=(CredentialField("root_path", "Allowed directory path", secret=False),),
    credential_delivery="arg",
)

REGISTRY: dict[str, ServerConfig] = {
    "github": GITHUB_SERVER,
    "slack": SLACK_SERVER,
    "postgres": POSTGRES_SERVER,
    "filesystem": FILESYSTEM_SERVER,
}
