"""HTTP router for the SDLC workflow (see docs/API.md for the full contract)."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from src.sdlc.api.rate_limit import limiter
from src.sdlc.AUTH.deps import require_user
from src.sdlc.audit.service import write_audit_event
from src.sdlc.FORMAT.sdlc_response import CodeFilesResponse, SDLCResponse
from src.sdlc.FORMAT.sdlc_request import FileSaveInput, RequirementInput, ReviewInput, SDLCRequest
from src.sdlc.GRAPH.graph_builder import GraphBuilder
from src.sdlc.GRAPH.graph_executor import GraphExecutor
from src.sdlc.api.dependencies import get_executor
from src.sdlc.INFRA.db import get_db
from src.sdlc.INFRA.models import User
from src.sdlc.utils.code_files import split_code_files
from src.sdlc.utils import constants as C

router = APIRouter(prefix="/api/v1/workflow", tags=["workflow"])

VALID_REVIEW_TYPES = {
    C.REVIEW_USER_STORIES,
    C.REVIEW_DESIGN_DOCUMENTS,
    C.REVIEW_CODE,
    C.REVIEW_SECURITY_RECOMMENDATIONS,
    C.REVIEW_TEST_CASES,
    C.REVIEW_QA_TESTING,
}


def _ok(payload: dict, message: str = "ok") -> SDLCResponse:
    return SDLCResponse(status="ok", message=message, task_id=payload.get("task_id"), state=payload.get("state"))


def _raise_for(e: Exception) -> None:
    if isinstance(e, PermissionError):
        raise HTTPException(status_code=403, detail=str(e))
    if isinstance(e, KeyError):
        # KeyError is a LookupError subclass - this branch must come before
        # the generic LookupError one below, or it gets swallowed into 409.
        raise HTTPException(status_code=404, detail=f"File not found: {e.args[0]}")
    if isinstance(e, ValueError):
        raise HTTPException(status_code=404 if "Unknown task" in str(e) else 400, detail=str(e))
    if isinstance(e, LookupError):
        raise HTTPException(status_code=409, detail=str(e))
    raise e


@router.post("/start", response_model=SDLCResponse, summary="Start an SDLC workflow")
@limiter.limit("20/minute")
def start_workflow(
    request: Request,
    body: SDLCRequest,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> SDLCResponse:
    # The composer UI sends a free-form `description` and no `requirements`.
    # Seed the requirements with it verbatim so the `get_user_requirements`
    # gate has real text to render, edit and approve - submitting an empty
    # list to POST /requirements is rejected (min_length=1), which otherwise
    # left a UI-started workflow permanently stuck at the first gate.
    requirements = body.requirements
    if not requirements and body.description and body.description.strip():
        requirements = [body.description.strip()]

    result = executor.start_workflow(
        body.project_name, requirements, owner_sub=user.sub, github_repo=body.github_repo
    )
    return _ok(result, message="Workflow initialized. Provide requirements to continue.")


@router.post("/{task_id}/requirements", response_model=SDLCResponse, summary="Submit requirements")
def submit_requirements(
    task_id: str,
    body: RequirementInput,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> SDLCResponse:
    try:
        result = executor.submit_requirements(task_id, body.requirements, owner_sub=user.sub)
    except (ValueError, PermissionError) as e:
        _raise_for(e)
    return _ok(result, message="Requirements accepted. User stories generated.")


@router.post("/{task_id}/review", response_model=SDLCResponse, summary="Submit a review decision")
def submit_review(
    task_id: str,
    body: ReviewInput,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> SDLCResponse:
    if body.review_type not in VALID_REVIEW_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid review_type. Must be one of: {sorted(VALID_REVIEW_TYPES)}")
    if body.status not in (C.APPROVED, C.FEEDBACK):
        raise HTTPException(status_code=400, detail="status must be 'approved' or 'feedback'")
    if body.status == C.FEEDBACK and not body.feedback:
        raise HTTPException(status_code=400, detail="feedback is required when status is 'feedback'")

    try:
        result = executor.submit_review(
            task_id, body.review_type, body.status, body.feedback or "", owner_sub=user.sub
        )
    except (ValueError, PermissionError) as e:
        _raise_for(e)
    return _ok(result, "Review applied.")


@router.get("", summary="List the current user's workflows")
def list_workflows(
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> dict:
    return {"items": executor.list_tasks(owner_sub=user.sub)}


@router.post("/{task_id}/resume", response_model=SDLCResponse, summary="Resume from the stored checkpoint")
def resume_workflow(
    task_id: str,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> SDLCResponse:
    try:
        result = executor.resume(task_id, owner_sub=user.sub)
    except (ValueError, PermissionError, LookupError) as e:
        _raise_for(e)
    return _ok(result, "Resumed from checkpoint.")


@router.get("/{task_id}", response_model=SDLCResponse, summary="Get full workflow state")
def get_workflow(
    task_id: str,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> SDLCResponse:
    try:
        result = executor.get_updated_state(task_id, owner_sub=user.sub)
    except (ValueError, PermissionError) as e:
        _raise_for(e)
    return _ok(result, "Current workflow state.")


@router.get("/{task_id}/status", response_model=SDLCResponse, summary="Lightweight progress summary")
def get_workflow_status(
    task_id: str,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> SDLCResponse:
    try:
        result = executor.get_updated_state(task_id, owner_sub=user.sub)
    except (ValueError, PermissionError) as e:
        _raise_for(e)
    state = result.get("state") or {}
    summary = {"next_node": state.get("next_node"), "deployment_status": state.get("deployment_status")}
    return _ok({"task_id": task_id, "state": summary}, "Status summary.")


@router.delete("/{task_id}", status_code=204, summary="Delete a task and its artifacts")
def delete_workflow(
    task_id: str,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> None:
    try:
        executor.delete_task(task_id, owner_sub=user.sub)
    except PermissionError as e:
        _raise_for(e)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.get("/{task_id}/artifacts/{artifact}", summary="Download a generated artifact")
def download_artifact(
    task_id: str,
    artifact: str,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
    db: Session = Depends(get_db),
) -> FileResponse:
    try:
        data = executor.get_updated_state(task_id, owner_sub=user.sub)
    except (ValueError, PermissionError) as e:
        _raise_for(e)

    artifacts = (data.get("state") or {}).get("artifacts") or {}
    if artifact not in artifacts or not artifacts[artifact]:
        raise HTTPException(status_code=404, detail=f"Artifact not found: {artifact}")
    write_audit_event(
        db, owner_sub=user.sub, event_type="artifact_download", task_id=task_id, detail={"artifact": artifact}
    )
    return FileResponse(artifacts[artifact], filename=f"{task_id}_{artifact}")


@router.get("/{task_id}/files", response_model=CodeFilesResponse, summary="List generated code files")
def list_code_files(
    task_id: str,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> CodeFilesResponse:
    try:
        result = executor.get_updated_state(task_id, owner_sub=user.sub)
    except (ValueError, PermissionError) as e:
        _raise_for(e)

    code = (result.get("state") or {}).get("code_generated") or ""
    files = split_code_files(code) if code else {}
    return CodeFilesResponse(
        task_id=task_id,
        files=[{"name": n, "content": c} for n, c in files.items()],
    )


@router.post(
    "/{task_id}/files/{filename:path}",
    response_model=CodeFilesResponse,
    summary="Save an edited generated code file",
)
@limiter.limit("30/minute")
def save_code_file(
    request: Request,
    task_id: str,
    filename: str,
    body: FileSaveInput,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
) -> CodeFilesResponse:
    try:
        files = executor.save_code_file(task_id, filename, body.content, owner_sub=user.sub)
    except (ValueError, PermissionError, KeyError) as e:
        _raise_for(e)
    return CodeFilesResponse(task_id=task_id, files=files)


@router.get("/{task_id}/stream", summary="SSE progress stream")
async def stream_workflow(
    task_id: str,
    user: User = Depends(require_user),
    executor: GraphExecutor = Depends(get_executor),
):
    """Polling-based SSE stream: emits `state.update` / `interrupt` / `done`
    whenever `next_node` changes, plus a heartbeat.

    Per-node `node.start`/`node.done`/`agent.action` events (docs/API.md §5)
    need a live job runner publishing hooks from inside a run, which lands
    with the Deep Agents supervisor refactor in Phase 3 (docs/DEEP_AGENTS.md).
    This first pass streams real state transitions, just at run-boundary
    granularity rather than per sub-agent action.
    """
    try:
        executor.get_updated_state(task_id, owner_sub=user.sub)
    except (ValueError, PermissionError) as e:
        _raise_for(e)

    return StreamingResponse(
        workflow_sse_events(executor, task_id, owner_sub=user.sub),
        media_type="text/event-stream",
    )


async def workflow_sse_events(
    executor: GraphExecutor,
    task_id: str,
    *,
    owner_sub: str,
    poll_every_s: float = 1.0,
    heartbeat_every_s: float = 15.0,
    max_seconds: float = 600.0,
):
    """Pure event-generation logic behind `/stream`, kept separate from the
    route so it can be unit-tested by pulling values directly instead of
    through an ASGI transport (a long-lived StreamingResponse doesn't play
    well with the test clients' sync-over-async wrapper)."""
    seen_next_node = object()  # sentinel so the first snapshot always emits
    elapsed_since_heartbeat = 0.0
    elapsed_total = 0.0

    while elapsed_total < max_seconds:
        try:
            result = executor.get_updated_state(task_id, owner_sub=owner_sub)
        except ValueError:
            yield _sse("error", {"task_id": task_id, "detail": "task deleted"})
            return

        state = result.get("state") or {}
        next_node = state.get("next_node")
        if next_node != seen_next_node:
            seen_next_node = next_node
            if next_node == C.END:
                yield _sse(
                    "done",
                    {
                        "task_id": task_id,
                        "state": "completed",
                        "github_pr_url": state.get("github_pr_url"),
                    },
                )
                return
            if next_node in GraphBuilder.INTERRUPT_BEFORE:
                yield _sse("interrupt", {"gate": next_node, "task_id": task_id, "waiting": "human"})
            else:
                yield _sse("state.update", {"task_id": task_id, "keys": list(state.keys())})

        await asyncio.sleep(poll_every_s)
        elapsed_total += poll_every_s
        elapsed_since_heartbeat += poll_every_s
        if elapsed_since_heartbeat >= heartbeat_every_s:
            elapsed_since_heartbeat = 0.0
            yield ": heartbeat\n\n"
