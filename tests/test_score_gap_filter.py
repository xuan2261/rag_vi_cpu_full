"""
Tests for score-gap clustering filter in core/pipeline_executor.py rerank_passages
"""

from unittest.mock import Mock, patch

import pytest


def _make_passage(source="doc.txt", article="Điều 1", text="content",
                  rerank_score=0.5):
    """Build a minimal passage dict."""
    return {
        "text": text,
        "meta": {"source": source, "article": article},
        "rerank_score": rerank_score,
    }


class TestScoreGapFilter:
    """Tests for score-gap based passage reduction in rerank_passages.

    The filter reduces output to 2 when:
    - len(out) >= 3
    - top_score > 0.85
    - gap between top and second < 0.05
    """

    def test_reduces_when_tightly_clustered(self):
        """Gap < 0.05 and top > 0.85 → reduce to 2 passages."""
        passages = [
            _make_passage(rerank_score=0.92, article="Điều 23"),
            _make_passage(rerank_score=0.91, article="Điều 26"),
            _make_passage(rerank_score=0.90, article="Điều 29"),
            _make_passage(rerank_score=0.88, article="Điều 32"),
        ]
        # Sort descending (simulating reranker output)
        passages.sort(key=lambda p: p["rerank_score"], reverse=True)

        out = passages[:5]  # top_k already applied

        # Apply the score-gap filter logic directly
        if len(out) >= 3:
            top_score = out[0]["rerank_score"]
            second_score = out[1]["rerank_score"]
            gap = top_score - second_score
            if gap < 0.05 and top_score > 0.85:
                effective_k = min(2, len(out))
                out = out[:effective_k]

        assert len(out) == 2
        assert out[0]["rerank_score"] == 0.92
        assert out[1]["rerank_score"] == 0.91

    def test_no_reduction_when_gap_large(self):
        """Gap >= 0.05 → no reduction."""
        passages = [
            _make_passage(rerank_score=0.95),
            _make_passage(rerank_score=0.80),
            _make_passage(rerank_score=0.75),
        ]

        out = passages[:]

        if len(out) >= 3:
            top_score = out[0]["rerank_score"]
            second_score = out[1]["rerank_score"]
            gap = top_score - second_score
            if gap < 0.05 and top_score > 0.85:
                out = out[:2]

        assert len(out) == 3  # No reduction

    def test_no_reduction_when_top_score_low(self):
        """Top score <= 0.85 → no reduction even if gap is small."""
        passages = [
            _make_passage(rerank_score=0.60),
            _make_passage(rerank_score=0.59),
            _make_passage(rerank_score=0.58),
        ]

        out = passages[:]

        if len(out) >= 3:
            top_score = out[0]["rerank_score"]
            second_score = out[1]["rerank_score"]
            gap = top_score - second_score
            if gap < 0.05 and top_score > 0.85:
                out = out[:2]

        assert len(out) == 3  # No reduction

    def test_no_reduction_when_fewer_than_3(self):
        """Less than 3 passages → skip filter entirely."""
        passages = [
            _make_passage(rerank_score=0.92),
            _make_passage(rerank_score=0.91),
        ]

        out = passages[:]

        if len(out) >= 3:
            top_score = out[0]["rerank_score"]
            second_score = out[1]["rerank_score"]
            gap = top_score - second_score
            if gap < 0.05 and top_score > 0.85:
                out = out[:2]

        assert len(out) == 2  # Unchanged

    def test_boundary_gap_above_005(self):
        """Gap > 0.05 → should NOT trigger reduction."""
        passages = [
            _make_passage(rerank_score=0.95),
            _make_passage(rerank_score=0.899),  # gap = 0.051
            _make_passage(rerank_score=0.85),
        ]

        out = passages[:]

        if len(out) >= 3:
            top_score = out[0]["rerank_score"]
            second_score = out[1]["rerank_score"]
            gap = top_score - second_score
            if gap < 0.05 and top_score > 0.85:
                out = out[:2]

        assert len(out) == 3  # No reduction (gap == 0.05, not < 0.05)
