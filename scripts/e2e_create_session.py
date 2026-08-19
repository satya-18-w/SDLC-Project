"""Mint a real backend session for Playwright E2E tests (web/e2e/).


Creates an actual `User` + `UserSession` row against the backend's
configured `DATABASE_URL` — the same real DB the running `uvicorn` process
reads from — via `SessionService`, the exact same code path
`tests/test_api.py`'s `_authed_client()` uses. There is no mock-auth bypass
in the app itself (and shouldn't be); this script exists so browser tests
can attach a real, valid session cookie without driving a real Google OAuth
consent screen, which Playwright cannot do headlessly.

Usage: python3 scripts/e2e_create_session.py <sub> <email> <name>
Prints the session id to stdout (nothing else - callers capture it directly).
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")  # run from the repo root so `src.sdlc...` resolves

from src.sdlc.AUTH.deps import SessionService  # noqa: E402
from src.sdlc.INFRA.db import get_sessionmaker, init_db  # noqa: E402


def main() -> None:
    sub, email, name = sys.argv[1], sys.argv[2], sys.argv[3]
    init_db()
    db = get_sessionmaker()()
    try:
        svc = SessionService(db)
        user = svc.upsert_user(sub=sub, email=email, name=name, picture=None)
        session = svc.create_session(user, ttl_seconds=3600)
        print(session.id)
    finally:
        db.close()


if __name__ == "__main__":
    main()