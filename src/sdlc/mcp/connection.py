"""Resolves a user's stored GitHub connection (docs/SECURITY.md §3: the MCP
transport only ever uses the owning user's token, decrypted just-in-time)."""
from __future__ import annotations

from loguru import logger

from src.sdlc.INFRA.db import get_sessionmaker
from src.sdlc.INFRA.encryption import get_encryptor
from src.sdlc.INFRA.models import User


def resolve_github_token(owner_sub: str) -> str | None:
    """Returns the decrypted GitHub token for this user, or None if they have
    no GitHub connection. Called from inside a graph node (not through
    FastAPI's `Depends(get_db)`), so any DB-layer problem here is caught and
    treated the same as "not connected" — GitHub features degrade gracefully
    rather than breaking the core SDLC pipeline."""
    try:
        db = get_sessionmaker()()
    except Exception:  # noqa: BLE001
        logger.warning("GitHub token lookup: could not open a DB session")
        return None
    try:
        user = db.query(User).filter_by(sub=owner_sub).one_or_none()
        if user is None:
            return None
        account = next((a for a in user.oauth_accounts if a.provider == "github"), None)
        if account is None or not account.access_token:
            return None
        return get_encryptor().decrypt(account.access_token)
    except Exception:  # noqa: BLE001
        logger.warning(f"GitHub token lookup failed for owner_sub={owner_sub!r}")
        return None
    finally:
        db.close()
