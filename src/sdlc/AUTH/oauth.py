"""Google OAuth2 / OIDC client (PKCE) — see docs/AUTH.md.

The network-touching methods (`exchange_code`, `verify_id_token`) are thin,
separately-overridable seams so tests can substitute fakes instead of
hitting Google, matching the project's `MOCK_LLM=1` "run fully offline"
philosophy.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx

AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"


@dataclass(frozen=True)
class PKCEPair:
    verifier: str
    challenge: str


def generate_pkce_pair() -> PKCEPair:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return PKCEPair(verifier=verifier, challenge=challenge)


def generate_opaque_token() -> str:
    """Used for both the CSRF `state` and the OIDC `nonce`."""
    return secrets.token_urlsafe(24)


class GoogleOAuthClient:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri

    def build_authorization_url(self, *, state: str, nonce: str, code_challenge: str) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "access_type": "offline",
            "prompt": "consent",
        }
        return f"{AUTHORIZATION_ENDPOINT}?{urlencode(params)}"

    def exchange_code(self, *, code: str, code_verifier: str) -> dict[str, Any]:
        """Exchange the authorization code for tokens (incl. `id_token`)."""
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "code_verifier": code_verifier,
            "grant_type": "authorization_code",
            "redirect_uri": self.redirect_uri,
        }
        response = httpx.post(TOKEN_ENDPOINT, data=data, timeout=10.0)
        response.raise_for_status()
        return response.json()

    def verify_id_token(self, id_token: str, *, nonce: str) -> dict[str, Any]:
        """Verify signature/iss/aud, then check the nonce we generated.

        Delegates signature + iss/aud verification to `google-auth`, which
        fetches and caches Google's JWKS itself.
        """
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token as google_id_token

        claims = google_id_token.verify_oauth2_token(
            id_token, google_requests.Request(), audience=self.client_id
        )
        if claims.get("nonce") != nonce:
            raise ValueError("OIDC nonce mismatch")
        return claims
