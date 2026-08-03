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
    google_client_id: str = field(default_factory=lambda: os.getenv("GOOGLE_CLIENT_ID", ""))
    google_client_secret: str = field(default_factory=lambda: os.getenv("GOOGLE_CLIENT_SECRET", ""))
    google_redirect_uri: str = field(
        default_factory=lambda: os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/callback")
    )
    session_ttl_seconds: int = field(
        default_factory=lambda: int(os.getenv("SESSION_TTL_SECONDS", "2592000"))
    )
    frontend_url: str = field(default_factory=lambda: os.getenv("FRONTEND_URL", "http://localhost:3000"))
    cookie_secure: bool = field(
        default_factory=lambda: os.getenv("COOKIE_SECURE", "false").lower() in {"1", "true", "yes"}
    )
    github_client_id: str = field(default_factory=lambda: os.getenv("GITHUB_CLIENT_ID", ""))
    github_client_secret: str = field(default_factory=lambda: os.getenv("GITHUB_CLIENT_SECRET", ""))
    github_redirect_uri: str = field(
        default_factory=lambda: os.getenv(
            "GITHUB_REDIRECT_URI", "http://localhost:8000/api/v1/integrations/github/callback"
        )
    )
    mock_github_mcp: bool = field(
        default_factory=lambda: os.getenv("MOCK_GITHUB_MCP", "false").lower() in {"1", "true", "yes"}
    )
    mock_sandbox: bool = field(
        default_factory=lambda: os.getenv("MOCK_SANDBOX", "false").lower() in {"1", "true", "yes"}
    )
    google_api_key: str = field(default_factory=lambda: os.getenv("GOOGLE_API_KEY", ""))
    otel_service_name: str = field(
        default_factory=lambda: os.getenv("OTEL_SERVICE_NAME", "sdlc-automation-platform")
    )
    otel_exporter_otlp_endpoint: str = field(
        default_factory=lambda: os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    )
    otel_console_export: bool = field(
        default_factory=lambda: os.getenv("OTEL_CONSOLE_EXPORT", "false").lower() in {"1", "true", "yes"}
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()