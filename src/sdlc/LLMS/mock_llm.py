"""Deterministic mock chat model for development and tests (no API keys needed).

Implements ``invoke`` and ``with_structured_output`` so the graph can run
fully offline. Controlled via ``MOCK_LLM=true`` in the environment.
"""
from __future__ import annotations

from typing import Any, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class MockLLM(BaseChatModel):
    """Returns canned, valid responses instead of calling a provider."""

    response_text: str = (
        "# Generated Project\n"
        "This is mock output used for offline development and tests.\n"
    )

    @property
    def _llm_type(self) -> str:
        return "mock"

    def _generate(self, messages: list[BaseMessage], stop: Optional[list[str]] = None, run_manager=None, **kwargs: Any):
        message = AIMessage(content=self.response_text)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def with_structured_output(self, schema, **kwargs):
        # Mock: try to build the requested schema from deterministic content.
        try:
            sample = {
                "user_stories": [
                    {
                        "id": 1,
                        "title": "Browse products",
                        "description": "As a customer, I want to browse products so that I can shop.",
                        "priority": 1,
                        "acceptance_criteria": "Products are listed with name and price.",
                    }
                ]
            }
            if hasattr(schema, "model_validate"):
                return _StructuredInvoker(schema.model_validate(sample))
            return _StructuredInvoker(schema(**sample))
        except Exception:
            return _StructuredInvoker(self.response_text)


class _StructuredInvoker:
    """Duck-typed invoker that always returns the pre-built structured result."""

    def __init__(self, result: Any) -> None:
        self._result = result

    def invoke(self, prompt: str, config: Optional[dict] = None) -> Any:
        return self._result