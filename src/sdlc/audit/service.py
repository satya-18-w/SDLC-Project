"""Read/write helpers for the append-only audit log (docs/SECURITY.md §8).

Two write paths, matching the rest of the codebase's DI-vs-standalone split
(see `mcp/connection.py::resolve_github_token`, `memory/service.py`):

- `write_audit_event(db, ...)` - for FastAPI routes that already have a
  request-scoped `Session` via `Depends(get_db)`.
- `record_audit_event(...)` - for callers with no DI session (graph
  nodes/executor), opens and closes its own session, best-effort (a logging
  failure must never break the SDLC pipeline it's observing).
"""
from __future__ import annotations

import json
from typing import Any

from loguru import logger
from sqlalchemy.orm import Session

from src.sdlc.INFRA.models import AuditLog


def write_audit_event(
    db: Session,
    *,
    owner_sub: str,
    event_type: str,
    task_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            owner_sub=owner_sub,
            event_type=event_type,
            task_id=task_id,
            detail=json.dumps(detail or {}, default=str),
        )
    )
    db.commit()


def record_audit_event(
    *,
    owner_sub: str,
    event_type: str,
    task_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    from src.sdlc.INFRA.db import get_sessionmaker

    try:
        db = get_sessionmaker()()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Audit log: could not open a DB session for {event_type!r}: {e}")
        return
    try:
        write_audit_event(db, owner_sub=owner_sub, event_type=event_type, task_id=task_id, detail=detail)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Audit log: failed to record {event_type!r}: {e}")
    finally:
        db.close()


def list_audit_events(db: Session, *, owner_sub: str, limit: int = 100) -> list[dict[str, Any]]:
    rows = (
        db.query(AuditLog)
        .filter_by(owner_sub=owner_sub)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": row.id,
            "event_type": row.event_type,
            "task_id": row.task_id,
            "detail": json.loads(row.detail or "{}"),
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


def audit_event_counts(db: Session, *, owner_sub: str) -> dict[str, int]:
    """Event-type totals for the current user - the "activity at a glance"
    part of the Observability panel (docs/BLUEPRINT_V3.md §7.1)."""
    from sqlalchemy import func

    rows = (
        db.query(AuditLog.event_type, func.count(AuditLog.id))
        .filter(AuditLog.owner_sub == owner_sub)
        .group_by(AuditLog.event_type)
        .all()
    )
    return {event_type: count for event_type, count in rows}
