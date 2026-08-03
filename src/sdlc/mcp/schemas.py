"""Request/response schemas for the GitHub integration routes (docs/API.md §4)."""
from __future__ import annotations

from pydantic import BaseModel


class GithubConnectInput(BaseModel):
    code: str


class GithubRepo(BaseModel):
    full_name: str
    name: str
    owner: str
    private: bool = False
    default_branch: str = "main"


class GithubStatus(BaseModel):
    connected: bool
    username: str | None = None


class GithubRepoList(BaseModel):
    repos: list[GithubRepo]
