"""Phase 05 H3 — load_reranker must be cache-locked (no duplicate multi-GB
load under threadpool contention) AND restore the previous working reranker on
a failed swap (a bad path must not silently disable reranking).
"""
from __future__ import annotations

import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor

import pytest


def _stub_config():
    """Stable config stub — isolates these tests from the get_config()
    first-access singleton race so they exercise ONLY the reranker locking."""
    return types.SimpleNamespace(
        RERANKER_USE_GPU=False,
        RERANKER_USE_FP16=False,
        RERANKER_PATH="/models/reranker",
    )


class _CountingReranker:
    construct_count = 0
    lock = threading.Lock()

    def __init__(self, model_path, **kwargs):
        with _CountingReranker.lock:
            _CountingReranker.construct_count += 1
        self.model_path = model_path
        time.sleep(0.05)  # widen the race window


class TestRerankerLockedLoad:
    def test_concurrent_load_reranker_single_instance(self, monkeypatch):
        import core.model_initializer as mi

        _CountingReranker.construct_count = 0
        monkeypatch.setattr(mi, "FlagReranker", _CountingReranker)
        monkeypatch.setattr(mi, "get_config", _stub_config)
        monkeypatch.setattr(mi, "_reranker_cache", None, raising=False)
        monkeypatch.setattr(mi, "_current_reranker_path", "", raising=False)

        barrier = threading.Barrier(8)

        def worker():
            barrier.wait()
            return mi.load_reranker("/models/reranker")

        with ThreadPoolExecutor(max_workers=8) as ex:
            results = [f.result() for f in [ex.submit(worker) for _ in range(8)]]

        assert _CountingReranker.construct_count == 1, (
            f"reranker constructed {_CountingReranker.construct_count} times "
            "under contention — cache lock missing"
        )
        assert all(r is results[0] for r in results)


class TestRerankerRestoreOnFailure:
    def test_failed_swap_keeps_previous_reranker(self, monkeypatch):
        import core.model_initializer as mi

        good = object()

        class _SwapReranker:
            def __init__(self, model_path, **kwargs):
                if "bad" in model_path:
                    raise RuntimeError("cannot load bad model")
                # First (good) load returns the sentinel.

        # Seed a known-good reranker in the cache.
        monkeypatch.setattr(mi, "FlagReranker", _SwapReranker)
        monkeypatch.setattr(mi, "get_config", _stub_config)
        monkeypatch.setattr(mi, "_reranker_cache", good, raising=False)
        monkeypatch.setattr(mi, "_current_reranker_path", "/models/good", raising=False)

        # Attempt a swap to a bad path → must raise OR return previous, but the
        # cache must still hold the good reranker afterwards (not None).
        result = mi.load_reranker("/models/bad")
        assert mi._reranker_cache is good, (
            "failed swap nulled the cache — previous reranker lost"
        )
        assert result is good or result is None and mi._reranker_cache is good
