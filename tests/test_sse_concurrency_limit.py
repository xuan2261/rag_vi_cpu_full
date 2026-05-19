"""Cycle 12 — SSE concurrency cap (Phase 01).

Closes:
  H12-sec — /ask/stream had no concurrency limit. An attacker on the LAN
            could open hundreds of streams and pin every CPU. Cap at
            SSE_CONCURRENCY_LIMIT (default 4); the (N+1)th request
            returns 503 immediately without holding a worker.
"""
from __future__ import annotations

import threading
import time

import pytest


class TestSSESemaphoreModule:
    def test_module_exports(self):
        from core import sse_concurrency
        assert hasattr(sse_concurrency, "acquire_sse_slot")
        assert hasattr(sse_concurrency, "release_sse_slot")
        assert hasattr(sse_concurrency, "get_sse_capacity")
        assert hasattr(sse_concurrency, "get_max_tokens")

    def test_default_capacity(self, monkeypatch):
        monkeypatch.delenv("SSE_CONCURRENCY_LIMIT", raising=False)
        from core import sse_concurrency
        sse_concurrency._reset()
        assert sse_concurrency.get_sse_capacity() == 4

    def test_env_override(self, monkeypatch):
        monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "7")
        from core import sse_concurrency
        sse_concurrency._reset()
        assert sse_concurrency.get_sse_capacity() == 7

    def test_acquire_blocks_after_capacity(self, monkeypatch):
        """N+1 acquires returns False (no block, no wait)."""
        monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "2")
        from core import sse_concurrency
        sse_concurrency._reset()
        assert sse_concurrency.acquire_sse_slot() is True
        assert sse_concurrency.acquire_sse_slot() is True
        # Capacity exhausted — must NOT block, must return False
        t0 = time.perf_counter()
        ok = sse_concurrency.acquire_sse_slot()
        elapsed = time.perf_counter() - t0
        assert ok is False
        assert elapsed < 0.5, f"acquire_sse_slot blocked for {elapsed}s — must be non-blocking"
        # Release one — next acquire must succeed
        sse_concurrency.release_sse_slot()
        assert sse_concurrency.acquire_sse_slot() is True

    def test_release_without_acquire_does_not_raise(self, monkeypatch):
        """Defensive — over-release must be silently ignored (don't crash worker)."""
        monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "1")
        from core import sse_concurrency
        sse_concurrency._reset()
        # Multiple releases beyond capacity — must NOT raise ValueError
        sse_concurrency.release_sse_slot()
        sse_concurrency.release_sse_slot()
        # Still acquireable up to capacity
        assert sse_concurrency.acquire_sse_slot() is True

    def test_max_tokens_default(self, monkeypatch):
        monkeypatch.delenv("MAX_GENERATE_TOKENS_PER_REQUEST", raising=False)
        from core import sse_concurrency
        sse_concurrency._reset()
        assert sse_concurrency.get_max_tokens() == 512

    def test_max_tokens_env_override(self, monkeypatch):
        monkeypatch.setenv("MAX_GENERATE_TOKENS_PER_REQUEST", "256")
        from core import sse_concurrency
        sse_concurrency._reset()
        assert sse_concurrency.get_max_tokens() == 256


class TestSSEEndpointEnforcement:
    def test_n_plus_1_request_returns_503(self, client_with_routers, monkeypatch):
        """Hold N slots from another thread, the (N+1)th /ask/stream gets 503."""
        monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "1")
        from core import sse_concurrency
        sse_concurrency._reset()
        # Burn the only slot from the test thread.
        assert sse_concurrency.acquire_sse_slot() is True
        try:
            r = client_with_routers.post(
                "/ask/stream",
                json={"question": "xin chào", "kb": "default"},
            )
            assert r.status_code == 503, (
                f"/ask/stream over capacity returned {r.status_code} — expected 503"
            )
        finally:
            sse_concurrency.release_sse_slot()
