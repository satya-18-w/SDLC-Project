"""Request schemas for the SDLC API."""
from typing import Optional

from pydantic import BaseModel, Field


class SDLCRequest(BaseModel):
    project_name: str = Field(
        ...,
        description="Name of the project",
        json_schema_extra={"example": "Ecommerce platform"},
    )
    requirements: Optional[list[str]] = Field(
        None,
        description="Optional list of requirements; required before user-story generation",
        json_schema_extra={
            "example": ["User can browse products", "User can add to cart and checkout"]
        },
    )


class RequirementInput(BaseModel):
    task_id: str = Field(..., description="Workflow task id returned by /start")
    requirements: list[str] = Field(
        ...,
        min_length=1,
        description="List of project requirements",
    )


class ReviewInput(BaseModel):
    task_id: str = Field(..., description="Workflow task id returned by /start")
    review_type: str = Field(
        ...,
        description="One of: review_user_stories, review_design_documents, review_code, "
        "review_security_recommendations, review_test_cases, review_qa_testing",
        json_schema_extra={"example": "review_user_stories"},
    )
    status: str = Field(
        ...,
        description="approved or feedback",
        json_schema_extra={"example": "approved"},
    )
    feedback: Optional[str] = Field(
        None,
        description="Reviewer feedback, required when status is 'feedback'",
        json_schema_extra={
            "example": "The user stories need to be more specific to the project"
        },
    )