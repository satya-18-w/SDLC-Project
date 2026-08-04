"""ORM models for identity, ownership, and long-term memory (see
docs/AUTH.md, docs/MEMORY.md).

Column shapes intentionally stay portable across SQLite (dev/test) and
Postgres (prod) rather than using Postgres-only types - see `MemoryFact`
below for how that applies to embeddings specifically.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.sdlc.INFRA.db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    sub: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    picture: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    oauth_accounts: Mapped[list["OAuthAccount"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class OAuthAccount(Base):
    __tablename__ = "user_oauth_accounts"
    __table_args__ = (UniqueConstraint("provider", "provider_uid", name="uq_provider_account"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(32), default="google")
    provider_uid: Mapped[str] = mapped_column(String(255))
    access_token: Mapped[str | None] = mapped_column(String(4096), nullable=True)  # encrypted
    refresh_token: Mapped[str | None] = mapped_column(String(4096), nullable=True)  # encrypted
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="oauth_accounts")


class UserSession(Base):
    """Named `UserSession` (not `Session`) to avoid clashing with
    `sqlalchemy.orm.Session`."""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped[User] = relationship(back_populates="sessions")


class Project(Base):
    """Owning container for SDLC runs; `github_repo` set once GitHub MCP
    (Phase 2) is wired up."""

    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
    github_repo: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MemoryFact(Base):
    """A long-term "fact" (decision/convention/lesson/warning) extracted from
    a node's output, embedded for similarity retrieval (docs/MEMORY.md §3).

    Scoped by `(owner_sub, project_name)` rather than a `projects.id` FK —
    nodes only carry `owner_sub`/`project_name` in `SDLCState`, and adding a
    formal `Project` row lookup from inside graph nodes isn't worth the extra
    coupling for what's otherwise a simple scoping key. `embedding` is stored
    as a JSON-encoded float list rather than a native pgvector column so this
    table stays portable across SQLite (dev/test) and Postgres (prod) as-is;
    a real high-volume deployment should add a pgvector column + HNSW index
    and switch retrieval from the in-Python cosine scan in
    `memory/service.py` to an indexed `ORDER BY embedding <=>` query.
    """

    __tablename__ = "memory_facts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_sub: Mapped[str] = mapped_column(String(255), index=True)
    project_name: Mapped[str] = mapped_column(String(255), index=True)
    thread_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    fact_type: Mapped[str] = mapped_column(String(32))  # decision | convention | lesson | warning
    node: Mapped[str] = mapped_column(String(64))
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[str] = mapped_column(Text)  # JSON-encoded list[float]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class McpConnection(Base):
    """A user-configured connection to a `user_configurable=True` server in
    `mcp/registry.py` (docs/BLUEPRINT_V3.md §7.2) — e.g. Slack, Postgres,
    Filesystem. `credentials` is a Fernet-encrypted JSON blob of
    `{credential_field_key: value}`, decrypted only just-in-time by
    `mcp/connections.py` for a single tool call, mirroring how
    `OAuthAccount.access_token` is handled."""

    __tablename__ = "mcp_connections"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    server_type: Mapped[str] = mapped_column(String(32), index=True)  # registry key, e.g. "slack"
    name: Mapped[str] = mapped_column(String(255))
    credentials: Mapped[str] = mapped_column(Text)  # encrypted JSON
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class DockerRegistryConnection(Base):
    """A user's credentials for a container registry (docs/BLUEPRINT_V3.md
    §7.3) — Docker Hub or GHCR. One connection per `(owner, registry)`:
    reconnecting the same registry replaces the stored credentials rather
    than creating a duplicate row. `token` is Fernet-encrypted, same pattern
    as `OAuthAccount.access_token` and `McpConnection.credentials`."""

    __tablename__ = "docker_registry_connections"
    __table_args__ = (UniqueConstraint("owner_id", "registry", name="uq_owner_registry"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    registry: Mapped[str] = mapped_column(String(16))  # "dockerhub" | "ghcr"
    username: Mapped[str] = mapped_column(String(255))
    token: Mapped[str] = mapped_column(Text)  # encrypted
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AuditLog(Base):
    """Append-only trail of security-relevant events (docs/SECURITY.md §8):
    review decisions, GitHub publishes, artifact downloads, and auth events.
    Never write raw secrets/tokens/code into `detail` - it's for decisions
    and outcomes, not payloads."""

    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_sub: Mapped[str] = mapped_column(String(255), index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    task_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    detail: Mapped[str] = mapped_column(Text, default="{}")  # JSON-encoded
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
