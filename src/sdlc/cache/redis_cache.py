"""Redis-backed persistence for SDLC workflow state.

The module provides an in-memory fallback so the application can run in
development without a Redis server. If ``REDIS_URL``/``REDIS_TOKEN`` are
configured, state is persisted to Upstash Redis with a TTL; otherwise a simple
dict store is used.

Because Upstash ``redis`` often runs serverless, we keep the API synchronous
(*startswith*) for simplicity and correctness.
"""
from __future__ import annotations

import json
import os
from typing import Any, Optional

from dotenv import load_dotenv
from upstash_redis import Redis

from src.sdlc.STATE.state import (
    CustomEncoder,
    SDLCState,
    state_from_dict,
    state_to_dict,
)

load_dotenv()

TTL_SECONDS = int(os.getenv("REDIS_TTL_SECONDS", "86400"))


class StateStore:
    """Small interface so the rest of the app does not care where state lives."""

    def save(self, task_id: str, state: SDLCState) -> None:
        raise NotImplementedError

    def load(self, task_id: str) -> Optional[SDLCState]:
        raise NotImplementedError

    def delete(self, task_id: str) -> None:
        raise NotImplementedError

    def list_task_ids(self, owner_sub: str) -> list[str]:
        """Returns every live task_id namespaced `"{owner_sub}:..."` (docs/AUTH.md
        §6), for the "list my workflows" dashboard/sessions/artifacts views."""
        raise NotImplementedError


class _MemoryStore(StateStore):
    """Thread-safe in-memory store for local development / tests."""

    def __init__(self) -> None:
        self._data: dict[str, SDLCState] = {}

    def save(self, task_id: str, state: SDLCState) -> None:
        self._data[task_id] = state

    def load(self, task_id: str) -> Optional[SDLCState]:
        return self._data.get(task_id)

    def delete(self, task_id: str) -> None:
        self._data.pop(task_id, None)

    def list_task_ids(self, owner_sub: str) -> list[str]:
        prefix = f"{owner_sub}:"
        return [tid for tid in self._data if tid.startswith(prefix)]


class _RedisStore(StateStore):
    # A parallel per-owner index, since Upstash Redis has no "list keys by
    # prefix" that's safe to run in production (KEYS/SCAN over the whole
    # keyspace). Self-healing: `list_task_ids` prunes members whose task_id
    # key has already expired/been deleted, so a TTL expiry (which the SET
    # itself doesn't track per-member) doesn't leak a stale entry forever.
    _INDEX_PREFIX = "sdlc:owner_tasks:"

    def __init__(self, url: str, token: str) -> None:
        self._client = Redis(url=url, token=token)
        # `Redis(...)` only builds a lazy client - it never actually talks to
        # the server, so an unreachable Redis wouldn't surface until some
        # later, unguarded `.save()`/`.load()` call (a 500, not a graceful
        # fallback). Probe eagerly so `_build_store()`'s except-and-fall-back-
        # to-memory below actually catches "unreachable", not just "malformed
        # config" - matching what this module's docstring already promises.
        self._client.ping()

    def save(self, task_id: str, state: SDLCState) -> None:
        payload = json.dumps(state_to_dict(state), cls=_SafeEncoder)
        self._client.set(task_id, payload, ex=TTL_SECONDS)
        self._client.sadd(self._index_key(task_id), task_id)

    def load(self, task_id: str) -> Optional[SDLCState]:
        raw = self._client.get(task_id)
        if not raw:
            return None
        return state_from_dict(json.loads(raw))

    def delete(self, task_id: str) -> None:
        self._client.delete(task_id)
        self._client.srem(self._index_key(task_id), task_id)

    def list_task_ids(self, owner_sub: str) -> list[str]:
        index_key = f"{self._INDEX_PREFIX}{owner_sub}"
        members = self._client.smembers(index_key) or []
        live: list[str] = []
        for task_id in members:
            if self._client.get(task_id):
                live.append(task_id)
            else:
                self._client.srem(index_key, task_id)
        return live

    @classmethod
    def _index_key(cls, task_id: str) -> str:
        owner_sub = task_id.split(":", 1)[0]
        return f"{cls._INDEX_PREFIX}{owner_sub}"


class _SafeEncoder(json.JSONEncoder):
    """Defensive encoder that tolerates Pydantic models even if not normalised later."""

    def default(self, obj: Any) -> Any:
        if hasattr(obj, "model_dump"):
            return obj.model_dump()
        return super().default(obj)


_STORE: Optional[StateStore] = None


def _build_store() -> StateStore:
    url = os.getenv("REDIS_URL")
    token = os.getenv("REDIS_TOKEN")
    if url and token:
        try:
            return _RedisStore(url=url, token=token)
        except Exception:  # noqa: BLE001 - fall back to memory if Redis is unreachable
            return _MemoryStore()
    return _MemoryStore()


def _store() -> StateStore:
    global _STORE
    if _STORE is None:
        _STORE = _build_store()
    return _STORE


def save_state_to_store(task_id: str, state: SDLCState) -> None:
    _store().save(task_id, state)


def get_state_from_store(task_id: str) -> Optional[SDLCState]:
    return _store().load(task_id)


def delete_from_store(task_id: str) -> None:
    _store().delete(task_id)


def list_task_ids_from_store(owner_sub: str) -> list[str]:
    return _store().list_task_ids(owner_sub)


def is_redis_backed() -> bool:
    return isinstance(_store(), _RedisStore)