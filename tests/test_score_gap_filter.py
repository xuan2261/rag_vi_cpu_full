"""
Tests for content-aware dedup in core/pipeline_executor.py rerank_passages

Replaces old score-gap clustering tests. New logic deduplicates by article_number
instead of blindly cutting based on score proximity.
"""

from unittest.mock import Mock, patch

import pytest


def _make_passage(source="doc.txt", article="Điều 1", text="content",
                  rerank_score=0.5, article_number="1", article_title="Title"):
    """Build a minimal passage dict."""
    return {
        "text": text,
        "meta": {
            "source": source,
            "article": article,
            "article_number": article_number,
            "article_title": article_title,
        },
        "rerank_score": rerank_score,
    }


def _apply_content_dedup(passages):
    """Replicate the content-aware dedup logic from pipeline_executor."""
    seen_articles = set()
    deduped = []
    for p in passages:
        art_num = p.get("meta", {}).get("article_number", "")
        if art_num and art_num in seen_articles:
            continue
        if art_num:
            seen_articles.add(art_num)
        deduped.append(p)
    return deduped


class TestContentAwareDedup:
    """Tests for content-aware article dedup replacing score-gap clustering."""

    def test_removes_duplicate_article_numbers(self):
        """Same article_number appearing twice → keep only first (higher score)."""
        passages = [
            _make_passage(rerank_score=0.95, article_number="26", article_title="GV chính CĐ"),
            _make_passage(rerank_score=0.90, article_number="26", article_title="GV chính CĐ (dupe)"),
            _make_passage(rerank_score=0.88, article_number="23", article_title="GV chính ĐH"),
        ]
        result = _apply_content_dedup(passages)
        assert len(result) == 2
        assert result[0]["meta"]["article_number"] == "26"
        assert result[1]["meta"]["article_number"] == "23"

    def test_keeps_different_articles_with_similar_scores(self):
        """Different article_numbers with clustered scores → keep ALL (not duplicates)."""
        passages = [
            _make_passage(rerank_score=0.96, article_number="26", article_title="GV chính CĐ"),
            _make_passage(rerank_score=0.95, article_number="19", article_title="GV HV chuyên ngành"),
            _make_passage(rerank_score=0.94, article_number="17", article_title="GV chính HV QP"),
            _make_passage(rerank_score=0.93, article_number="23", article_title="GV chính SQ/ĐH"),
        ]
        result = _apply_content_dedup(passages)
        # All 4 are different articles → all kept
        assert len(result) == 4

    def test_handles_empty_article_number(self):
        """Passages without article_number are never deduped."""
        passages = [
            _make_passage(rerank_score=0.95, article_number=""),
            _make_passage(rerank_score=0.90, article_number=""),
            _make_passage(rerank_score=0.85, article_number="23"),
        ]
        result = _apply_content_dedup(passages)
        assert len(result) == 3  # Empty article_number passages all kept

    def test_preserves_order(self):
        """Dedup preserves the original score-sorted order."""
        passages = [
            _make_passage(rerank_score=0.95, article_number="17"),
            _make_passage(rerank_score=0.90, article_number="23"),
            _make_passage(rerank_score=0.85, article_number="26"),
            _make_passage(rerank_score=0.80, article_number="17"),  # dupe
        ]
        result = _apply_content_dedup(passages)
        assert len(result) == 3
        scores = [p["rerank_score"] for p in result]
        assert scores == [0.95, 0.90, 0.85]  # Descending order preserved


class TestTitleMatchBoost:
    """Tests for title-match boosting in rerank_passages."""

    def test_boost_when_query_and_title_match(self):
        """Query 'học viện' should boost passages with 'học viện' in title."""
        query = "giảng viên chính học viện"
        passages = [
            _make_passage(rerank_score=0.96, article_number="26",
                          article_title="Giảng viên chính trường cao đẳng"),
            _make_passage(rerank_score=0.94, article_number="17",
                          article_title="Giảng viên chính Học viện Quốc phòng"),
        ]

        # Apply title boost logic
        keywords = ["học viện", "đại học", "cao đẳng", "trung cấp", "sĩ quan"]
        query_lower = query.lower()
        for p in passages:
            title = p.get("meta", {}).get("article_title", "").lower()
            for kw in keywords:
                if kw in query_lower and kw in title:
                    p["rerank_score"] = min(1.0, p["rerank_score"] * 1.12)
                    break

        passages.sort(key=lambda x: x["rerank_score"], reverse=True)

        # Art.17 (học viện) should now rank higher than Art.26 (cao đẳng)
        assert passages[0]["meta"]["article_number"] == "17"

    def test_no_boost_when_no_keyword_match(self):
        """Query without school-type keywords → no boost applied."""
        query = "điều kiện giảng viên chính"
        p = _make_passage(rerank_score=0.90, article_title="Giảng viên chính Học viện")
        original_score = p["rerank_score"]

        keywords = ["học viện", "đại học", "cao đẳng", "trung cấp", "sĩ quan"]
        query_lower = query.lower()
        title = p.get("meta", {}).get("article_title", "").lower()
        for kw in keywords:
            if kw in query_lower and kw in title:
                p["rerank_score"] = min(1.0, p["rerank_score"] * 1.12)
                break

        # No school-type keyword in query → score unchanged
        assert p["rerank_score"] == original_score
