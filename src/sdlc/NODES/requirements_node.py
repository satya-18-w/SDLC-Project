"""Nodes for the project-init, requirements and user-story stages."""
from __future__ import annotations

import json

from src.sdlc.STATE.state import SDLCState, UserStoryList, new_state
from src.sdlc.utils import constants as C


class ProjectRequirementNode:
    """Nodes handling project initialization, requirements and user stories."""

    def __init__(self, llm):
        self.llm = llm

    def initialize_project(self, state: SDLCState) -> SDLCState:
        """Normalize the initial state (add missing keys, set next_node)."""
        init_state = dict(state)
        init_state.setdefault(C.NEXT_NODE, C.GENERATE_USER_STORIES)
        init_state.setdefault("requirements", [])
        init_state.setdefault("user_stories_review_status", "")
        return init_state

    def get_user_requirements(self, state: SDLCState) -> SDLCState:
        """Human-in-the-loop: requirements are supplied via the API layer.

        This node is an `interrupt_before` target; when reached, LangGraph
        yields control so the caller can POST the requirements. Nothing to do
        here beyond pass-through.
        """
        return state

    def generate_user_stories(self, state: SDLCState) -> SDLCState:
        """Generate a structured UserStoryList from requirements (+ feedback)."""
        project_name = state.get("project_name", "Project")
        requirement = state.get("requirements", [])
        feedback_reason = state.get("user_stories_feedback", "")

        prompt = f"""
You are a senior software analyst specializing in agile software development and
user story generation. Generate a separate, well-detailed user story for each
requirement provided below.

PROJECT NAME: {project_name}
REQUIREMENTS:
{self._format_req(requirement)}

Instructions:
- Generate exactly one story per requirement.
- 'id' is a unique integer (1, 2, ...).
- 'title' is a short, meaningful title.
- 'description' must use the format "As a [role], I want [feature] so that [benefit]".
- 'priority' is 1 (Critical), 2 (High), 3 (Medium) or 4 (Low).
- 'acceptance_criteria' is a bullet-pointed, testable list.

{f"Additionally, incorporate the following reviewer feedback: {feedback_reason}" if feedback_reason else ""}
Output ONLY valid JSON that matches the UserStoryList schema.
"""
        try:
            llm_with_struct = self.llm.with_structured_output(UserStoryList)
            response = llm_with_struct.invoke(prompt)
            user_stories = response if isinstance(response, UserStoryList) else UserStoryList(**response)
        except Exception:
            # Fallback: try plain invoke and coerce (robustness over strictness).
            raw = self.llm.invoke(prompt)
            content = getattr(raw, "content", raw)
            user_stories = UserStoryList(user_stories=[])
            try:
                parsed = json.loads(content if isinstance(content, str) else "")
                user_stories = UserStoryList(**parsed)
            except Exception:
                user_stories = UserStoryList(user_stories=[])

        # reset any stale review markers so re-generation requires a fresh review
        return new_state(
            state,
            user_stories=user_stories,
            user_stories_review_status="",
            user_stories_feedback="",
            **{C.NEXT_NODE: C.REVIEW_USER_STORIES},
        )

    def review_user_stories(self, state: SDLCState) -> SDLCState:
        """Review gate: status/feedback and the revision-guardrail counters are
        supplied via the API layer (``GraphExecutor._apply_review``) before the
        graph resumes here; the router reads them off state.
        """
        return state

    def revise_user_stories(self, state: SDLCState) -> SDLCState:
        """Apply reviewer feedback: keeps feedback in state; re-generation
        consumes it and clears it. Pass-through node."""
        return state

    def review_user_stories_router(self, state: SDLCState) -> str:
        status = state.get("user_stories_review_status", "")
        if status != C.FEEDBACK:
            return C.APPROVED
        if state.get("user_stories_guardrail_exhausted"):
            return C.APPROVED
        return C.FEEDBACK

    @staticmethod
    def _format_req(req) -> str:
        return "\n".join(f"- {r}" for r in (req or []))