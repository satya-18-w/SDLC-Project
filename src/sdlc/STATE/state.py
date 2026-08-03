"""Graph state definitions for the SDLC workflow.

`SDLCState` is a LangGraph-agnostic plain-typed dict (TypedDict). It is the
single state contract read/written by every node. Pydantic models are used for
structured sub-objects (user stories, design documents) so they serialize into
the graph and to Redis cleanly via: `model_dump()`.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from src.sdlc.utils import constants as C


class UserStory(BaseModel):
    id: int = Field(..., description="Unique identifier of the user story")
    title: str = Field(..., description="Short title of the user story")
    description: str = Field(..., description="Detailed description of the user story")
    priority: int = Field(..., ge=1, le=4, description="1=Critical, 2=High, 3=Medium, 4=Low")
    acceptance_criteria: str = Field(..., description="Testable acceptance criteria")


class UserStoryList(BaseModel):
    user_stories: list[UserStory] = Field(default_factory=list)


class DesignDocument(BaseModel):
    functional: str = Field(..., description="Functional design document, Markdown")
    technical: str = Field(..., description="Technical design document, Markdown")


# ---------------------------------------------------------------------------
# LangGraph state
# ---------------------------------------------------------------------------
class SDLCState(TypedDict, total=False):
    next_node: str
    owner_sub: str
    project_name: str
    requirements: list[str]
    user_stories: UserStoryList
    user_stories_feedback: str
    user_stories_review_status: str
    user_stories_revision_count: int
    user_stories_guardrail_exhausted: bool
    design_documents: DesignDocument
    design_documents_feedback: str
    design_documents_review_status: str
    design_documents_revision_count: int
    design_documents_guardrail_exhausted: bool
    code_generated: str
    code_review_comments: str
    code_review_feedback: str
    code_review_status: str
    code_review_revision_count: int
    code_review_guardrail_exhausted: bool
    security_recommendations: str
    security_review_status: str
    security_review_feedback: str
    security_review_revision_count: int
    security_review_guardrail_exhausted: bool
    security_scan_results: list[dict]
    security_scan_sandbox_used: bool
    test_cases: str
    test_cases_review_status: str
    test_cases_review_feedback: str
    test_cases_revision_count: int
    test_cases_guardrail_exhausted: bool
    qa_testing_comments: str
    qa_testing_status: str
    qa_testing_feedback: str
    qa_testing_revision_count: int
    qa_testing_guardrail_exhausted: bool
    qa_testing_results: list[dict]
    qa_testing_sandbox_used: bool
    deployment_status: str
    deployment_feedback: str
    artifacts: dict[str, Optional[str]]
    github_repo: Optional[str]
    github_pr_url: Optional[str]


def new_state(state: SDLCState, **updates: Any) -> SDLCState:
    """Return a shallow-copied state with `updates` applied.

    Centralizes the `new_state = dict(state); new_state["x"] = y; return
    new_state` boilerplate that was duplicated (and easy to get subtly wrong)
    across every node.
    """
    merged = dict(state)
    merged.update(updates)
    return merged  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Operational state (not part of the workflow graph)
# ---------------------------------------------------------------------------
class SDLCResponse(BaseModel):
    status: str
    message: str


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------
def state_to_dict(state: SDLCState) -> dict[str, Any]:
    """Recursively convert a state (mixing dicts and Pydantic models) to JSON-safe dicts."""
    return json.loads(json.dumps(state, cls=CustomEncoder))


class CustomEncoder(json.JSONEncoder):
    """JSON encoder that understands Pydantic BaseModel instances."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, BaseModel):
            return obj.model_dump()
        return super().default(obj)


def state_from_dict(data: dict[str, Any]) -> SDLCState:
    """Rehydrate a serialized dict back into an SDLCState with typed sub-models."""
    if "user_stories" in data and isinstance(data.get("user_stories"), dict):
        data["user_stories"] = UserStoryList(**data["user_stories"])
    if "design_documents" in data and isinstance(data.get("design_documents"), dict):
        data["design_documents"] = DesignDocument(**data["design_documents"])
    return SDLCState(**data)