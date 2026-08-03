"""GitHub integration routes (docs/API.md §4, docs/GITHUB_MCP.md §4)."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.sdlc.api.config import Settings, get_settings
from src.sdlc.api.dependencies import get_github_tool_caller
from src.sdlc.AUTH.deps import require_user
from src.sdlc.INFRA.db import get_db
from src.sdlc.INFRA.encryption import get_encryptor
from src.sdlc.INFRA.models import OAuthAccount, User
from src.sdlc.mcp.client import ToolCaller
from src.sdlc.mcp.github_oauth import GitHubOAuthClient
from src.sdlc.mcp.schemas import GithubConnectInput, GithubRepo, GithubRepoList, GithubStatus

router = APIRouter(prefix="/api/v1/integrations/github", tags=["integrations"])


def _github_account(db: Session, user: User) -> OAuthAccount | None:
    return db.query(OAuthAccount).filter_by(user_id=user.id, provider="github").one_or_none()


@router.post("/connect", response_model=GithubStatus, summary="Exchange a GitHub OAuth code and connect the account")
def connect(
    body: GithubConnectInput,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GithubStatus:
    client = GitHubOAuthClient(settings.github_client_id, settings.github_client_secret)
    try:
        tokens = client.exchange_code(body.code)
    except Exception as e:  # noqa: BLE001 - surface as a client-facing error, not a 500
        raise HTTPException(status_code=400, detail=f"GitHub OAuth exchange failed: {e}")

    access_token = tokens.get("access_token")
    if not access_token:
        raise HTTPException(status_code=400, detail="GitHub did not return an access token")

    username = None
    try:
        profile = client.get_authenticated_user(access_token)
        username = profile.get("login")
    except Exception:  # noqa: BLE001 - connection still succeeds without the username
        pass

    encrypted = get_encryptor().encrypt(access_token)
    account = _github_account(db, user)
    if account is None:
        account = OAuthAccount(user_id=user.id, provider="github", provider_uid=username or user.sub)
        db.add(account)
    account.access_token = encrypted
    db.commit()

    return GithubStatus(connected=True, username=username)


@router.get("/status", response_model=GithubStatus, summary="GitHub connection status")
def status(user: User = Depends(require_user), db: Session = Depends(get_db)) -> GithubStatus:
    account = _github_account(db, user)
    if account is None:
        return GithubStatus(connected=False)
    return GithubStatus(connected=True, username=account.provider_uid)


@router.get("/repos", response_model=GithubRepoList, summary="List repositories via GitHub MCP")
def list_repos(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    tool_caller: ToolCaller = Depends(get_github_tool_caller),
) -> GithubRepoList:
    account = _github_account(db, user)
    if account is None or not account.access_token:
        raise HTTPException(status_code=400, detail="GitHub is not connected")

    token = get_encryptor().decrypt(account.access_token)
    result = asyncio.run(
        tool_caller.call_tool(
            "github", "list_repositories", {}, env_overrides={"GITHUB_PERSONAL_ACCESS_TOKEN": token}
        )
    )
    if not result.ok:
        raise HTTPException(status_code=503, detail=f"GitHub MCP call failed: {result.error}")

    repos = []
    for repo in result.data or []:
        full_name = repo["full_name"]
        owner, _, name = full_name.rpartition("/")
        repos.append(GithubRepo(full_name=full_name, name=name, owner=owner, **{
            k: v for k, v in repo.items() if k != "full_name"
        }))
    return GithubRepoList(repos=repos)


@router.delete("", status_code=204, summary="Revoke the GitHub connection")
def revoke(user: User = Depends(require_user), db: Session = Depends(get_db)) -> None:
    account = _github_account(db, user)
    if account is not None:
        db.delete(account)
        db.commit()
