"""Application configuration loaded from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    app_name: str = "SDLC Automation Platform"
    version: str = "0.1.0"
    llm_provider: str = field(
        default_factory=lambda: os.getenv("LLM_PROVIDER", "groq")
    )
    llm_model: str = field(
        default_factory=lambda: os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
    )
    llm_api_key: str = field(
        default_factory=lambda: os.getenv("LLM_API_KEY", "") or os.getenv("GROQ_API_KEY", "")
    )
    mock_llm: bool = field(
        default_factory=lambda: os.getenv("MOCK_LLM", "false").lower() in {"1", "true", "yes"}
    )
    artifacts_root: str = field(
        default_factory=lambda: os.getenv("ARTIFACTS_ROOT", "artifacts")
    )
    cors_origins: list[str] = field(
        default_factory=lambda: [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",")]
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()