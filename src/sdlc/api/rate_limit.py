"""Rate limiting (docs/SECURITY.md §7) via `slowapi` (Starlette/FastAPI
wrapper around the `limits` library).

In-process, IP-keyed limits - "global rate limits on auth, workflow start,
and GitHub integration endpoints" per the docs, not per-user quotas (that's
the separate cost-tracking concern in `observability/cost.py`). A
multi-process deployment would need a shared backend (e.g. Redis) for the
limiter's counters to be consistent across workers; out of scope here since
this app runs as a single worker today.
"""
from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
