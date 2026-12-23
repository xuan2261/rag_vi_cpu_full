"""Tests for adaptive fast-path gating, hybrid signals, and reranker skipping."""

from __future__ import annotations

import types

import numpy as np
import pytest

from core.adaptive_fast_path import (
    apply_fast_path_scores,
    evaluate_fast_path,
    extract_requested_articles,
    is_complex_or_comparison_query,
)


def _cand(
    *,
    text: str = "passage",
    article: str = "",
    rrf: float = 0.02,
    faiss_score: float = 0.85,
    bm25_score: float = 10.0,
    faiss_rank: int | None = 1,
    bm25_rank: int | None = 1,
) -> dict:
    meta = {"source": "doc.pdf"}
    if article:
        meta["article_number"] = article
    return {
        "text": text,
        "meta": meta,
        "rrf_score": rrf,
        "_hybrid_signals": {
            "rrf_score": rrf,
            "faiss_score": faiss_score,
            "bm25_score": bm25_score,
            "faiss_rank": faiss_rank,
            "bm25_rank": bm25_rank,
        },
    }


class TestExtractRequestedArticles:
    def test_accented_article(self):
        assert extract_requested_articles("Quy định tại Điều 12 là gì?") == ["12"]

    def test_unaccented_article_with_suffix(self):
        assert extract_requested_articles("cho hoi dieu 5a noi gi") == ["5a"]

    def test_multiple_articles_unique_in_order(self):
        assert extract_requested_articles("So sánh Điều 12, dieu 5a và Điều 12") == [
            "12",
            "5a",
        ]

    def test_no_articles(self):
        assert extract_requested_articles("Thủ tục đăng ký học phần như thế nào?") == []


class TestEvaluateFastPath:
    @pytest.mark.parametrize(
        "query",
        [
            "Nội dung Điều 12 quy định gì?",
            "noi dung dieu 12 quy dinh gi?",
        ],
    )
    def test_exact_article_hit_accented_and_unaccented(self, query):
        cands = [
            _cand(article="12", rrf=0.03, faiss_score=0.72, faiss_rank=2, bm25_rank=1),
            _cand(article="15", rrf=0.02, faiss_score=0.74, faiss_rank=1, bm25_rank=2),
        ]
        skip, reason = evaluate_fast_path(query, cands)
        assert (skip, reason) == (True, "exact_article_hit")

    def test_exact_article_hit_via_faiss_rank_1_and_threshold(self):
        cands = [
            _cand(article="5a", rrf=0.020, faiss_score=0.70, faiss_rank=1, bm25_rank=3),
            _cand(article="6", rrf=0.019, faiss_score=0.69, faiss_rank=2, bm25_rank=1),
        ]
        skip, reason = evaluate_fast_path("Quy định tại điều 5a", cands)
        assert (skip, reason) == (True, "exact_article_hit")

    def test_dominant_dual_agreement_by_margin(self):
        cands = [
            _cand(rrf=0.025, faiss_score=0.86, faiss_rank=1, bm25_rank=1),
            _cand(rrf=0.022, faiss_score=0.75, faiss_rank=2, bm25_rank=2),
        ]
        skip, reason = evaluate_fast_path("Điều kiện tốt nghiệp đại học?", cands)
        assert (skip, reason) == (True, "dominant_dual_agreement")

    def test_dominant_dual_agreement_by_rrf_ratio(self):
        cands = [
            _cand(rrf=0.030, faiss_score=0.82, faiss_rank=1, bm25_rank=1),
            _cand(rrf=0.020, faiss_score=0.80, faiss_rank=2, bm25_rank=2),
        ]
        skip, reason = evaluate_fast_path("Thời gian đào tạo thạc sĩ?", cands)
        assert (skip, reason) == (True, "dominant_dual_agreement")

    def test_rejects_comparison_intent_and_classification(self):
        cands = [_cand(rrf=0.03, faiss_score=0.92, faiss_rank=1, bm25_rank=1)]
        assert evaluate_fast_path("Quy định về nghỉ phép", cands, intent_name="comparison") == (
            False,
            "complex_or_comparison",
        )
        cls_obj = types.SimpleNamespace(intent="multi_hop")
        assert evaluate_fast_path("Quy định về nghỉ phép", cands, classification=cls_obj) == (
            False,
            "complex_or_comparison",
        )

    @pytest.mark.parametrize(
        "query",
        [
            "So sánh giảng viên chính và giảng viên cao cấp",
            "Điểm khác nhau giữa hai chương trình",
            "Phân biệt học bổng A và B",
            "doi chieu quy dinh cu va moi",
            "Liên hệ giữa Điều 4 và Điều 7",
        ],
    )
    def test_rejects_comparison_keywords_and_multiple_articles(self, query):
        cands = [_cand(article="4", rrf=0.03, faiss_score=0.92, faiss_rank=1, bm25_rank=1)]
        assert is_complex_or_comparison_query(query) is True
        assert evaluate_fast_path(query, cands) == (False, "complex_or_comparison")

    def test_rejects_weak_margin_and_low_rrf_ratio(self):
        cands = [
            _cand(rrf=0.022, faiss_score=0.83, faiss_rank=1, bm25_rank=1),
            _cand(rrf=0.020, faiss_score=0.80, faiss_rank=2, bm25_rank=2),
        ]
        assert evaluate_fast_path("Thủ tục bảo lưu kết quả học tập?", cands) == (
            False,
            "rerank_required",
        )

    def test_rejects_rank_mismatch(self):
        cands = [
            _cand(rrf=0.030, faiss_score=0.90, faiss_rank=1, bm25_rank=2),
            _cand(rrf=0.015, faiss_score=0.70, faiss_rank=2, bm25_rank=1),
        ]
        assert evaluate_fast_path("Thủ tục xin nghỉ học?", cands) == (
            False,
            "rerank_required",
        )

    def test_rejects_disabled_empty_and_missing_signals(self):
        cands = [_cand(rrf=0.03, faiss_score=0.92, faiss_rank=1, bm25_rank=1)]
        assert evaluate_fast_path("Điều 12", cands, enabled=False) == (False, "disabled")
        assert evaluate_fast_path("Điều 12", []) == (False, "empty_candidates")
        assert evaluate_fast_path("Điều 12", [{"text": "plain", "meta": {"article_number": "12"}}]) == (
            False,
            "no_hybrid_signals",
        )


