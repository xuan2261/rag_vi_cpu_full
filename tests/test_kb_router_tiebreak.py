from __future__ import annotations

import time

import pytest

from tests.test_kb_router import FakeEmbedding, FakeManager

def test_parallel_search_two_kbs_returns_both_result_sets():
    from core.kb_router_tiebreak import parallel_kb_search

    calls = []

    def search_fn(query, kb_name, top_k):
        calls.append((query, kb_name, top_k))
        return [{"text": f"{kb_name} doc", "meta": {"source": kb_name, "order": 1}}]

    result = parallel_kb_search("q", ["kb_a", "kb_b"], search_fn, top_k=3)
    assert set(result) == {"kb_a", "kb_b"}
    assert result["kb_a"][0]["text"] == "kb_a doc"
    assert sorted(call[1] for call in calls) == ["kb_a", "kb_b"]
    assert all(call[2] == 3 for call in calls)

def test_parallel_search_handles_kb_with_zero_results():
    from core.kb_router_tiebreak import parallel_kb_search

    def search_fn(_query, kb_name, _top_k):
        return [] if kb_name == "empty" else [{"text": "doc", "meta": {}}]

    result = parallel_kb_search("q", ["empty", "full"], search_fn, top_k=5)
    assert result["empty"] == []
    assert len(result["full"]) == 1

def test_parallel_search_keeps_successful_result_when_one_kb_fails():
    from core.kb_router_tiebreak import parallel_kb_search

    def search_fn(_query, kb_name, _top_k):
        if kb_name == "broken":
            raise RuntimeError("index missing")
        return [{"text": "ok", "meta": {"source": "ok", "order": 1}}]

    result = parallel_kb_search("q", ["broken", "ok"], search_fn)
    assert result["broken"] == []
    assert result["ok"][0]["text"] == "ok"

def test_rrf_merge_preserves_kb_metadata_per_chunk():
    from core.kb_router_tiebreak import rrf_merge_by_kb

    result_sets = {
        "kb_a": [{"text": "a", "meta": {"source": "a.pdf", "order": 1}}],
        "kb_b": [{"text": "b", "meta": {"source": "b.pdf", "order": 1}}],
    }
    merged = rrf_merge_by_kb(result_sets, top_n=5)
    assert {item["_source_kb"] for item in merged} == {"kb_a", "kb_b"}
    assert {item["meta"]["_source_kb"] for item in merged} == {"kb_a", "kb_b"}

def test_rrf_merge_keeps_cross_kb_docs_with_same_source_and_order():
    from core.kb_router_tiebreak import rrf_merge_by_kb

    merged = rrf_merge_by_kb(
        {
            "kb_a": [{"text": "a", "meta": {"source": "same.pdf", "order": 1}}],
            "kb_b": [{"text": "b", "meta": {"source": "same.pdf", "order": 1}}],
        },
        top_n=5,
    )
    assert {item["_source_kb"] for item in merged} == {"kb_a", "kb_b"}

def test_rrf_merge_keeps_cross_kb_docs_with_missing_source_and_order():
    from core.kb_router_tiebreak import rrf_merge_by_kb

    merged = rrf_merge_by_kb(
        {
            "kb_a": [{"text": "a", "meta": {}}],
            "kb_b": [{"text": "b", "meta": {}}],
        },
        top_n=5,
    )
    assert {item["_source_kb"] for item in merged} == {"kb_a", "kb_b"}

def test_rrf_merge_handles_empty_input():
    from core.kb_router_tiebreak import rrf_merge_by_kb

    assert rrf_merge_by_kb({}, top_n=5) == []
    assert rrf_merge_by_kb({"kb": []}, top_n=5) == []

def test_rrf_merge_with_disjoint_results_keeps_both_lists():
    from core.kb_router_tiebreak import rrf_merge_by_kb

    merged = rrf_merge_by_kb(
        {
            "kb_a": [{"text": "a", "meta": {"source": "a", "order": 1}}],
            "kb_b": [{"text": "b", "meta": {"source": "b", "order": 1}}],
        },
        top_n=2,
    )
    assert [item["_source_kb"] for item in merged] == ["kb_a", "kb_b"]

