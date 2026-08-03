"""Process-wide LLM usage visibility (docs/SECURITY.md §7 - log-only, see
`observability/cost.py` for why this is global rather than per-user)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from src.sdlc.AUTH.deps import require_user
from src.sdlc.INFRA.models import User
from src.sdlc.observability.cost import GLOBAL_USAGE

router = APIRouter(prefix="/api/v1/usage", tags=["usage"])


@router.get("", summary="Process-wide estimated LLM usage")
def get_usage(user: User = Depends(require_user)) -> dict:
    return GLOBAL_USAGE.snapshot()