class TestApplyFastPathScores:
    def test_empty_returns_empty(self):
        assert apply_fast_path_scores([], top_k=3, reason="exact_article_hit") == []

    def test_shallow_copies_and_assigns_bounded_scores(self):
        cands = [
            _cand(text="a", rrf=0.030, faiss_score=0.90),
            _cand(text="b", rrf=0.005, faiss_score=0.60),
        ]
        snapshot = [dict(c) for c in cands]
        out = apply_fast_path_scores(cands, top_k=2, reason="dominant_dual_agreement")

        assert len(out) == 2
        assert out[0]["rerank_score"] == 0.9
        assert out[1]["rerank_score"] == 0.38
        assert all(item["fast_path"] is True for item in out)
        assert all(item["fast_path_reason"] == "dominant_dual_agreement" for item in out)
        assert cands == snapshot


class TestHybridSearchSignals:
    def test_hybrid_search_copies_chunks_and_attaches_signals(self, monkeypatch):
        from core import cache, pipeline_executor

        class _DummyCache:
            supports_model_id = False

            def get(self, *args, **kwargs):
                return None

            def put(self, *args, **kwargs):
                return None

        monkeypatch.setattr(cache, "get_embedding_cache", lambda: _DummyCache())
        monkeypatch.setattr(
            pipeline_executor,
            "parallel_search_sync",
            lambda **kwargs: ({0: 0.88, 1: 0.71}, {0: 12.5, 1: 4.0}),
        )

        chunks = [
            {"text": "chunk 0", "meta": {"source": "a.pdf", "article_number": "12"}},
            {"text": "chunk 1", "meta": {"source": "b.pdf", "article_number": "13"}},
        ]
        snapshots = [dict(c) for c in chunks]

        results = pipeline_executor.hybrid_search(
            "Quy định chung",
            index=None,
            bm25=None,
            chunks=chunks,
            emb_model=None,
            top_k=2,
            pool=2,
            use_parallel=True,
            query_embedding=np.array([1.0, 0.0], dtype=np.float32),
        )

        assert len(results) == 2
        assert results[0] is not chunks[0]
        assert "rrf_score" in results[0]
        assert results[0]["_hybrid_signals"] == {
            "rrf_score": results[0]["rrf_score"],
            "faiss_score": 0.88,
            "bm25_score": 12.5,
            "faiss_rank": 1,
            "bm25_rank": 1,
        }
        assert chunks == snapshots
        assert "_hybrid_signals" not in chunks[0]
        assert "rrf_score" not in chunks[0]


