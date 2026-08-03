"""Tests for the LangGraph workflow end to end (using the mock LLM)."""
from src.sdlc.utils import constants as C

OWNER = "test-user-sub"

ALL_REVIEWS = [
    C.REVIEW_USER_STORIES,
    C.REVIEW_DESIGN_DOCUMENTS,
    C.REVIEW_CODE,
    C.REVIEW_SECURITY_RECOMMENDATIONS,
    C.REVIEW_TEST_CASES,
    C.REVIEW_QA_TESTING,
]


def test_graph_compiles():
    from src.sdlc.GRAPH.graph_builder import GraphBuilder
    from src.sdlc.LLMS.mock_llm import MockLLM

    graph = GraphBuilder(MockLLM()).setup_graph()
    assert graph is not None


def test_start_workflow_interrupts_at_requirements(executor):
    result = executor.start_workflow("Shop", [], owner_sub=OWNER)
    assert result["task_id"].startswith(f"{OWNER}:sdlc-")
    assert result["state"]["next_node"] == C.GET_USER_REQUIREMENTS


def test_submit_requirements_generates_user_stories(executor):
    tid = executor.start_workflow("Shop", [], owner_sub=OWNER)["task_id"]
    result = executor.submit_requirements(tid, ["browse", "checkout"], owner_sub=OWNER)
    stories = result["state"]["user_stories"]
    assert isinstance(stories, dict)
    assert len(stories["user_stories"]) >= 1
    assert result["state"]["next_node"] == C.REVIEW_USER_STORIES


def test_full_pipeline_approved_reaches_end(executor):
    tid = executor.start_workflow("Demo", [], owner_sub=OWNER)["task_id"]
    executor.submit_requirements(tid, ["auth"], owner_sub=OWNER)
    for review_type in ALL_REVIEWS:
        result = executor.submit_review(tid, review_type, C.APPROVED, "", owner_sub=OWNER)
    final = executor.get_updated_state(tid, owner_sub=OWNER)
    assert final["state"]["next_node"] == C.END
    assert final["state"]["deployment_status"] in ("success", "failed")
    artifacts = final["state"]["artifacts"]
    assert artifacts["Project_Requirements"] is not None
    assert artifacts["Generated_Code"] is not None


def test_user_stories_feedback_loop(executor):
    tid = executor.start_workflow("Loop", [], owner_sub=OWNER)["task_id"]
    executor.submit_requirements(tid, ["feature"], owner_sub=OWNER)
    result = executor.submit_review(
        tid, C.REVIEW_USER_STORIES, C.FEEDBACK, "be more detailed", owner_sub=OWNER
    )
    # after feedback the graph regenerates and stops again for re-review
    assert result["state"]["next_node"] == C.REVIEW_USER_STORIES


def test_code_feedback_loop(executor):
    tid = executor.start_workflow("Loop", [], owner_sub=OWNER)["task_id"]
    executor.submit_requirements(tid, ["feature"], owner_sub=OWNER)
    executor.submit_review(tid, C.REVIEW_USER_STORIES, C.APPROVED, "", owner_sub=OWNER)
    executor.submit_review(tid, C.REVIEW_DESIGN_DOCUMENTS, C.APPROVED, "", owner_sub=OWNER)
    result = executor.submit_review(tid, C.REVIEW_CODE, C.FEEDBACK, "refactor", owner_sub=OWNER)
    assert result["state"]["next_node"] == C.CODE_REVIEW


def test_unknown_task_raises(executor):
    import pytest

    with pytest.raises(ValueError):
        executor.submit_requirements(f"{OWNER}:does-not-exist", ["x"], owner_sub=OWNER)


def test_unsupported_review_type_raises(executor):
    import pytest

    tid = executor.start_workflow("X", [], owner_sub=OWNER)["task_id"]
    with pytest.raises(ValueError):
        executor.submit_review(tid, "bogus", C.APPROVED, "", owner_sub=OWNER)


def test_other_users_task_is_rejected(executor):
    import pytest

    tid = executor.start_workflow("X", [], owner_sub=OWNER)["task_id"]
    with pytest.raises(PermissionError):
        executor.get_updated_state(tid, owner_sub="someone-else")
    with pytest.raises(PermissionError):
        executor.submit_requirements(tid, ["x"], owner_sub="someone-else")


def test_revision_guardrail_force_approves_after_max_revisions(executor):
    """After MAX_REVISIONS feedback round-trips, the gate must move forward
    even if the reviewer keeps submitting feedback, so loops terminate."""
    tid = executor.start_workflow("Loop", [], owner_sub=OWNER)["task_id"]
    executor.submit_requirements(tid, ["feature"], owner_sub=OWNER)

    result = None
    for i in range(C.MAX_REVISIONS + 1):
        result = executor.submit_review(
            tid, C.REVIEW_USER_STORIES, C.FEEDBACK, f"round {i}", owner_sub=OWNER
        )

    # One more feedback round-trip than MAX_REVISIONS must force-approve past the gate.
    assert result["state"]["next_node"] != C.REVIEW_USER_STORIES
    assert result["state"]["user_stories_guardrail_exhausted"] is True


def test_security_review_feedback_is_recorded(executor):
    tid = executor.start_workflow("Sec", [], owner_sub=OWNER)["task_id"]
    executor.submit_requirements(tid, ["auth"], owner_sub=OWNER)
    executor.submit_review(tid, C.REVIEW_USER_STORIES, C.APPROVED, "", owner_sub=OWNER)
    executor.submit_review(tid, C.REVIEW_DESIGN_DOCUMENTS, C.APPROVED, "", owner_sub=OWNER)
    executor.submit_review(tid, C.REVIEW_CODE, C.APPROVED, "", owner_sub=OWNER)
    result = executor.submit_review(
        tid, C.REVIEW_SECURITY_RECOMMENDATIONS, C.FEEDBACK, "sanitize inputs", owner_sub=OWNER
    )
    assert result["state"]["security_review_feedback"] == "sanitize inputs"
