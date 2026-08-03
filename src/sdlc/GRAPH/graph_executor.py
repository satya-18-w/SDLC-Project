"""High-level driver for the SDLC graph: start, feed input, resume, query."""
from __future__ import annotations

import uuid

from loguru import logger

from src.sdlc.cache.redis_cache import (
    delete_from_store,
    get_state_from_store,
    save_state_to_store,
)
from src.sdlc.STATE.state import SDLCState
from src.sdlc.utils import constants as C


class GraphExecutor:
    """Orchestrates the compiled LangGraph around the human-in-the-loop flow."""

    REVIEW_NODE_MAP = {
        C.REVIEW_USER_STORIES: C.REVIEW_USER_STORIES,
        C.REVIEW_DESIGN_DOCUMENTS: C.REVIEW_DESIGN_DOCUMENTS,
        C.REVIEW_CODE: C.CODE_REVIEW,
        C.REVIEW_SECURITY_RECOMMENDATIONS: C.SECURITY_REVIEW,
        C.REVIEW_TEST_CASES: C.REVIEW_TEST_CASES,
        C.REVIEW_QA_TESTING: C.QA_REVIEW,
    }

    def __init__(self, graph) -> None:
        self.graph = graph

    def get_thread(self, task_id: str) -> dict:
        return {"configurable": {"thread_id": task_id}}

    # ------------------------------------------------------------------
    # Start
    # ------------------------------------------------------------------
    def start_workflow(self, project_name: str, requirements: list[str] | None = None) -> dict:
        task_id = f"sdlc-{uuid.uuid4().hex[:12]}"
        thread = self.get_thread(task_id)

        initial = {
            "project_name": project_name,
            "requirements": requirements or [],
            C.NEXT_NODE: C.GET_USER_REQUIREMENTS,
        }

        # First stream reaches the `get_user_requirements` interrupt and stops.
        state = None
        for event in self.graph.stream(initial, thread, stream_mode="values"):
            state = event

        self._persist(task_id)
        return {"task_id": task_id, "state": self._serialize(state)}

    # ------------------------------------------------------------------
    # User input / reviews
    # ------------------------------------------------------------------
    def submit_requirements(self, task_id: str, requirements: list[str]) -> dict:
        state = get_state_from_store(task_id)
        if state is None:
            raise ValueError(f"Unknown task_id: {task_id}")

        state["requirements"] = requirements
        state[C.NEXT_NODE] = C.GENERATE_USER_STORIES
        return self._update_and_resume(task_id, state, C.GET_USER_REQUIREMENTS)

    def submit_review(
        self,
        task_id: str,
        review_type: str,
        status: str,
        feedback: str = "",
    ) -> dict:
        if review_type not in self.REVIEW_NODE_MAP:
            raise ValueError(f"Unsupported review type: {review_type}")

        state = get_state_from_store(task_id)
        if state is None:
            raise ValueError(f"Unknown task_id: {task_id}")

        self._apply_review(state, review_type, status, feedback)
        return self._update_and_resume(task_id, state, self.REVIEW_NODE_MAP[review_type])

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _apply_review(self, state: SDLCState, review_type: str, status: str, feedback: str) -> None:
        if review_type == C.REVIEW_USER_STORIES:
            state["user_stories_review_status"] = status
            state["user_stories_feedback"] = feedback
        elif review_type == C.REVIEW_DESIGN_DOCUMENTS:
            state["design_documents_review_status"] = status
            state["design_documents_feedback"] = feedback
        elif review_type == C.REVIEW_CODE:
            state["code_review_status"] = status
            state["code_review_feedback"] = feedback
        elif review_type == C.REVIEW_SECURITY_RECOMMENDATIONS:
            state["security_review_status"] = status
        elif review_type == C.REVIEW_TEST_CASES:
            state["test_cases_review_status"] = status
            state["test_cases_review_feedback"] = feedback
        elif review_type == C.REVIEW_QA_TESTING:
            state["qa_testing_status"] = status
            state["qa_testing_feedback"] = feedback

    def _update_and_resume(self, task_id: str, state: SDLCState, as_node: str) -> dict:
        thread = self.get_thread(task_id)
        self.graph.update_state(thread, dict(state), as_node=as_node)

        last_state = None
        for event in self.graph.stream(None, thread, stream_mode="values"):
            logger.debug(f"Event received: {event}")
            last_state = event

        self._persist(task_id)
        return {"task_id": task_id, "state": self._serialize(last_state)}

    def _persist(self, task_id: str) -> None:
        state = self.graph.get_state(self.get_thread(task_id)).values
        save_state_to_store(task_id, dict(state))

    def get_updated_state(self, task_id: str) -> dict:
        state = get_state_from_store(task_id)
        if state is None:
            raise ValueError(f"Unknown task_id: {task_id}")
        return {"task_id": task_id, "state": self._serialize(state)}

    def delete_task(self, task_id: str) -> None:
        delete_from_store(task_id)

    @staticmethod
    def _serialize(state) -> dict | None:
        if state is None:
            return None
        from src.sdlc.STATE.state import state_to_dict

        return state_to_dict(dict(state))