"""High-level driver for the SDLC graph: start, feed input, resume, query."""
from __future__ import annotations

import uuid

from loguru import logger

from src.sdlc.audit.service import record_audit_event
from src.sdlc.cache.redis_cache import (
    delete_from_store,
    get_state_from_store,
    list_task_ids_from_store,
    save_state_to_store,
)
from src.sdlc.observability.tracing import get_tracer
from src.sdlc.STATE.state import SDLCState
from src.sdlc.utils import constants as C
from src.sdlc.utils.code_files import join_code_files, split_code_files

_tracer = get_tracer()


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

    @staticmethod
    def _check_owner(task_id: str, owner_sub: str) -> None:
        """`task_id` is namespaced `"{user.sub}:sdlc-<hex>"` (docs/AUTH.md §6);
        reject access to a task_id the requesting user doesn't own."""
        if not task_id.startswith(f"{owner_sub}:"):
            raise PermissionError(f"Task {task_id!r} is not owned by the requesting user")

    # ------------------------------------------------------------------
    # Start
    # ------------------------------------------------------------------
    def start_workflow(
        self,
        project_name: str,
        requirements: list[str] | None = None,
        *,
        owner_sub: str,
        github_repo: str | None = None,
    ) -> dict:
        task_id = f"{owner_sub}:sdlc-{uuid.uuid4().hex[:12]}"
        with _tracer.start_as_current_span(
            "graph.start_workflow", attributes={"owner_sub": owner_sub, "task_id": task_id}
        ):
            thread = self.get_thread(task_id)

            initial = {
                "owner_sub": owner_sub,
                "project_name": project_name,
                "requirements": requirements or [],
                "github_repo": github_repo,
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
    def submit_requirements(self, task_id: str, requirements: list[str], *, owner_sub: str) -> dict:
        self._check_owner(task_id, owner_sub)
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
        *,
        owner_sub: str,
    ) -> dict:
        if review_type not in self.REVIEW_NODE_MAP:
            raise ValueError(f"Unsupported review type: {review_type}")
        self._check_owner(task_id, owner_sub)

        state = get_state_from_store(task_id)
        if state is None:
            raise ValueError(f"Unknown task_id: {task_id}")

        self._apply_review(state, review_type, status, feedback)
        record_audit_event(
            owner_sub=owner_sub,
            event_type="review_decision",
            task_id=task_id,
            detail={"review_type": review_type, "status": status, "has_feedback": bool(feedback)},
        )
        return self._update_and_resume(task_id, state, self.REVIEW_NODE_MAP[review_type])

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    # Maps a review_type to the (status_key, feedback_key, count_key, exhausted_key)
    # quadruple used to apply the review and bump its revision guardrail.
    _REVIEW_FIELDS = {
        C.REVIEW_USER_STORIES: (
            "user_stories_review_status",
            "user_stories_feedback",
            "user_stories_revision_count",
            "user_stories_guardrail_exhausted",
        ),
        C.REVIEW_DESIGN_DOCUMENTS: (
            "design_documents_review_status",
            "design_documents_feedback",
            "design_documents_revision_count",
            "design_documents_guardrail_exhausted",
        ),
        C.REVIEW_CODE: (
            "code_review_status",
            "code_review_feedback",
            "code_review_revision_count",
            "code_review_guardrail_exhausted",
        ),
        C.REVIEW_SECURITY_RECOMMENDATIONS: (
            "security_review_status",
            "security_review_feedback",
            "security_review_revision_count",
            "security_review_guardrail_exhausted",
        ),
        C.REVIEW_TEST_CASES: (
            "test_cases_review_status",
            "test_cases_review_feedback",
            "test_cases_revision_count",
            "test_cases_guardrail_exhausted",
        ),
        C.REVIEW_QA_TESTING: (
            "qa_testing_status",
            "qa_testing_feedback",
            "qa_testing_revision_count",
            "qa_testing_guardrail_exhausted",
        ),
    }

    def _apply_review(self, state: SDLCState, review_type: str, status: str, feedback: str) -> None:
        status_key, feedback_key, count_key, exhausted_key = self._REVIEW_FIELDS[review_type]
        state[status_key] = status
        state[feedback_key] = feedback

        # Revision guardrail: a review gate is reached again and again only via
        # this executor path (nodes are resumed with `update_state(as_node=...)`,
        # which never re-invokes the node function), so the round-trip count
        # must be bumped here rather than inside the node body.
        if status == C.FEEDBACK:
            count = state.get(count_key, 0) + 1
            state[count_key] = count
            state[exhausted_key] = count >= C.MAX_REVISIONS
        else:
            state[count_key] = 0
            state[exhausted_key] = False

    def _update_and_resume(self, task_id: str, state: SDLCState, as_node: str) -> dict:
        with _tracer.start_as_current_span(
            "graph.advance", attributes={"task_id": task_id, "as_node": as_node}
        ):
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

    def get_updated_state(self, task_id: str, *, owner_sub: str) -> dict:
        self._check_owner(task_id, owner_sub)
        state = get_state_from_store(task_id)
        if state is None:
            raise ValueError(f"Unknown task_id: {task_id}")
        return {"task_id": task_id, "state": self._serialize(state)}

    def save_code_file(self, task_id: str, filename: str, content: str, *, owner_sub: str) -> list[dict]:
        """Persists an edit to one file inside `state["code_generated"]`
        directly to the state store (docs: generated-files browser).

        Deliberately does NOT call `update_state`/`graph.stream()` (no
        `_update_and_resume`) - editing a generated file is not a review
        decision and must not advance the graph or touch the LangGraph
        checkpoint; the workflow stays parked exactly where it is. Mirrors
        `_persist`'s low-level `save_state_to_store` call, but against the
        already-persisted snapshot (`get_state_from_store`, the same source
        `get_updated_state` reads from) rather than the live checkpoint.
        """
        self._check_owner(task_id, owner_sub)
        state = get_state_from_store(task_id)
        if state is None:
            raise ValueError(f"Unknown task_id: {task_id}")

        code = state.get("code_generated") or ""
        files = split_code_files(code) if code else {}
        if filename not in files:
            raise KeyError(filename)  # editing only - no create-via-save in scope

        files[filename] = content
        state["code_generated"] = join_code_files(files)
        save_state_to_store(task_id, state)

        record_audit_event(
            owner_sub=owner_sub,
            event_type="code_file_edit",
            task_id=task_id,
            detail={"filename": filename, "bytes": len(content)},
        )
        # Re-split the just-joined blob rather than returning `files` as-is,
        # so this response always matches exactly what a subsequent GET
        # /files would show (join_code_files/split_code_files normalize
        # leading/trailing blank lines - returning the pre-join dict here
        # would otherwise echo back un-normalized content just once).
        saved = split_code_files(state["code_generated"])
        return [{"name": n, "content": c} for n, c in saved.items()]

    def resume(self, task_id: str, *, owner_sub: str) -> dict:
        """Re-attach to a task's checkpoint (e.g. after a client reload or a
        server restart), without advancing the graph past its pending gate.

        `MemorySaver` is in-process, so a server restart loses the live
        LangGraph checkpoint even though `StateStore` still has the last
        persisted snapshot. In that case we rehydrate a fresh checkpoint via
        `update_state(..., as_node=state["next_node"])` — every node writes
        `next_node` as the interrupt gate it's about to pause before (see
        `NODES/*.py`), so this recreates the exact same pending-interrupt
        checkpoint the live graph had, without executing anything (only
        `submit_requirements`/`submit_review` actually advance the graph, via
        their own `stream()` call after this). Docs/MEMORY.md §6.
        """
        self._check_owner(task_id, owner_sub)
        stored = get_state_from_store(task_id)
        if stored is None:
            raise ValueError(f"Unknown task_id: {task_id}")

        thread = self.get_thread(task_id)
        live = self.graph.get_state(thread).values
        if not live:
            with _tracer.start_as_current_span(
                "graph.rehydrate_checkpoint", attributes={"task_id": task_id}
            ):
                as_node = stored.get(C.NEXT_NODE)
                if not as_node:
                    raise LookupError(
                        f"No pending interrupt recorded for {task_id!r}; cannot resume."
                    )
                self.graph.update_state(thread, dict(stored), as_node=as_node)
                live = self.graph.get_state(thread).values

        return {"task_id": task_id, "state": self._serialize(live)}

    def delete_task(self, task_id: str, *, owner_sub: str) -> None:
        self._check_owner(task_id, owner_sub)
        delete_from_store(task_id)

    def list_tasks(self, *, owner_sub: str) -> list[dict]:
        """Returns `{task_id, state}` for every live task owned by `owner_sub`
        (dashboard/sessions/artifacts views)."""
        items = []
        for task_id in list_task_ids_from_store(owner_sub):
            state = get_state_from_store(task_id)
            if state is not None:
                items.append({"task_id": task_id, "state": self._serialize(state)})
        return items

    @staticmethod
    def _serialize(state) -> dict | None:
        if state is None:
            return None
        from src.sdlc.STATE.state import state_to_dict

        return state_to_dict(dict(state))