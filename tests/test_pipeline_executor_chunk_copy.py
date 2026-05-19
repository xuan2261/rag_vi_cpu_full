"""Phase 03 Cycle 8 — In-worker race fix: rerank must not mutate shared chunk dicts.

When KB chunks are loaded once into a worker process and shared across
concurrent requests (asyncio + thread-pool dispatch), `rerank_passages` must
NOT write `rerank_score`, `low_confidence`, etc. directly onto the original
dicts — that is a data race when two requests rerank with different queries
at the same time.

Contract: rerank_passages returns NEW dict instances; the input list's dicts
must be unchanged afterwards.
"""

from __future__ import annotations

import threading

import pytest


def _make_passages():
    return [
        {"text": "alpha bravo", "meta": {"source": "doc1", "article_number": "1"}},
        {"text": "charlie delta", "meta": {"source": "doc2", "article_number": "2"}},
        {"text": "echo foxtrot", "meta": {"source": "doc3", "article_number": "3"}},
    ]


class TestRerankDoesNotMutateInput:
    def test_input_chunk_dicts_unchanged(self, monkeypatch):
        """After rerank, the original passage dicts must NOT have rerank_score.

        This is the in-worker race fix — concurrent reranks on shared chunks
        previously corrupted scores across requests.
        """
        from core import pipeline_executor

        class FakeReranker:
            def compute_score(self, pairs, normalize=True):
                return [0.5 + 0.1 * i for i in range(len(pairs))]

        monkeypatch.setattr(
            pipeline_executor, "load_reranker", lambda: FakeReranker(),
            raising=False,
        )
        # rerank_passages imports load_reranker locally — also patch the
        # core.model_initializer module so the inner import resolves to fake
        from core import model_initializer
        monkeypatch.setattr(model_initializer, "load_reranker",
                            lambda: FakeReranker(), raising=False)

        passages = _make_passages()
        passages_snapshot = [dict(p) for p in passages]

        out = pipeline_executor.rerank_passages("query alpha", passages, top_k=3)
        assert len(out) > 0

        # Originals must remain pristine
        for original, snap in zip(passages, passages_snapshot):
            assert "rerank_score" not in original, (
                f"rerank_passages mutated input dict: {original.keys() - snap.keys()}"
            )
            assert "low_confidence" not in original
            assert original == snap, "input dict was mutated"

    def test_concurrent_rerank_isolated(self, monkeypatch):
        """Two concurrent rerank calls on the SAME shared list must not see
        each other's rerank scores leaking through the shared dicts."""
        from core import pipeline_executor, model_initializer
        from core.config_values import get_config

        get_config()  # warm singleton before threads (avoid RAGConfig init race)

        class FakeReranker:
            def compute_score(self, pairs, normalize=True):
                return [0.5] * len(pairs)

        monkeypatch.setattr(model_initializer, "load_reranker",
                            lambda: FakeReranker(), raising=False)

        shared = _make_passages()
        results = []

        def runner(query):
            r = pipeline_executor.rerank_passages(query, shared, top_k=3)
            results.append(r)

        threads = [threading.Thread(target=runner, args=(f"q{i}",)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        assert len(results) == 4
        for p in shared:
            assert "rerank_score" not in p, (
                "concurrent rerank leaked rerank_score onto shared dict"
            )
