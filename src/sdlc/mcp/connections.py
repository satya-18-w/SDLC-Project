"""Generic MCP connector framework service layer (docs/BLUEPRINT_V3.md
§7.2) — CRUD + encrypted storage for a user's connections to
`user_configurable=True` servers in the registry (Slack, Postgres,
Filesystem), plus resolving a stored connection into the right
`MCPClient.call_tool` kwargs for its `credential_delivery` mode."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from src.sdlc.INFRA.encryption import get_encryptor
from src.sdlc.INFRA.models import McpConnection, User
from src.sdlc.mcp.client import ToolCaller, ToolResult
from src.sdlc.mcp.registry import REGISTRY, ServerConfig


class UnknownServerType(ValueError):
    pass


class MissingCredentialFields(ValueError):
    pass


def _configurable(server_type: str) -> ServerConfig:
    config = REGISTRY.get(server_type)
    if config is None or not config.user_configurable:
        raise UnknownServerType(f"Not a user-configurable server: {server_type!r}")
    return config


def user_configurable_catalog() -> list[dict]:
    """Server types a user can connect, for the frontend's catalog browser."""
    return [
        {
            "server_type": config.name,
            "display_name": config.display_name,
            "description": config.description,
            "credential_fields": [
                {"key": f.key, "label": f.label, "secret": f.secret} for f in config.credential_fields
            ],
        }
        for config in REGISTRY.values()
        if config.user_configurable
    ]


def create_connection(
    db: Session, user: User, *, server_type: str, name: str, credentials: dict[str, str]
) -> McpConnection:
    config = _configurable(server_type)
    missing = [f.key for f in config.credential_fields if not credentials.get(f.key)]
    if missing:
        raise MissingCredentialFields(f"Missing required fields: {', '.join(missing)}")

    # Only persist declared fields - never round-trip arbitrary client input into storage.
    payload = {f.key: credentials[f.key] for f in config.credential_fields}
    encrypted = get_encryptor().encrypt(json.dumps(payload))
    connection = McpConnection(owner_id=user.id, server_type=server_type, name=name, credentials=encrypted)
    db.add(connection)
    db.commit()
    db.refresh(connection)
    return connection


def list_connections(db: Session, user: User) -> list[McpConnection]:
    return (
        db.query(McpConnection)
        .filter_by(owner_id=user.id)
        .order_by(McpConnection.created_at.desc())
        .all()
    )


def delete_connection(db: Session, user: User, connection_id: str) -> bool:
    connection = db.query(McpConnection).filter_by(id=connection_id, owner_id=user.id).one_or_none()
    if connection is None:
        return False
    db.delete(connection)
    db.commit()
    return True


def _decrypt_credentials(connection: McpConnection) -> dict[str, str]:
    return json.loads(get_encryptor().decrypt(connection.credentials))


def resolve_call_kwargs(connection: McpConnection) -> dict:
    """Decrypts a connection's stored credentials into the kwargs
    `MCPClient.call_tool` needs, per its server's `credential_delivery`."""
    config = _configurable(connection.server_type)
    values = _decrypt_credentials(connection)
    if config.credential_delivery == "arg":
        return {"extra_args": [values[f.key] for f in config.credential_fields]}
    return {"env_overrides": {f.key: values[f.key] for f in config.credential_fields}}


# One safe, read-only tool per server type used to prove stored credentials
# actually work, rather than merely "stores encrypted JSON" (docs/BLUEPRINT_V3.md §7.2).
_TEST_CALLS: dict[str, tuple[str, dict]] = {
    "slack": ("list_channels", {}),
    "postgres": ("query", {"sql": "SELECT 1"}),
    "filesystem": ("list_directory", {"path": "."}),
}


async def test_connection(tool_caller: ToolCaller, connection: McpConnection) -> ToolResult:
    probe = _TEST_CALLS.get(connection.server_type)
    if probe is None:
        return ToolResult(ok=False, error=f"No test probe defined for {connection.server_type!r}")
    tool, args = probe
    return await tool_caller.call_tool(
        connection.server_type, tool, args, **resolve_call_kwargs(connection)
    )
