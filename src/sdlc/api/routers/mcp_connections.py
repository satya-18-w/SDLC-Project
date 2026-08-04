"""Generic MCP connector routes (docs/BLUEPRINT_V3.md §7.2) — catalog +
CRUD + test-connection for user-configured servers (Slack, Postgres,
Filesystem). GitHub keeps its own dedicated OAuth routes in
`integrations.py`; this covers servers that only need static credentials.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.sdlc.api.dependencies import get_mcp_client
from src.sdlc.api.rate_limit import limiter
from src.sdlc.AUTH.deps import require_user
from src.sdlc.INFRA.db import get_db
from src.sdlc.INFRA.models import User
from src.sdlc.mcp import connections as svc
from src.sdlc.mcp.client import ToolCaller

router = APIRouter(prefix="/api/v1/integrations/mcp", tags=["integrations"])


class CredentialFieldOut(BaseModel):
    key: str
    label: str
    secret: bool


class CatalogEntry(BaseModel):
    server_type: str
    display_name: str
    description: str
    credential_fields: list[CredentialFieldOut]


class ConnectionOut(BaseModel):
    id: str
    server_type: str
    name: str
    created_at: str


class ConnectionCreate(BaseModel):
    server_type: str
    name: str
    credentials: dict[str, str]


class TestResult(BaseModel):
    ok: bool
    error: str | None = None


def _to_out(connection) -> ConnectionOut:
    return ConnectionOut(
        id=connection.id,
        server_type=connection.server_type,
        name=connection.name,
        created_at=connection.created_at.isoformat(),
    )


@router.get("/catalog", response_model=list[CatalogEntry], summary="List user-configurable MCP servers")
def catalog() -> list[CatalogEntry]:
    return svc.user_configurable_catalog()


@router.get("", response_model=list[ConnectionOut], summary="List this user's MCP connections")
def list_connections(
    user: User = Depends(require_user), db: Session = Depends(get_db)
) -> list[ConnectionOut]:
    return [_to_out(c) for c in svc.list_connections(db, user)]


@router.post("", response_model=ConnectionOut, status_code=201, summary="Connect a user-configurable MCP server")
@limiter.limit("10/minute")
def create_connection(
    request: Request,
    body: ConnectionCreate,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> ConnectionOut:
    try:
        connection = svc.create_connection(
            db, user, server_type=body.server_type, name=body.name, credentials=body.credentials
        )
    except svc.UnknownServerType as e:
        raise HTTPException(status_code=400, detail=str(e))
    except svc.MissingCredentialFields as e:
        raise HTTPException(status_code=422, detail=str(e))
    return _to_out(connection)


@router.delete("/{connection_id}", status_code=204, summary="Remove an MCP connection")
def delete_connection(
    connection_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)
) -> None:
    if not svc.delete_connection(db, user, connection_id):
        raise HTTPException(status_code=404, detail="Connection not found")


@router.post(
    "/{connection_id}/test",
    response_model=TestResult,
    summary="Run a safe, read-only probe against a stored connection",
)
@limiter.limit("10/minute")
def test_connection(
    request: Request,
    connection_id: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    tool_caller: ToolCaller = Depends(get_mcp_client),
) -> TestResult:
    import asyncio

    connection = next((c for c in svc.list_connections(db, user) if c.id == connection_id), None)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")

    result = asyncio.run(svc.test_connection(tool_caller, connection))
    return TestResult(ok=result.ok, error=result.error)
