"""Google OAuth2/OIDC endpoints + the authenticated profile route (docs/AUTH.md)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from src.sdlc.api.config import Settings, get_settings
from src.sdlc.api.rate_limit import limiter
from src.sdlc.audit.service import write_audit_event
from src.sdlc.AUTH.deps import OAUTH_PENDING_COOKIE, SESSION_COOKIE, SessionService, require_user
from src.sdlc.AUTH.oauth import GoogleOAuthClient, generate_opaque_token, generate_pkce_pair
from src.sdlc.AUTH.schemas import UserProfile
from src.sdlc.INFRA.db import get_db
from src.sdlc.INFRA.models import User

router = APIRouter(tags=["auth"])


def _oauth_client(settings: Settings) -> GoogleOAuthClient:
    return GoogleOAuthClient(
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        redirect_uri=settings.google_redirect_uri,
    )


@router.get("/auth/login", summary="Redirect to Google's OAuth consent screen")
@limiter.limit("10/minute")
def login(request: Request, settings: Settings = Depends(get_settings)) -> RedirectResponse:
    state = generate_opaque_token()
    nonce = generate_opaque_token()
    pkce = generate_pkce_pair()

    url = _oauth_client(settings).build_authorization_url(
        state=state, nonce=nonce, code_challenge=pkce.challenge
    )
    response = RedirectResponse(url, status_code=302)
    response.set_cookie(
        OAUTH_PENDING_COOKIE,
        json.dumps({"state": state, "nonce": nonce, "code_verifier": pkce.verifier}),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=600,
    )
    return response


@router.get("/auth/callback", summary="Google OAuth callback")
@limiter.limit("10/minute")
def callback(
    request: Request,
    code: str,
    state: str,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    pending_raw = request.cookies.get(OAUTH_PENDING_COOKIE)
    if not pending_raw:
        raise HTTPException(status_code=400, detail="Missing or expired OAuth attempt")
    pending = json.loads(pending_raw)
    if state != pending.get("state"):
        raise HTTPException(status_code=400, detail="Invalid state (possible CSRF)")

    client = _oauth_client(settings)
    tokens = client.exchange_code(code=code, code_verifier=pending["code_verifier"])
    claims = client.verify_id_token(tokens["id_token"], nonce=pending["nonce"])

    user: User = SessionService(db).upsert_user(
        sub=claims["sub"],
        email=claims["email"],
        name=claims.get("name"),
        picture=claims.get("picture"),
    )
    session = SessionService(db).create_session(user, settings.session_ttl_seconds)
    write_audit_event(db, owner_sub=user.sub, event_type="login")

    response = RedirectResponse(f"{settings.frontend_url}/dashboard", status_code=302)
    response.delete_cookie(OAUTH_PENDING_COOKIE)
    response.set_cookie(
        SESSION_COOKIE,
        session.id,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_seconds,
    )
    return response


@router.post("/auth/logout", status_code=204, summary="Revoke the current session")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    session_id = request.cookies.get(SESSION_COOKIE)
    if session_id:
        session = SessionService(db).get_active(session_id)
        if session is not None:
            write_audit_event(db, owner_sub=session.user.sub, event_type="logout")
        SessionService(db).revoke(session_id)
    response.delete_cookie(SESSION_COOKIE)


@router.get("/api/v1/me", response_model=UserProfile, summary="Current authenticated user")
def me(user: User = Depends(require_user)) -> UserProfile:
    return UserProfile(sub=user.sub, email=user.email, name=user.name, picture=user.picture)
