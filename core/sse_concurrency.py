"""SSE concurrency cap + max_tokens enforcement (Phase 01 Cycle 12).

Closes H12-sec. Without a cap, an attacker on the LAN can open hundreds
of /ask/stream connections, pin every CPU, and DoS legitimate users
(this matters more for an offline LAN deployment because every stream
runs llama-cpp inference on the same host).

API:
  acquire_sse_slot() -> bool      # non-blocking; True if a slot was taken
  release_sse_slot() -> None      # safe to over-release
  get_sse_capacity() -> int       # cached from SSE_CONCURRENCY_LIMIT (default 4)
  get_max_tokens()   -> int       # cached from MAX_GENERATE_TOKENS_PER_REQUEST (default 512)

A counting semaphore (threading) is used because /ask/stream runs in a
sync handler off FastAPI's threadpool — asyncio.Semaphore would not be
released if the thread crashed. We expose `_reset()` for tests so the
cached limits and counters can be cleared between cases.
"""
from __future__ import annotations

import os
import threading

_lock = threading.Lock()
_capacity: "int | None" = None
_max_tokens: "int | None" = None
_active: int = 0


def _read_capacity() -> int:
    raw = os.getenv("SSE_CONCURRENCY_LIMIT", "").strip()
    if not raw:
        return 4
    try:
        n = int(raw)
    except ValueError:
        return 4
    return n if n > 0 else 4


def _read_max_tokens() -> int:
    raw = os.getenv("MAX_GENERATE_TOKENS_PER_REQUEST", "").strip()
    if not raw:
        return 512
    try:
        n = int(raw)
    except ValueError:
        return 512
    return n if n > 0 else 512


def get_sse_capacity() -> int:
    global _capacity
    if _capacity is None:
        _capacity = _read_capacity()
    return _capacity


def get_max_tokens() -> int:
    global _max_tokens
    if _max_tokens is None:
        _max_tokens = _read_max_tokens()
    return _max_tokens


def acquire_sse_slot() -> bool:
    """Non-blocking. True if a slot was reserved; False when at capacity."""
    cap = get_sse_capacity()
    global _active
    with _lock:
        if _active >= cap:
            return False
        _active += 1
        return True


def release_sse_slot() -> None:
    """Safe to over-release — never raises on double-free."""
    global _active
    with _lock:
        if _active > 0:
            _active -= 1


def _reset() -> None:
    """Test hook: drop cached env values + reset active count."""
    global _capacity, _max_tokens, _active
    with _lock:
        _capacity = None
        _max_tokens = None
        _active = 0
