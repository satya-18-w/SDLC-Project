"""Tests for the LLM usage tracker (docs/SECURITY.md §7 - log-only, global)."""
from __future__ import annotations

from src.sdlc.LLMS.mock_llm import MockLLM
from src.sdlc.observability.cost import TrackedLLM, UsageStats


def test_tracked_llm_records_call_count_and_estimated_tokens():
    stats = UsageStats()
    tracked = TrackedLLM(MockLLM(), stats=stats)

    tracked.invoke("x" * 40)  # 40 prompt chars

    snapshot = stats.snapshot()
    assert snapshot["call_count"] == 1
    assert snapshot["estimated_prompt_tokens"] == 10  # 40 // 4
    assert snapshot["estimated_completion_tokens"] > 0


def test_tracked_llm_accumulates_across_calls():
    stats = UsageStats()
    tracked = TrackedLLM(MockLLM(), stats=stats)

    tracked.invoke("a" * 20)
    tracked.invoke("b" * 20)

    assert stats.snapshot()["call_count"] == 2


def test_tracked_llm_returns_the_real_response():
    tracked = TrackedLLM(MockLLM())
    response = tracked.invoke("hello")
    assert response.content  # MockLLM's canned response text


def test_tracked_llm_delegates_unknown_attributes():
    llm = MockLLM()
    tracked = TrackedLLM(llm)
    # with_structured_output isn't wrapped (see cost.py docstring) but must
    # still resolve to the real llm's bound method through the wrapper.
    bound = tracked.with_structured_output
    assert bound.__func__ is llm.with_structured_output.__func__
    assert bound.__self__ is llm


def test_usage_stats_are_independent_per_instance():
    a, b = UsageStats(), UsageStats()
    TrackedLLM(MockLLM(), stats=a).invoke("hi")
    assert a.snapshot()["call_count"] == 1
    assert b.snapshot()["call_count"] == 0
