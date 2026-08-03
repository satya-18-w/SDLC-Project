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


def test_resume_rehydrates_checkpoint_after_simulated_restart():
    """`MemorySaver` is in-process; a fresh `GraphBuilder`/`GraphExecutor`
    pair (sharing the same module-global `StateStore`) simulates a server
    restart. `resume()` must rehydrate the checkpoint from the persisted
    snapshot rather than raising, and without advancing past the pending
    gate (docs/MEMORY.md §6)."""
    from src.sdlc.GRAPH.graph_builder import GraphBuilder
    from src.sdlc.GRAPH.graph_executor import GraphExecutor
    from src.sdlc.LLMS.mock_llm import MockLLM

    ex1 = GraphExecutor(GraphBuilder(MockLLM()).setup_graph())
    tid = ex1.start_workflow("Restart", [], owner_sub=OWNER)["task_id"]
    ex1.submit_requirements(tid, ["feature"], owner_sub=OWNER)
    ex1.submit_review(tid, C.REVIEW_USER_STORIES, C.APPROVED, "", owner_sub=OWNER)
    ex1.submit_review(tid, C.REVIEW_DESIGN_DOCUMENTS, C.APPROVED, "", owner_sub=OWNER)
    pre_restart_next_node = ex1.get_updated_state(tid, owner_sub=OWNER)["state"]["next_node"]
    assert pre_restart_next_node == C.CODE_REVIEW

    # A brand new executor/graph = no live in-process checkpoint for this thread.
    ex2 = GraphExecutor(GraphBuilder(MockLLM()).setup_graph())
    assert not ex2.graph.get_state(ex2.get_thread(tid)).values

    resumed = ex2.resume(tid, owner_sub=OWNER)
    assert resumed["state"]["next_node"] == C.CODE_REVIEW  # not advanced past the gate
    assert resumed["state"]["project_name"] == "Restart"

    # And normal review submission keeps working through the rehydrated executor.
    result = ex2.submit_review(tid, C.REVIEW_CODE, C.APPROVED, "", owner_sub=OWNER)
    assert result["state"]["next_node"] == C.SECURITY_REVIEW


def test_resume_still_rejects_wrong_owner():
    import pytest

    from src.sdlc.GRAPH.graph_builder import GraphBuilder
    from src.sdlc.GRAPH.graph_executor import GraphExecutor
    from src.sdlc.LLMS.mock_llm import MockLLM

    ex1 = GraphExecutor(GraphBuilder(MockLLM()).setup_graph())
    tid = ex1.start_workflow("Owned", [], owner_sub=OWNER)["task_id"]

    with pytest.raises(PermissionError):
        ex1.resume(tid, owner_sub="someone-else")


def test_list_tasks_returns_only_this_owners_live_tasks(executor):
    # Unique owner_sub so this doesn't pick up tasks other tests created
    # under the shared OWNER constant in the same in-memory StateStore.
    mine = "list-test-owner-A"
    other = "list-test-owner-B"

    tid1 = executor.start_workflow("Alpha", [], owner_sub=mine)["task_id"]
    tid2 = executor.start_workflow("Beta", [], owner_sub=mine)["task_id"]
    other_tid = executor.start_workflow("Gamma", [], owner_sub=other)["task_id"]

    items = executor.list_tasks(owner_sub=mine)
    task_ids = {item["task_id"] for item in items}
    assert task_ids == {tid1, tid2}
    assert other_tid not in task_ids

    names = {item["state"]["project_name"] for item in items}
    assert names == {"Alpha", "Beta"}


def test_list_tasks_excludes_deleted_tasks(executor):
    owner = "list-test-owner-delete"
    tid = executor.start_workflow("Deleteme", [], owner_sub=owner)["task_id"]
    assert tid in {item["task_id"] for item in executor.list_tasks(owner_sub=owner)}

    executor.delete_task(tid, owner_sub=owner)
    assert executor.list_tasks(owner_sub=owner) == []
