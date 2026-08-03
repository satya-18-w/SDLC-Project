"""Read access to the current user's audit trail (docs/SECURITY.md §8)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.sdlc.audit.service import list_audit_events
from src.sdlc.AUTH.deps import require_user
from src.sdlc.INFRA.db import get_db
from src.sdlc.INFRA.models import User

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get("", summary="List the current user's recent audit events")
def list_events(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict:
    return {"items": list_audit_events(db, owner_sub=user.sub)}
