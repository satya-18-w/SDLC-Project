"""HTTP router for the SDLC workflow."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from src.sdlc.FORMAT.sdlc_response import SDLCResponse
from src.sdlc.FORMAT.sdlc_request import RequirementInput, ReviewInput, SDLCRequest
from src.sdlc.GRAPH.graph_executor import GraphExecutor
from src.sdlc.api.dependencies import get_executor
from src.sdlc.utils import constants as C

router = APIRouter(prefix="/api/v1", tags=["workflow"])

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


@router.post("/start", response_model=SDLCResponse, summary="Start an SDLC workflow")
def start_workflow(body: SDLCRequest, executor: GraphExecutor = Depends(get_executor)) -> SDLCResponse:
    result = executor.start_workflow(body.project_name, body.requirements)
    return _ok(result, message="Workflow initialized. Provide requirements to continue.")


@router.post("/requirements", response_model=SDLCResponse, summary="Submit requirements")
def submit_requirements(body: RequirementInput, executor: GraphExecutor = Depends(get_executor)) -> SDLCResponse:
    result = executor.submit_requirements(body.task_id, body.requirements)
    return _ok(result, message="Requirements accepted. User stories generated.")


@router.post("/review", response_model=SDLCResponse, summary="Submit a review decision")
def submit_review(body: ReviewInput, executor: GraphExecutor = Depends(get_executor)) -> SDLCResponse:
    if body.review_type not in VALID_REVIEW_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid review_type. Must be one of: {sorted(VALID_REVIEW_TYPES)}")
    if body.status not in (C.APPROVED, C.FEEDBACK):
        raise HTTPException(status_code=400, detail="status must be 'approved' or 'feedback'")
    if body.status == C.FEEDBACK and not body.feedback:
        raise HTTPException(status_code=400, detail="feedback is required when status is 'feedback'")

    try:
        result = executor.submit_review(body.task_id, body.review_type, body.status, body.feedback or "")
    except ValueError as e:
        raise HTTPException(status_code=404 if "Unknown task" in str(e) else 400, detail=str(e))
    return _ok(result, "Review applied.")


@router.get("/status/{task_id}", response_model=SDLCResponse, summary="Get workflow state")
def get_status(task_id: str, executor: GraphExecutor = Depends(get_executor)) -> SDLCResponse:
    try:
        result = executor.get_updated_state(task_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _ok(result, "Current workflow state.")


@router.get("/artifacts/{task_id}/{artifact}", summary="Download a generated artifact")
def download_artifact(task_id: str, artifact: str, executor: GraphExecutor = Depends(get_executor)) -> FileResponse:
    try:
        data = executor.get_updated_state(task_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    artifacts = (data.get("state") or {}).get("artifacts") or {}
    if artifact not in artifacts or not artifacts[artifact]:
        raise HTTPException(status_code=404, detail=f"Artifact not found: {artifact}")
    return FileResponse(artifacts[artifact], filename=f"{task_id}_{artifact}")