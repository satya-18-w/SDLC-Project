"""FastAPI application factory for the SDLC Automation Platform."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from src.sdlc.api.config import get_settings
from src.sdlc.api.rate_limit import limiter
from src.sdlc.api.routers import (
    audit,
    auth,
    docker_publish,
    integrations,
    mcp_connections,
    observability,
    usage,
    workflow,
)
from src.sdlc.INFRA.db import init_db
from src.sdlc.observability.tracing import setup_tracing


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info(f"Starting {settings.app_name} v{settings.version} (provider={settings.llm_provider})")
    init_db()
    yield
    logger.info("Shutting down.")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description="AI-powered Software Development Lifecycle automation via LangGraph.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # Called here (app-creation time), not in `lifespan`: `set_tracer_provider`
    # is a one-shot process-global call, and `create_app()` only runs once
    # per process even though many tests import `app` from this module.
    setup_tracing(app, settings)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": "Internal server error", "error": str(exc)},
        )

    @app.get("/health", tags=["meta"], summary="Liveness probe")
    def health() -> dict:
        return {"status": "ok", "app": settings.app_name, "version": settings.version}

    app.include_router(auth.router)
    app.include_router(integrations.router)
    app.include_router(mcp_connections.router)
    app.include_router(docker_publish.router)
    app.include_router(workflow.router)
    app.include_router(audit.router)
    app.include_router(usage.router)
    app.include_router(observability.router)
    return app


app = create_app()