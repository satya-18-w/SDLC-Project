# Authentication — Google OAuth2 / OIDC (FastAPI backend)

## 1. Overview

Google sign-in is handled entirely in FastAPI. Next.js reads the resulting
session cookie and treats the backend as the single identity boundary. No
Auth.js dependency is required on the frontend.

Flow:

```mermaid
sequenceDiagram
    participant U as User
    participant N as Next.js
    participant A as FastAPI
    participant G as Google

    U->>N: Click "Sign in with Google"
    N->>A: GET /auth/login
    A->>G: Redirect to Google (PKCE, state, nonce)
    U->>G: Approve consent
    G-->>A: GET /auth/callback?code&state
    A->>A: Exchange code for tokens (client_secret + code_verifier)
    A->>A: Verify id_token signature, iss, aud, nonce
    A->>A: Upsert user + oauth_account; create session row
    A-->>N: 302 with Set-Cookie: sdlc_session=...; HttpOnly; Secure
    N->>A: GET /api/v1/me (cookie)
    A-->>N: {sub, email, name, picture}
```

## 2. Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/auth/login` | 302 → Google authorization URL (PKCE) |
| GET | `/auth/callback` | Exchange code, verify, issue session cookie |
| POST | `/auth/logout` | Delete session row + clear cookie |
| GET | `/api/v1/me` | Current user profile (requires auth) |

## 3. Schema

```sql
CREATE TABLE users (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sub         TEXT UNIQUE NOT NULL,          -- Google subject
    email       TEXT UNIQUE NOT NULL,
    name        TEXT,
    picture     TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE user_oauth_accounts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID REFERENCES users(id) ON DELETE CASCADE,
    provider        TEXT NOT NULL DEFAULT 'google',
    provider_uid    TEXT NOT NULL,
    access_token    TEXT,                      -- encrypted
    refresh_token   TEXT,                      -- encrypted
    expires_at      TIMESTAMPTZ,
    UNIQUE (provider, provider_uid)
);

CREATE TABLE sessions (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked    BOOLEAN NOT NULL DEFAULT false
);
```

## 4. Token & Session Strategy

- **Access:** short-lived JWT (`user.sub`, `user.email`, `exp`) embedded in the
  session row for server-side API checks.
- **Session cookie:** `sdlc_session=<session_id>` — random UUID stored in
  `sessions`; `HttpOnly`, `Secure`, `SameSite=Lax`, 30-day expiry.
- Refresh is implicit: rotating `expires_at` on session use; Google refresh token
  (encrypted) only used to mint new Google tokens.

## 5. `require_user` Dependency

```python
def require_user(
    request: Request,
    session_store: SessionStore = Depends(get_session_store),
) -> User:
    session_id = request.cookies.get(SESSION_COOKIE)
    if not session_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    session = session_store.get_active(session_id)
    if session is None:
        raise HTTPException(status_code=401, detail="Session expired")
    return session.user
```

Every workflow / integration route declares `Depends(require_user)`.

## 6. Ownership Scoping

- `task_id` becomes `"{user.sub}:{uuid}"` — the executor and `StateStore` key off
  this namespace so users can never read or resume another user's workflow.
- Artifacts and GitHub connections are stored under the same ownership namespace.
- `submit_review`, `get_updated_state`, `download_artifact` must verify the
  requesting user owns the `task_id`.

## 7. Config (env)

```
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/callback
SESSION_TTL_SECONDS=2592000
```

Store the client secret in the encrypted secrets layer (see `SECURITY.md`).