def test_rerank_winner_extracts_kb_from_top1_chunk():
    from core.kb_router_tiebreak import pick_rerank_winner

    def rerank_fn(_query, passages, top_k):
        res = [dict(passages[1]), dict(passages[0])]
        res[0]["rerank_score"] = 0.9
        res[1]["rerank_score"] = 0.8
        return res[:top_k]

    passages = [
        {"text": "a", "_source_kb": "kb_a", "meta": {"_source_kb": "kb_a"}},
        {"text": "b", "_source_kb": "kb_b", "meta": {"_source_kb": "kb_b"}},
    ]
    assert pick_rerank_winner("q", passages, rerank_fn, ["kb_a", "kb_b"]) == "kb_b"

def test_rerank_winner_breaks_tie_by_higher_top1_score():
    from core.kb_router_tiebreak import pick_rerank_winner

    def rerank_fn(_query, passages, top_k):
        tied = []
        for item in passages:
            copy = dict(item)
            copy["rerank_score"] = 0.8
            tied.append(copy)
        return tied[:top_k]

    passages = [
        {"text": "a", "_source_kb": "kb_a", "score": 0.55, "meta": {"_source_kb": "kb_a"}},
        {"text": "b", "_source_kb": "kb_b", "score": 0.75, "meta": {"_source_kb": "kb_b"}},
    ]
    assert pick_rerank_winner("q", passages, rerank_fn, ["kb_a", "kb_b"]) == "kb_b"

def test_resolve_tiebreak_returns_none_when_rerank_unavailable():
    from core.kb_router import KBRouter

    def search_fn(_query, kb_name, _top_k):
        return [{"text": kb_name, "meta": {"source": kb_name, "order": 1}}]

    def broken_rerank(*_args, **_kwargs):
        raise RuntimeError("reranker unavailable")

    router = KBRouter(FakeEmbedding({"q": [1, 0]}), FakeManager({}))
    winner = router.resolve_tiebreak("q", ["kb_a", "kb_b"], search_fn, broken_rerank)
    assert winner is None

def test_resolve_tiebreak_accepts_candidate_score_inputs():
    from core.kb_router import CandidateScore, KBRouter

    def search_fn(_query, kb_name, _top_k):
        return [{"text": kb_name, "meta": {"source": kb_name, "order": 1}}]

    def rerank_fn(_query, passages, top_k):
        res = []
        for p in passages:
            copy = dict(p)
            copy["rerank_score"] = 0.9 if p["_source_kb"] == "kb_a" else 0.5
            res.append(copy)
        return res[:top_k]

    router = KBRouter(FakeEmbedding({"q": [1, 0]}), FakeManager({}))
    winner = router.resolve_tiebreak(
        "q", [CandidateScore("kb_a", 0.8), CandidateScore("kb_b", 0.79)], search_fn, rerank_fn
    )
    assert winner == "kb_a"

def test_resolve_tiebreak_rejects_empty_candidates():
    from core.kb_router import KBRouter

    router = KBRouter(FakeEmbedding({"q": [1, 0]}), FakeManager({}))
    with pytest.raises(ValueError, match="at least one KB"):
        router.resolve_tiebreak("q", [], lambda *_args: [], None)

def test_resolve_tiebreak_composes_search_rrf_and_rerank():
    from core.kb_router import KBRouter

    def search_fn(_query, kb_name, top_k):
        return [
            {"text": f"{kb_name}-{i}", "score": 1.0 - i / 10, "meta": {"source": kb_name, "order": i}}
            for i in range(top_k)
        ]

    def rerank_fn(_query, passages, top_k):
        ranked = sorted(passages, key=lambda item: item["_source_kb"] == "kb_b", reverse=True)
        res = []
        for i, p in enumerate(ranked):
            copy = dict(p)
            copy["rerank_score"] = 1.0 - i / 10
            res.append(copy)
        return res[:top_k]

    router = KBRouter(FakeEmbedding({"q": [1, 0]}), FakeManager({}))
    assert router.resolve_tiebreak("q", ["kb_a", "kb_b"], search_fn, rerank_fn, top_k=2) == "kb_b"

def test_resolve_tiebreak_latency_under_1s_for_2_kbs():
    from core.kb_router import KBRouter

    def search_fn(_query, kb_name, _top_k):
        return [{"text": kb_name, "meta": {"source": kb_name, "order": 1}}]

    def rerank_fn(_query, passages, top_k):
        res = []
        for p in passages:
            copy = dict(p)
            copy["rerank_score"] = 0.8
            res.append(copy)
        return res[:top_k]

    router = KBRouter(FakeEmbedding({"q": [1, 0]}), FakeManager({}))
    start = time.perf_counter()
    router.resolve_tiebreak("q", ["kb_a", "kb_b"], search_fn, rerank_fn)
    assert time.perf_counter() - start < 1.0
