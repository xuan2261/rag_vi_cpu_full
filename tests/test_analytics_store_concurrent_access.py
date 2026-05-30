"""Phase 05 M3 — _analytics_store must tolerate concurrent append + iterate on
the threadpool ("list changed size during iteration" is the bug) and stay
bounded.
"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest


class TestAnalyticsStoreConcurrency:
    def test_concurrent_append_and_iterate_no_error(self, monkeypatch):
        import routes.analytics as analytics

        # Avoid the SQLite dual-write path — isolate the in-memory store.
        monkeypatch.setattr(analytics, "get_analytics_buffer", lambda: None)

        errors = []
        stop = threading.Event()

        def appender():
            for i in range(500):
                try:
                    analytics.record_query(
                        question=f"q{i}", kb="default", response_time=0.1,
                    )
                except Exception as e:  # pragma: no cover
                    errors.append(e)
            stop.set()

        def iterator():
            while not stop.is_set():
                try:
                    for _ in analytics.get_analytics_store():
                        pass
                except Exception as e:
                    errors.append(e)

        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [ex.submit(appender)] + [ex.submit(iterator) for _ in range(5)]
            for f in futs:
                f.result()

        assert not errors, f"concurrent access raised: {errors[:3]}"

    def test_store_stays_bounded(self, monkeypatch):
        import routes.analytics as analytics

        monkeypatch.setattr(analytics, "get_analytics_buffer", lambda: None)
        monkeypatch.setattr(analytics, "_max_store_size", 100, raising=False)

        for i in range(500):
            analytics.record_query(question=f"q{i}", kb="default", response_time=0.1)

        assert len(analytics.get_analytics_store()) <= 100

    def test_get_returns_snapshot_safe_to_iterate(self, monkeypatch):
        """get_analytics_store must return something safe to iterate even while
        another thread mutates the backing store."""
        import routes.analytics as analytics

        monkeypatch.setattr(analytics, "get_analytics_buffer", lambda: None)
        analytics.record_query(question="q", kb="default", response_time=0.1)
        snap = analytics.get_analytics_store()
        # Mutating the live store must not corrupt the obtained snapshot.
        for i in range(50):
            analytics.record_query(question=f"x{i}", kb="default", response_time=0.1)
        # Iterating the earlier snapshot must not raise.
        list(snap)
