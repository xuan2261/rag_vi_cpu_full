"""Retry vs original retrieval scores must be compared on the same scale.

`best_retrieval_score` independently picks the best-available score field per
list (rerank_score → score → rrf_score). When the original path carried a
rerank_score (0–1 scale) but the retry path only produced an rrf_score
(~0.016 scale, or vice versa), `retry_score > original_score` compared
incompatible magnitudes and could swap in a genuinely worse result. A
like-for-like comparison must read the SAME field from both lists.
"""

from __future__ import annotations

from routes.retrieval_retry import best_retrieval_score, select_comparison_field


def test_select_comparison_field_prefers_field_present_in_both():
    original = [{"rerank_score": 0.50, "meta": {"source": "a"}}]
    retry = [{"rerank_score": 0.40, "rrf_score": 0.016, "meta": {"source": "b"}}]

    field = select_comparison_field(original, retry)
    assert field == "rerank_score"


def test_comparison_on_shared_field_is_like_for_like():
    # Original: strong rerank_score. Retry: weaker rerank_score but a high
    # raw rrf_score. The naive max-of-any-field comparison would mistake the
    # retry as better; the shared-field comparison must not.
    original = [{"rerank_score": 0.50, "meta": {"source": "a"}}]
    retry = [{"rerank_score": 0.40, "rrf_score": 0.9, "meta": {"source": "b"}}]

    field = select_comparison_field(original, retry)
    orig_score = best_retrieval_score(original, field=field)
    retry_score = best_retrieval_score(retry, field=field)

    assert field == "rerank_score"
    assert orig_score == 0.50
    assert retry_score == 0.40
    assert not (retry_score > orig_score), "retry wrongly judged better cross-scale"


def test_best_retrieval_score_field_param_reads_only_that_field():
    items = [{"rerank_score": 0.7, "rrf_score": 0.02, "meta": {}}]
    assert best_retrieval_score(items, field="rrf_score") == 0.02
    assert best_retrieval_score(items, field="rerank_score") == 0.7
    # Missing field falls back to 0.0 for that item.
    assert best_retrieval_score([{"meta": {}}], field="rerank_score") == 0.0


def test_best_retrieval_score_default_behaviour_unchanged():
    items = [{"score": 0.3, "meta": {}}]
    assert best_retrieval_score(items) == 0.3
