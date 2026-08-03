"""Session cookie handling + the `require_user` FastAPI dependency (docs/AUTH.md)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from src.sdlc.INFRA.db import get_db
from src.sdlc.INFRA.models import OAuthAccount, User, UserSession

SESSION_COOKIE = "sdlc_session"
OAUTH_PENDING_COOKIE = "sdlc_oauth_pending"
GITHUB_OAUTH_PENDING_COOKIE = "sdlc_github_oauth_pending"


class SessionService:
    """DB-backed session issuance/validation; the cookie only ever carries an
    opaque session id, never a self-contained token."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_user(self, *, sub: str, email: str, name: str | None, picture: str | None) -> User:
        account = (
            self.db.query(OAuthAccount)
            .filter_by(provider="google", provider_uid=sub)
            .one_or_none()
        )
        if account is not None:
            user = account.user
            user.email, user.name, user.picture = email, name, picture
            self.db.commit()
            return user

        user = User(sub=sub, email=email, name=name, picture=picture)
        self.db.add(user)
        self.db.flush()
        self.db.add(OAuthAccount(user_id=user.id, provider="google", provider_uid=sub))
        self.db.commit()
        return user

    def create_session(self, user: User, ttl_seconds: int) -> UserSession:
        session = UserSession(
            user_id=user.id,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds),
        )
        self.db.add(session)
        self.db.commit()
        return session

    def get_active(self, session_id: str, *, ttl_seconds: int | None = None) -> UserSession | None:
        session = self.db.get(UserSession, session_id)
        if session is None or session.revoked:
            return None
        now = datetime.now(timezone.utc)
        if session.expires_at.replace(tzinfo=timezone.utc) < now:
            return None
        if ttl_seconds:
            session.expires_at = now + timedelta(seconds=ttl_seconds)
            self.db.commit()
        return session

    def revoke(self, session_id: str) -> None:
        session = self.db.get(UserSession, session_id)
        if session is not None:
            session.revoked = True
            self.db.commit()


def require_user(request: Request, db: Session = Depends(get_db)) -> User:
    session_id = request.cookies.get(SESSION_COOKIE)
    if not session_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    session = SessionService(db).get_active(session_id)
    if session is None:
        raise HTTPException(status_code=401, detail="Session expired")
    return session.user
