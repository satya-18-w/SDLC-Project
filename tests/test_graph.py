"""Tests for the LangGraph workflow end to end (using the mock LLM)."""
from src.sdlc.utils import constants as C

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
    result = executor.start_workflow("Shop", [])
    assert result["task_id"].startswith("sdlc-")
    assert result["state"]["next_node"] == C.GET_USER_REQUIREMENTS


def test_submit_requirements_generates_user_stories(executor):
    tid = executor.start_workflow("Shop", [])["task_id"]
    result = executor.submit_requirements(tid, ["browse", "checkout"])
    stories = result["state"]["user_stories"]
    assert isinstance(stories, dict)
    assert len(stories["user_stories"]) >= 1
    assert result["state"]["next_node"] == C.REVIEW_USER_STORIES


def test_full_pipeline_approved_reaches_end(executor):
    tid = executor.start_workflow("Demo", [])["task_id"]
    executor.submit_requirements(tid, ["auth"])
    for review_type in ALL_REVIEWS:
        result = executor.submit_review(tid, review_type, C.APPROVED, "")
    final = executor.get_updated_state(tid)
    assert final["state"]["next_node"] == C.END
    assert final["state"]["deployment_status"] in ("success", "failed")
    artifacts = final["state"]["artifacts"]
    assert artifacts["Project_Requirements"] is not None
    assert artifacts["Generated_Code"] is not None


def test_user_stories_feedback_loop(executor):
    tid = executor.start_workflow("Loop", [])["task_id"]
    executor.submit_requirements(tid, ["feature"])
    result = executor.submit_review(tid, C.REVIEW_USER_STORIES, C.FEEDBACK, "be more detailed")
    # after feedback the graph regenerates and stops again for re-review
    assert result["state"]["next_node"] == C.REVIEW_USER_STORIES


def test_code_feedback_loop(executor):
    tid = executor.start_workflow("Loop", [])["task_id"]
    executor.submit_requirements(tid, ["feature"])
    executor.submit_review(tid, C.REVIEW_USER_STORIES, C.APPROVED, "")
    executor.submit_review(tid, C.REVIEW_DESIGN_DOCUMENTS, C.APPROVED, "")
    result = executor.submit_review(tid, C.REVIEW_CODE, C.FEEDBACK, "refactor")
    assert result["state"]["next_node"] == C.CODE_REVIEW


def test_unknown_task_raises(executor):
    import pytest

    with pytest.raises(ValueError):
        executor.submit_requirements("does-not-exist", ["x"])


def test_unsupported_review_type_raises(executor):
    import pytest

    tid = executor.start_workflow("X", [])["task_id"]
    with pytest.raises(ValueError):
        executor.submit_review(tid, "bogus", C.APPROVED, "")
