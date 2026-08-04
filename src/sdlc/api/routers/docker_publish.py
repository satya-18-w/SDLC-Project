"""Docker registry connect/status/publish routes (docs/BLUEPRINT_V3.md §7.3).

Unlike GitHub/MCP connections, Docker Hub and GHCR both authenticate with a
plain username + token (no OAuth redirect dance), so `/connect` takes
credentials directly rather than exchanging a code.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.sdlc.api.dependencies import get_docker_publisher, get_executor
from src.sdlc.api.rate_limit import limiter
from src.sdlc.audit.service import write_audit_event
from src.sdlc.AUTH.deps import require_user
from src.sdlc.docker_publish import service as svc
from src.sdlc.docker_publish.service import DockerPublisher, DockerPublishError
from src.sdlc.GRAPH.graph_executor import GraphExecutor
from src.sdlc.INFRA.db import get_db
from src.sdlc.INFRA.models import User
from src.sdlc.utils.code_files import split_code_files

router = APIRouter(prefix="/api/v1/integrations/docker", tags=["integrations"])


class ConnectionOut(BaseModel):
    registry: str
    username: str


class ConnectInput(BaseModel):
    registry: str
    username: str
    token: str


class PublishInput(BaseModel):
    registry: str
    tag: str = "latest"


class PublishResult(BaseModel):
    ok: bool
    image: str | None = None
    smoke_test_passed: bool | None = None
    error: str | None = None


def _to_out(connection) -> ConnectionOut:
    return ConnectionOut(registry=connection.registry, username=connection.username)


@router.get("/status", response_model=list[ConnectionOut], summary="List connected Docker registries")
def status(user: User = Depends(require_user), db: Session = Depends(get_db)) -> list[ConnectionOut]:
    return [_to_out(c) for c in svc.list_registry_connections(db, user)]


@router.post("/connect", response_model=ConnectionOut, summary="Connect a Docker registry")
@limiter.limit("10/minute")
def connect(
    request: Request,
    body: ConnectInput,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> ConnectionOut:
    try:
        connection = svc.connect_registry(
            db, user, registry=body.registry, username=body.username, token=body.token
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _to_out(connection)


@router.delete("/{registry}", status_code=204, summary="Revoke a Docker registry connection")
def revoke(registry: str, user: User = Depends(require_user), db: Session = Depends(get_db)) -> None:
    if not svc.revoke_registry_connection(db, user, registry):
        raise HTTPException(status_code=404, detail="Connection not found")


@router.post(
    "/publish/{task_id}",
    response_model=PublishResult,
    summary="Build and push a completed run's generated code as a container image",
)
@limiter.limit("5/minute")
def publish(
    request: Request,
    task_id: str,
    body: PublishInput,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    executor: GraphExecutor = Depends(get_executor),
    publisher: DockerPublisher = Depends(get_docker_publisher),
) -> PublishResult:
    connection = svc.get_registry_connection(db, user, body.registry)
    if connection is None:
        raise HTTPException(status_code=400, detail=f"No connected {body.registry} registry")

    try:
        result = executor.get_updated_state(task_id, owner_sub=user.sub)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    state = result.get("state") or {}
    code = state.get("code_generated")
    if not code:
        raise HTTPException(status_code=400, detail="This run has no generated code yet")

    files = split_code_files(code)
    try:
        outcome = publisher.publish(
            task_id=task_id,
            project_name=state.get("project_name") or "project",
            files=files,
            connection=connection,
            tag=body.tag,
        )
    except DockerPublishError as e:
        write_audit_event(
            db,
            owner_sub=user.sub,
            event_type="docker_publish",
            task_id=task_id,
            detail={"registry": body.registry, "ok": False, "error": str(e)},
        )
        return PublishResult(ok=False, error=str(e))

    write_audit_event(
        db,
        owner_sub=user.sub,
        event_type="docker_publish",
        task_id=task_id,
        detail={"registry": body.registry, "ok": True, "image": outcome["image"]},
    )
    return PublishResult(ok=True, image=outcome["image"], smoke_test_passed=outcome["smoke_test_passed"])
