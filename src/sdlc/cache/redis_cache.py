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


class _RedisStore(StateStore):
    def __init__(self, url: str, token: str) -> None:
        self._client = Redis(url=url, token=token)

    def save(self, task_id: str, state: SDLCState) -> None:
        payload = json.dumps(state_to_dict(state), cls=_SafeEncoder)
        self._client.set(task_id, payload, ex=TTL_SECONDS)

    def load(self, task_id: str) -> Optional[SDLCState]:
        raw = self._client.get(task_id)
        if not raw:
            return None
        return state_from_dict(json.loads(raw))

    def delete(self, task_id: str) -> None:
        self._client.delete(task_id)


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


def is_redis_backed() -> bool:
    return isinstance(_store(), _RedisStore)