"""Pydantic response shapes for the auth API."""
from __future__ import annotations

from pydantic import BaseModel


class UserProfile(BaseModel):
    sub: str
    email: str
    name: str | None = None
    picture: str | None = None
