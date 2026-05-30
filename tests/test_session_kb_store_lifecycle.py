"""Phase 06 (H4) — SessionKBStore lifecycle: opportunistic expiry-on-insert,
MAX_SESSIONS LRU cap keyed on access-recency, recency bumped on active reads
(so a live conversation is not evicted — red-team F8). NO background thread.
"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest


def _silent_update(store, sid, kb, vec):
    from core.kb_router import RoutingMode
    store.update(sid, kb, RoutingMode.SILENT, np.asarray(vec, dtype=np.float32))


class TestExpiryOnInsert:
    def test_expired_sessions_swept_on_insert(self, monkeypatch):
        import core.session_kb_state as sks

        clock = [1000.0]
        monkeypatch.setattr(sks.time, "monotonic", lambda: clock[0])
        store = sks.SessionKBStore(ttl_minutes=1)  # 60s TTL

        _silent_update(store, "s1", "kb_a", [1.0, 0.0])
        clock[0] += 120  # advance past TTL
        # Inserting another session triggers opportunistic expiry — no manual
        # sweep call needed.
        _silent_update(store, "s2", "kb_b", [0.0, 1.0])

        assert store.get("s1") is None, "expired session not swept on insert"
        assert store.get("s2") is not None

    def test_sweep_once_clears_expired(self, monkeypatch):
        import core.session_kb_state as sks

        clock = [1000.0]
        monkeypatch.setattr(sks.time, "monotonic", lambda: clock[0])
        store = sks.SessionKBStore(ttl_minutes=1)
        _silent_update(store, "s1", "kb_a", [1.0, 0.0])
        clock[0] += 120
        removed = store.sweep_once()
        assert removed == 1
        assert store.get("s1") is None


class TestMaxSessionsCap:
    def test_store_caps_at_max_sessions(self, monkeypatch):
        import core.session_kb_state as sks

        monkeypatch.setattr(sks, "MAX_SESSIONS", 5)
        store = sks.SessionKBStore(ttl_minutes=30)
        for i in range(12):
            _silent_update(store, f"s{i}", "kb_a", [1.0, 0.0])
        with store._lock:
            size = len(store._sessions)
        assert size <= 5, f"store exceeded cap: {size}"
        # The most-recently inserted survive; the earliest were evicted.
        assert store.get("s11") is not None
        assert store.get("s0") is None

    def test_active_session_survives_eviction_pressure(self, monkeypatch):
        import core.session_kb_state as sks

        monkeypatch.setattr(sks, "MAX_SESSIONS", 5)
        store = sks.SessionKBStore(ttl_minutes=30)
        _silent_update(store, "warm", "kb_a", [1.0, 0.0])
        _silent_update(store, "warm", "kb_a", [1.0, 0.0])  # lock it

        for i in range(20):
            # Keep "warm" alive via a read BEFORE each over-cap insert.
            store.should_inherit("warm", "Điều này", np.array([0.99, 0.01], dtype=np.float32))
            _silent_update(store, f"s{i}", "kb_b", [0.0, 1.0])

        assert store.get("warm") is not None, (
            "actively-read session was wrongly evicted (read-recency not honored)"
        )

    def test_eviction_is_thread_safe(self, monkeypatch):
        import core.session_kb_state as sks

        monkeypatch.setattr(sks, "MAX_SESSIONS", 10)
        store = sks.SessionKBStore(ttl_minutes=30)
        errors = []

        def insert_many(base):
            try:
                for i in range(100):
                    _silent_update(store, f"{base}-{i}", "kb_a", [1.0, 0.0])
            except Exception as e:  # pragma: no cover
                errors.append(e)

        with ThreadPoolExecutor(max_workers=6) as ex:
            for f in [ex.submit(insert_many, b) for b in range(6)]:
                f.result()

        assert not errors, f"concurrent inserts raised: {errors[:3]}"
        with store._lock:
            size = len(store._sessions)
        assert size <= 10, f"store exceeded cap under concurrency: {size}"
