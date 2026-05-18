"""
Tests for topic-level deduplication in core/context.py

Covers: deduplicate_by_article_topic, _deduplicate_by_role_rank, _get_topic_key
"""

from unittest.mock import patch

import pytest


# ---------- Helpers to build test items ----------

def _make_item(text="chunk text", article="Điều 1", source="doc.txt",
               role="", rank="", rerank_score=0.5):
    """Build a minimal context item dict."""
    meta = {"source": source, "article": article}
    if role:
        meta["role"] = role
    if rank:
        meta["rank"] = rank
    return {"text": text, "meta": meta, "rerank_score": rerank_score}


# =========================================================
# _get_topic_key
# =========================================================

class TestGetTopicKey:
    """Tests for _get_topic_key helper."""

    def test_returns_key_when_role_and_rank_present(self):
        from core.context import _get_topic_key

        item = _make_item(role="giang_vien", rank="chinh")
        assert _get_topic_key(item) == "giang_vien_chinh"

    def test_returns_none_when_rank_is_khac(self):
        from core.context import _get_topic_key

        item = _make_item(role="giang_vien", rank="khac")
        assert _get_topic_key(item) is None

    def test_returns_none_when_role_missing(self):
        from core.context import _get_topic_key

        item = _make_item()  # no role/rank in meta
        # Patch text-based fallback to also return khac
        with patch("core.context.detect_role_rank_from_chunk",
                   return_value=("khac", "khac")):
            assert _get_topic_key(item) is None

    def test_text_fallback_when_meta_absent(self):
        from core.context import _get_topic_key

        item = _make_item(text="giảng viên chính")
        with patch("core.context.detect_role_rank_from_chunk",
                   return_value=("giang_vien", "chinh")):
            assert _get_topic_key(item) == "giang_vien_chinh"


# =========================================================
# _deduplicate_by_role_rank
# =========================================================

class TestDeduplicateByRoleRank:
    """Tests for _deduplicate_by_role_rank."""

    def test_empty_list(self):
        from core.context import _deduplicate_by_role_rank

        assert _deduplicate_by_role_rank([]) == []

    def test_single_item(self):
        from core.context import _deduplicate_by_role_rank

        items = [_make_item()]
        assert _deduplicate_by_role_rank(items) == items

    def test_collapses_same_role_rank(self):
        from core.context import _deduplicate_by_role_rank

        items = [
            _make_item(article="Điều 23", role="giang_vien", rank="chinh",
                       rerank_score=0.90),
            _make_item(article="Điều 26", role="giang_vien", rank="chinh",
                       rerank_score=0.95),
            _make_item(article="Điều 29", role="giang_vien", rank="chinh",
                       rerank_score=0.88),
        ]
        result = _deduplicate_by_role_rank(items)

        assert len(result) == 1
        # Should keep the highest-scoring item (Điều 26)
        assert result[0]["meta"]["article"] == "Điều 26"

    def test_preserves_different_topics(self):
        from core.context import _deduplicate_by_role_rank

        items = [
            _make_item(role="giang_vien", rank="chinh", rerank_score=0.9),
            _make_item(role="giang_vien", rank="cao_cap", rerank_score=0.8),
        ]
        result = _deduplicate_by_role_rank(items)

        # Different rank → both kept
        assert len(result) == 2

    def test_keeps_no_topic_items(self):
        from core.context import _deduplicate_by_role_rank

        with patch("core.context.detect_role_rank_from_chunk",
                   return_value=("khac", "khac")):
            items = [
                _make_item(text="general text a"),
                _make_item(text="general text b"),
            ]
            result = _deduplicate_by_role_rank(items)
            assert len(result) == 2


# =========================================================
# deduplicate_by_article_topic (end-to-end)
# =========================================================

class TestDeduplicateByArticleTopic:
    """End-to-end tests combining article-level + topic-level dedup."""

    def test_empty(self):
        from core.context import deduplicate_by_article_topic
        assert deduplicate_by_article_topic([]) == []

    def test_single_item(self):
        from core.context import deduplicate_by_article_topic

        items = [_make_item()]
        assert deduplicate_by_article_topic(items) == items

    def test_same_article_keeps_best(self):
        from core.context import deduplicate_by_article_topic

        items = [
            _make_item(article="Điều 5", rerank_score=0.7, source="a.txt"),
            _make_item(article="Điều 5", rerank_score=0.9, source="a.txt"),
        ]
        result = deduplicate_by_article_topic(items)

        assert len(result) == 1
        assert result[0]["rerank_score"] == 0.9

    def test_condition_query_prefers_tiep_condition_chunk(self):
        from core.context import deduplicate_by_article_topic

        items = [
            _make_item(
                text="Điều 23. Giảng viên chính\n1. Yêu cầu về phẩm chất và năng lực\nNội dung phẩm chất.",
                article="Điều 23",
                rerank_score=0.95,
            ),
            _make_item(
                text="Điều 23. Giảng viên chính\n(tiếp)\n2. Điều kiện cần có\na) Bằng cấp\nCó bằng thạc sĩ.",
                article="Điều 23",
                rerank_score=0.50,
            ),
        ]

        result = deduplicate_by_article_topic(
            items,
            query="giảng viên chính cần điều kiện gì?",
        )

        assert len(result) == 1
        assert "2. Điều kiện cần có" in result[0]["text"]

    def test_article_then_topic_dedup(self):
        """Different articles, same role+rank → now KEPT (topic dedup disabled).

        Art.23 and Art.26 define giảng viên chính for different institution types.
        They contain distinct conditions and should both be kept for LLM context.
        """
        from core.context import deduplicate_by_article_topic

        items = [
            _make_item(article="Điều 23", role="giang_vien", rank="chinh",
                       rerank_score=0.90),
            _make_item(article="Điều 26", role="giang_vien", rank="chinh",
                       rerank_score=0.95),
        ]
        result = deduplicate_by_article_topic(items)

        # Different article numbers → both kept (topic dedup disabled)
        assert len(result) == 2