class TestRunStandardRetrievalFastPath:
    def _make_state(self, items):
        rerank_calls = []

        def rerank_passages(q, cands, **kwargs):
            rerank_calls.append(q)
            return cands

        state = types.SimpleNamespace(
            hybrid_pool=10,
            hybrid_search=lambda *args, **kwargs: items,
            rerank_passages=rerank_passages,
            reorder_context=lambda cands: cands,
            _rerank_calls=rerank_calls,
        )
        return state

    def _make_req(self, question="Điều 12 quy định gì?"):
        return types.SimpleNamespace(question=question, top_k=2, use_reranker=True)

    def test_skips_reranker_on_fast_path_hit(self, monkeypatch):
        from core.config_values import get_config
        from routes.retrieval_retry import run_standard_retrieval

        config = get_config()
        monkeypatch.setattr(config, "ADAPTIVE_FAST_PATH_ENABLED", True, raising=False)

        items = [
            _cand(article="12", rrf=0.03, faiss_score=0.90, faiss_rank=1, bm25_rank=1),
            _cand(article="13", rrf=0.02, faiss_score=0.70, faiss_rank=2, bm25_rank=2),
        ]
        state = self._make_state(items)
        pipe_cfg = {}

        out, _ = run_standard_retrieval(
            self._make_req(), state, "Điều 12 quy định gì?", None, None, [], None, "dbg", config, pipe_cfg
        )

        assert state._rerank_calls == []
        assert pipe_cfg["fast_path"] == {
            "reranker_skipped": True,
            "reason": "exact_article_hit",
        }
        assert out[0]["fast_path"] is True

    def test_calls_reranker_on_ambiguous_hit(self, monkeypatch):
        from core.config_values import get_config
        from routes.retrieval_retry import run_standard_retrieval

        config = get_config()
        monkeypatch.setattr(config, "ADAPTIVE_FAST_PATH_ENABLED", True, raising=False)

        items = [
            _cand(rrf=0.022, faiss_score=0.82, faiss_rank=1, bm25_rank=1),
            _cand(rrf=0.021, faiss_score=0.80, faiss_rank=2, bm25_rank=2),
        ]
        state = self._make_state(items)
        pipe_cfg = {}

        run_standard_retrieval(
            self._make_req("Quy định về học vụ?"),
            state,
            "Quy định về học vụ?",
            None,
            None,
            [],
            None,
            "dbg",
            config,
            pipe_cfg,
        )

        assert len(state._rerank_calls) == 1
        assert pipe_cfg["fast_path"] == {
            "reranker_skipped": False,
            "reason": "rerank_required",
        }

    def test_calls_reranker_during_retry_even_on_strong_signal(self, monkeypatch):
        from core.config_values import get_config
        from routes.retrieval_retry import run_standard_retrieval

        config = get_config()
        monkeypatch.setattr(config, "ADAPTIVE_FAST_PATH_ENABLED", True, raising=False)

        items = [
            _cand(article="12", rrf=0.03, faiss_score=0.92, faiss_rank=1, bm25_rank=1),
        ]
        state = self._make_state(items)
        pipe_cfg = {}
        profile = {
            "name": "legal_exact",
            "alpha": 0.55,
            "pool_multiplier": 1.5,
            "top_k_multiplier": 1.5,
            "bm25_boost": 1.5,
        }

        run_standard_retrieval(
            self._make_req(),
            state,
            "Điều 12 quy định gì?",
            None,
            None,
            [],
            None,
            "dbg",
            config,
            pipe_cfg,
            profile=profile,
        )

        assert len(state._rerank_calls) == 1
        assert pipe_cfg["fast_path"] == {
            "reranker_skipped": False,
            "reason": "disabled",
        }
