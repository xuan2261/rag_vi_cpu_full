"""Phase 03 Cycle 4 - rate limit via atomic UPDATE rowcount==1.

Multiple workers can race for the same rate-limited slot. The atomic
contract is: a single UPDATE...WHERE last_call < (now - window) returns
rowcount==1 for the lone winner; all losers see rowcount==0.

This is testable with threads against a single SQLite file because WAL
serialises writers behind the same connection lock pattern that
multi-process workers will hit.
"""

from __future__ import annotations

import threading
import time

import pytest


@pytest.fixture
def fresh_db(tmp_path):
    from core.shared_store import init_schema

    db = tmp_path / "shared_state.db"
    init_schema(db)
    return db


class TestRateLimitAtomicWinner:
    def test_helper_is_exposed(self):
        from core.rate_limit import try_acquire_rate_limit  # noqa: F401

    def test_first_call_seeds_and_grants(self, fresh_db):
        from core.rate_limit import try_acquire_rate_limit

        assert try_acquire_rate_limit(fresh_db, "cache_clear", now=100.0, window=60) is True

    def test_second_call_within_window_denied(self, fresh_db):
        from core.rate_limit import try_acquire_rate_limit

        assert try_acquire_rate_limit(fresh_db, "cache_clear", now=100.0, window=60) is True
        assert try_acquire_rate_limit(fresh_db, "cache_clear", now=130.0, window=60) is False

    def test_call_after_window_grants(self, fresh_db):
        from core.rate_limit import try_acquire_rate_limit

        assert try_acquire_rate_limit(fresh_db, "cache_clear", now=100.0, window=60) is True
        assert try_acquire_rate_limit(fresh_db, "cache_clear", now=200.0, window=60) is True

    def test_distinct_keys_independent(self, fresh_db):
        from core.rate_limit import try_acquire_rate_limit

        assert try_acquire_rate_limit(fresh_db, "k1", now=100.0, window=60) is True
        assert try_acquire_rate_limit(fresh_db, "k2", now=100.0, window=60) is True

    def test_concurrent_threads_exactly_one_wins(self, fresh_db):
        """4 threads attempt the same rate-limit at the same `now`; only one
        UPDATE rowcount==1 wins (H3-conc)."""
        from core.rate_limit import try_acquire_rate_limit

        # Seed: last_call=0 (well outside window) so first attempter wins.
        results = []
        results_lock = threading.Lock()
        barrier = threading.Barrier(4)
        now = 1000.0

        def attempt():
            barrier.wait(timeout=5)
            granted = try_acquire_rate_limit(fresh_db, "cache_clear", now=now, window=60)
            with results_lock:
                results.append(granted)

        threads = [threading.Thread(target=attempt) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        wins = sum(1 for r in results if r is True)
        assert wins == 1, (
            f"expected exactly 1 grant under contention, got {wins} (results={results})"
        )
        assert len(results) == 4
