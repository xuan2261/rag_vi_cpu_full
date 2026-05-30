"""Shared background rebuild executor + per-kb_name single-flight registry.

Heavy index rebuilds (/build-index, /fix-all) run here on an executor ISOLATED
from the go-live descriptor pool (state.kb_descriptor_executor) so a long
rebuild cannot starve go-live transitions. Single worker → rebuilds serialize
naturally. Mirrors go-live's kb_name keying (NO job_id): a second build for a
KB whose rebuild is still in flight coalesces onto the existing Future.
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Callable

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="kb-rebuild")
_status: dict = {}  # kb_name -> (Future, started_at)
_lock = threading.Lock()


def submit_rebuild(kb: str, build_fn: Callable[[str], int]) -> Future:
    """Submit a per-kb_name single-flight rebuild. A second call for a KB whose
    rebuild is still running returns the in-flight Future (no orphan)."""
    with _lock:
        existing = _status.get(kb)
        if existing is not None and not existing[0].done():
            return existing[0]
        fut = _executor.submit(build_fn, kb)
        _status[kb] = (fut, time.time())
        return fut


def rebuild_status(kb: str) -> dict:
    """Map the in-flight/finished Future to a status payload. Never leaks the
    exception text (it can carry absolute paths) — only the exception type."""
    entry = _status.get(kb)
    if entry is None:
        return {"ok": True, "kb": kb, "state": "idle"}
    fut, started_at = entry
    elapsed_ms = int((time.time() - started_at) * 1000)
    if not fut.done():
        return {"ok": True, "kb": kb, "state": "running", "elapsed_ms": elapsed_ms}
    exc = fut.exception()
    if exc is None:
        return {"ok": True, "kb": kb, "state": "done", "chunks": fut.result(), "elapsed_ms": elapsed_ms}
    logger.error("background rebuild failed for KB %s: %r", kb, exc)
    return {"ok": True, "kb": kb, "state": "failed", "error": type(exc).__name__, "elapsed_ms": elapsed_ms}
