"""LLM usage tracking (docs/SECURITY.md §7) — log-only, process-wide.

Scoped down from "per-user LLM call budget" to global tracking: nodes call
`self.llm.invoke(prompt)` with no `owner_sub` in scope, and threading it
through every node's method signature just to attribute cost per user is a
moderate, invasive refactor for a limit nobody's hit yet. Revision
guardrails (`MAX_REVISIONS`) already bound worst-case cost per run
regardless. This wraps the shared LLM instance to record aggregate
call/token estimates instead - visible via logs, OTel spans, and
`GET /api/v1/usage` - without enforcing anything.

Token counts are a rough `len(text) // 4` heuristic, not a real tokenizer -
good enough for relative visibility, not for billing reconciliation.
"""
from __future__ import annotations

import threading
from typing import Any

from loguru import logger

from src.sdlc.observability.tracing import get_tracer

_tracer = get_tracer()

# Rough chars-per-token heuristic (no tokenizer dependency); fine for
# relative visibility, not for exact billing reconciliation.
_CHARS_PER_TOKEN = 4


class UsageStats:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.call_count = 0
        self.estimated_prompt_tokens = 0
        self.estimated_completion_tokens = 0

    def record(self, prompt_chars: int, completion_chars: int) -> None:
        with self._lock:
            self.call_count += 1
            self.estimated_prompt_tokens += prompt_chars // _CHARS_PER_TOKEN
            self.estimated_completion_tokens += completion_chars // _CHARS_PER_TOKEN

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return {
                "call_count": self.call_count,
                "estimated_prompt_tokens": self.estimated_prompt_tokens,
                "estimated_completion_tokens": self.estimated_completion_tokens,
            }


GLOBAL_USAGE = UsageStats()


class TrackedLLM:
    """Wraps a `BaseChatModel`-like object's `invoke`, delegating everything
    else (including `with_structured_output`) unchanged via `__getattr__`.

    Note: `with_structured_output(...)` returns a *different* invoker object
    that bypasses this wrapper, so structured-output calls (e.g. user-story
    generation) aren't counted - an accepted gap for a log-only, best-effort
    tracker rather than a reason to wrap that path too.
    """

    def __init__(self, llm: Any, stats: UsageStats = GLOBAL_USAGE) -> None:
        self._llm = llm
        self._stats = stats

    def invoke(self, prompt: Any, *args: Any, **kwargs: Any) -> Any:
        prompt_text = prompt if isinstance(prompt, str) else str(prompt)
        with _tracer.start_as_current_span(
            "llm.invoke", attributes={"llm.prompt_chars": len(prompt_text)}
        ) as span:
            response = self._llm.invoke(prompt, *args, **kwargs)
            completion_text = str(getattr(response, "content", "") or "")
            span.set_attribute("llm.completion_chars", len(completion_text))

        self._stats.record(len(prompt_text), len(completion_text))
        logger.debug(f"LLM usage so far: {self._stats.snapshot()}")
        return response

    def __getattr__(self, name: str) -> Any:
        return getattr(self._llm, name)
