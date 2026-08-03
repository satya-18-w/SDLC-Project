"""Embedding backends for long-term memory retrieval (docs/MEMORY.md §3-5).

Mirrors the `MockLLM`/`FakeGitHubToolCaller`/`LocalSubprocessSandbox`
convention: a real provider (Gemini) plus a deterministic offline mock so the
app stays runnable under `MOCK_LLM=1` with no API key.
"""
from __future__ import annotations

import hashlib
import math
from typing import Protocol


class Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...


class GeminiEmbedder:
    """Real semantic embeddings via Google's `text-embedding-004`."""

    def __init__(self, api_key: str, model: str = "models/text-embedding-004") -> None:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        self._client = GoogleGenerativeAIEmbeddings(model=model, google_api_key=api_key)

    def embed(self, text: str) -> list[float]:
        return self._client.embed_query(text)


class MockEmbedder:
    """Deterministic, dependency-free stand-in for `MOCK_LLM=1` / offline tests.

    Not semantically meaningful (just a hash spread over a fixed-size vector)
    but stable and cheap - enough to exercise the write/retrieve/rank pipeline
    without a real API key.
    """

    DIM = 128

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.DIM
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        for i, byte in enumerate(digest):
            vec[i % self.DIM] += byte / 255.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
