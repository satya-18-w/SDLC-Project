"""Tests for the Redis/in-memory StateStore fallback (src/sdlc/cache/redis_cache.py).

Regression coverage for a real bug found while running the app live:
`_RedisStore.__init__` used to only construct the lazy `upstash_redis.Redis`
client without ever contacting the server, so an unreachable Redis never
triggered `_build_store()`'s except-and-fall-back-to-memory branch - the
failure instead surfaced later as an unguarded exception (a 500) from
whatever request first called `.save()`/`.load()`. Fixed by having
`_RedisStore.__init__` eagerly `.ping()` the server.
"""
from __future__ import annotations

import pytest

from src.sdlc.cache.redis_cache import _build_store, _MemoryStore, _RedisStore


def test_build_store_returns_memory_store_when_unset(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("REDIS_TOKEN", raising=False)
    assert isinstance(_build_store(), _MemoryStore)


def test_build_store_returns_memory_store_when_only_url_set(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "http://localhost:1")
    monkeypatch.delenv("REDIS_TOKEN", raising=False)
    assert isinstance(_build_store(), _MemoryStore)


def test_build_store_falls_back_to_memory_when_redis_unreachable(monkeypatch):
    """The actual regression: REDIS_URL/TOKEN both set, but nothing is
    listening - must degrade to _MemoryStore, not raise."""
    monkeypatch.setenv("REDIS_URL", "http://localhost:1")
    monkeypatch.setenv("REDIS_TOKEN", "fake-token")

    def _raise_ping(self):
        raise ConnectionError("Connection refused")

    monkeypatch.setattr("src.sdlc.cache.redis_cache.Redis.ping", _raise_ping)
    store = _build_store()
    assert isinstance(store, _MemoryStore)


def test_redis_store_init_raises_when_unreachable(monkeypatch):
    """Unit-level: the eager ping is what makes the fallback above possible -
    pin down that _RedisStore itself refuses to construct silently."""

    def _raise_ping(self):
        raise ConnectionError("Connection refused")

    monkeypatch.setattr("src.sdlc.cache.redis_cache.Redis.ping", _raise_ping)
    with pytest.raises(ConnectionError):
        _RedisStore(url="http://localhost:1", token="fake-token")


def test_redis_store_init_succeeds_when_reachable(monkeypatch):
    monkeypatch.setattr("src.sdlc.cache.redis_cache.Redis.ping", lambda self: "PONG")
    store = _RedisStore(url="http://localhost:1", token="fake-token")
    assert isinstance(store, _RedisStore)


def test_memory_store_save_load_delete_roundtrip():
    store = _MemoryStore()
    store.save("user1:sdlc-abc", {"project_name": "X"})
    assert store.load("user1:sdlc-abc") == {"project_name": "X"}
    store.delete("user1:sdlc-abc")
    assert store.load("user1:sdlc-abc") is None


def test_memory_store_list_task_ids_scoped_by_owner():
    store = _MemoryStore()
    store.save("user1:sdlc-a", {})
    store.save("user1:sdlc-b", {})
    store.save("user2:sdlc-c", {})
    assert set(store.list_task_ids("user1")) == {"user1:sdlc-a", "user1:sdlc-b"}
    assert store.list_task_ids("user2") == ["user2:sdlc-c"]
