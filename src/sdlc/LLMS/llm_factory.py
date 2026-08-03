"""Lightweight LLM provider abstraction.

Nodes depend only on this interface so providers (Gemini, Groq, ...) can be
swapped via configuration. The core SDK language-model classes already provide
``invoke`` and ``with_structured_output``; we add thin factories to construct
and cache them, and an internal ``validate`` helper.
"""
from __future__ import annotations

from typing import Literal, Optional

from langchain_core.language_models.chat_models import BaseChatModel

ProviderName = Literal["gemini", "groq"]


def build_llm(
    provider: ProviderName,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    user_controls_input: Optional[dict] = None,
) -> BaseChatModel:
    """Construct a chat model for the given provider (imports providers lazily)."""
    if provider == "gemini":
        from src.sdlc.LLMS.gemini_llm import GeminiLLM

        llm = GeminiLLM(
            user_controls_input=user_controls_input,
            model=model,
            api_key=api_key,
        )
        return llm.get_gemini_model()
    if provider == "groq":
        from src.sdlc.LLMS.groq_llm import GroqLLM

        llm = GroqLLM(
            user_controls_input=user_controls_input,
            model=model,
            api_key=api_key,
        )
        return llm.get_groq_model()

    raise ValueError(f"Unsupported LLM provider: {provider!r}")