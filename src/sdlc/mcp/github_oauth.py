"""GitHub OAuth App code exchange (docs/GITHUB_MCP.md §4) — separate from the
Google OIDC login flow in `AUTH/oauth.py`. Standard OAuth (no OIDC/PKCE):
GitHub returns an opaque access token, no id_token to verify."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import httpx

AUTHORIZATION_ENDPOINT = "https://github.com/login/oauth/authorize"
TOKEN_ENDPOINT = "https://github.com/login/oauth/access_token"
USER_ENDPOINT = "https://api.github.com/user"


class GitHubOAuthClient:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str | None = None) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri

    def build_authorization_url(self, *, state: str) -> str:
        params = {
            "client_id": self.client_id,
            "scope": "repo",
            "state": state,
        }
        if self.redirect_uri:
            params["redirect_uri"] = self.redirect_uri
        return f"{AUTHORIZATION_ENDPOINT}?{urlencode(params)}"

    def exchange_code(self, code: str) -> dict[str, Any]:
        response = httpx.post(
            TOKEN_ENDPOINT,
            data={"client_id": self.client_id, "client_secret": self.client_secret, "code": code},
            headers={"Accept": "application/json"},
            timeout=10.0,
        )
        response.raise_for_status()
        body = response.json()
        if "error" in body:
            raise ValueError(f"GitHub OAuth error: {body.get('error_description', body['error'])}")
        return body

    def get_authenticated_user(self, access_token: str) -> dict[str, Any]:
        response = httpx.get(
            USER_ENDPOINT,
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"},
            timeout=10.0,
        )
        response.raise_for_status()
        return response.json()
