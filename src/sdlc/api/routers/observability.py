"""Combined usage + audit + tracing-config summary for the Settings >
Integrations "Observability" card (docs/BLUEPRINT_V3.md §7.1).

No new instrumentation - this just surfaces what Phase 6 already collects
(LLM usage, the audit log) plus whether a real OTel collector is configured,
since the app itself doesn't render trace waterfalls - that's what an
external collector (Honeycomb/Grafana/Jaeger) is for.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.sdlc.api.config import Settings, get_settings
from src.sdlc.audit.service import audit_event_counts, list_audit_events
from src.sdlc.AUTH.deps import require_user
from src.sdlc.INFRA.db import get_db
from src.sdlc.INFRA.models import User
from src.sdlc.observability.cost import GLOBAL_USAGE

router = APIRouter(prefix="/api/v1/observability", tags=["observability"])


@router.get("/summary", summary="Combined LLM usage, audit activity, and tracing config status")
def get_summary(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return {
        "usage": GLOBAL_USAGE.snapshot(),
        "audit": {
            "by_event_type": audit_event_counts(db, owner_sub=user.sub),
            "recent": list_audit_events(db, owner_sub=user.sub, limit=10),
        },
        "tracing": {
            "service_name": settings.otel_service_name,
            "otlp_endpoint_configured": bool(settings.otel_exporter_otlp_endpoint),
            "console_export_enabled": settings.otel_console_export,
        },
    }
