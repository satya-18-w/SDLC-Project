"""SQLAlchemy engine/session wiring for the auth + long-term persistence layer.

Defaults to a local SQLite file so the app runs with zero external
dependencies in dev/test; set ``DATABASE_URL`` to point at Postgres in
staging/production (the ORM models are dialect-agnostic).
"""
from __future__ import annotations

import os
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def _database_url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///./sdlc.db")


@lru_cache
def get_engine():
    url = _database_url()
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


@lru_cache
def get_sessionmaker() -> sessionmaker:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def init_db() -> None:
    """Create all tables that don't exist yet (dev/test convenience).

    Production Postgres deployments should manage schema via versioned
    migrations instead; this call stays additive and non-destructive either
    way. Includes `memory_facts` (docs/MEMORY.md) - stored portably as a
    JSON-encoded embedding column rather than a native pgvector column, see
    `INFRA/models.py::MemoryFact` for why.
    """
    from src.sdlc.INFRA import models  # noqa: F401 - registers models on Base

    Base.metadata.create_all(bind=get_engine())


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a request-scoped session."""
    db = get_sessionmaker()()
    try:
        yield db
    finally:
        db.close()
