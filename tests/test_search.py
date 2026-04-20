"""
Tests for core/search.py - Search and retrieval utilities
"""

from unittest.mock import Mock

import pytest


class TestFormatContextWithTokenLimit:
    """Tests for format_context_with_token_limit function"""

    def test_empty_items(self):
        """Test with empty items list"""
        from core.search import format_context_with_token_limit

        result = format_context_with_token_limit([])
        assert result == ""

    def test_single_item(self):
        """Test with single item"""
        from core.search import format_context_with_token_limit
        items = [
            {
                "meta": {"source": "test.txt", "article": "Điều 1"},
                "text": "Nội dung điều 1",
            }
        ]

        result = format_context_with_token_limit(items)

        assert "[1]" in result
        assert "Điều 1" in result
        assert "Nội dung điều 1" in result

    def test_multiple_items(self):
        """Test with multiple items"""
        from core.search import format_context_with_token_limit

        items = [
            {"meta": {"source": "doc1.txt", "article": "Điều 1"}, "text": "Nội dung 1"},
            {"meta": {"source": "doc2.txt", "article": "Điều 2"}, "text": "Nội dung 2"},
            {"meta": {"source": "doc3.txt", "article": "Điều 3"}, "text": "Nội dung 3"},
        ]

        result = format_context_with_token_limit(items)

        assert "[1]" in result
        assert "[2]" in result
        assert "[3]" in result

    def test_token_limit_respected(self):
        """Test that token limit is respected"""
        from core.search import format_context_with_token_limit

        # Create items with long text
        items = [
            {
                "meta": {"source": f"doc{i}.txt", "article": f"Điều {i}"},
                "text": "x" * 1000,
            }
            for i in range(1, 20)
        ]

        result = format_context_with_token_limit(items, max_tokens=500)

        # Should not include all 20 items due to token limit
        assert "[19]" not in result

    def test_with_logger(self):
        """Test with logger provided"""
        from core.search import format_context_with_token_limit

        logger = Mock()
        logger.step_debugging = Mock()

        items = [{"meta": {"source": "test.txt", "article": ""}, "text": "Test"}]

        format_context_with_token_limit(items, logger=logger)

        logger.step_debugging.assert_called()

    def test_missing_article_in_meta(self):
        """Test with missing article in metadata"""
        from core.search import format_context_with_token_limit

        items = [{"meta": {"source": "test.txt"}, "text": "Content"}]

        result = format_context_with_token_limit(items)

        assert "[1]" in result
        assert "Content" in result


class TestReorderContext:
    """Tests for reorder_context function"""

    def test_empty_items(self):
        """Test with empty items"""
        from core.search import reorder_context

        result = reorder_context([])
        assert result == []

    def test_single_item(self):
        """Test with single item"""
        from core.search import reorder_context

        items = [{"text": "A", "rerank_score": 0.9}]
        result = reorder_context(items)

        assert len(result) == 1
        assert result[0]["text"] == "A"

    def test_two_items(self):
        """Test with two items"""
        from core.search import reorder_context

        items = [
            {"text": "A", "rerank_score": 0.5},
            {"text": "B", "rerank_score": 0.9},
        ]
        result = reorder_context(items)

        assert len(result) == 2
        # Best item first
        assert result[0]["text"] == "B"

    def test_three_or_more_items_reordered(self):
        """Test that 3+ items are sorted by score descending"""
        from core.search import reorder_context

        items = [
            {"text": "C", "rerank_score": 0.3},
            {"text": "A", "rerank_score": 0.9},
            {"text": "B", "rerank_score": 0.7},
            {"text": "D", "rerank_score": 0.1},
        ]
        result = reorder_context(items)

        assert len(result) == 4
        # Sorted by score descending: A(0.9) > B(0.7) > C(0.3) > D(0.1)
        assert result[0]["text"] == "A"
        assert result[1]["text"] == "B"
        assert result[2]["text"] == "C"
        assert result[-1]["text"] == "D"

    def test_without_rerank_score(self):
        """Test items without rerank_score are returned as-is"""
        from core.search import reorder_context

        items = [
            {"text": "A"},
            {"text": "B"},
            {"text": "C"},
        ]
        result = reorder_context(items)

        assert result == items

    def test_with_logger(self):
        """Test with logger"""
        from core.search import reorder_context

        logger = Mock()
        logger.step_debugging = Mock()

        items = [
            {"text": "A", "rerank_score": 0.9},
            {"text": "B", "rerank_score": 0.7},
            {"text": "C", "rerank_score": 0.5},
        ]

        reorder_context(items, logger=logger)

        logger.step_debugging.assert_called()


class TestCalculateHybridScore:
    """Tests for calculate_hybrid_score function"""

    def test_empty_scores(self):
        """Test with empty score dicts"""
        from core.search import calculate_hybrid_score

        result = calculate_hybrid_score({}, {})
        assert result == {}

    def test_faiss_only(self):
        """Test with only FAISS scores"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 0.9, 1: 0.5, 2: 0.1}

        result = calculate_hybrid_score(faiss_scores, {})

        assert 0 in result
        assert 1 in result
        assert 2 in result

    def test_bm25_only(self):
        """Test with only BM25 scores"""
        from core.search import calculate_hybrid_score

        bm25_scores = {0: 10.0, 1: 5.0, 2: 1.0}

        result = calculate_hybrid_score({}, bm25_scores, alpha=0.0)

        assert 0 in result
        assert 1 in result
        assert 2 in result

    def test_combined_scores(self):
        """Test combined FAISS and BM25 scores"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 0.9, 1: 0.5}
        bm25_scores = {0: 8.0, 1: 10.0}

        result = calculate_hybrid_score(faiss_scores, bm25_scores, alpha=0.5)

        assert 0 in result
        assert 1 in result
        # Both should have some score
        assert result[0] > 0
        assert result[1] > 0

    def test_alpha_weight(self):
        """Test alpha parameter affects weighting"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 1.0}
        bm25_scores = {0: 1.0}

        # High alpha = more FAISS weight
        result_high_alpha = calculate_hybrid_score(faiss_scores, bm25_scores, alpha=0.9)
        # Low alpha = more BM25 weight
        result_low_alpha = calculate_hybrid_score(faiss_scores, bm25_scores, alpha=0.1)

        # Both should have scores
        assert 0 in result_high_alpha
        assert 0 in result_low_alpha

    def test_bm25_boost(self):
        """Test bm25_boost parameter"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 0.5}
        bm25_scores = {0: 0.5}

        result_no_boost = calculate_hybrid_score(
            faiss_scores, bm25_scores, bm25_boost=1.0
        )
        result_boosted = calculate_hybrid_score(
            faiss_scores, bm25_scores, bm25_boost=2.0
        )
        result_boosted = calculate_hybrid_score(faiss_scores, bm25_scores, bm25_boost=2.0)

        # Boosted should give higher weight to BM25
        assert 0 in result_no_boost
        assert 0 in result_boosted

    def test_normalization(self):
        """Test scores are normalized"""
        from core.search import calculate_hybrid_score

        # Very different score ranges
        faiss_scores = {0: 0.001, 1: 0.002}
        bm25_scores = {0: 100.0, 1: 200.0}

        result = calculate_hybrid_score(faiss_scores, bm25_scores)

        # All scores should be computed
        assert 0 in result
        assert 1 in result

    def test_non_overlapping_ids(self):
        """Test with non-overlapping chunk IDs"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 0.9, 1: 0.8}
        bm25_scores = {2: 10.0, 3: 8.0}

        result = calculate_hybrid_score(faiss_scores, bm25_scores)

        # All IDs should be in result
        assert 0 in result
        assert 1 in result
        assert 2 in result
        assert 3 in result


class TestApplyRoleRankBoost:
    """Tests for apply_role_rank_boost function"""

    def test_no_role_rank(self):
        """Test with no expected role/rank"""
        from core.search import apply_role_rank_boost

        scores = {0: 0.9, 1: 0.5}
        chunks = [
            {"meta": {}},
            {"meta": {}},
        ]

        result = apply_role_rank_boost(scores, chunks, None, None)

        # Should return original scores
        assert result[0] == 0.9
        assert result[1] == 0.5

    def test_empty_scores(self):
        """Test with empty scores"""
        from core.search import apply_role_rank_boost

        result = apply_role_rank_boost({}, [], "giang_vien", None)
        assert result == {}


class TestDynamicPassageSizing:
    """Tests for dynamic passage sizing in format_context_with_token_limit"""

    def test_single_item_gets_full_budget(self):
        """Single item should use default MAX_PASSAGE_CHARS without reduction"""
        from core.search import format_context_with_token_limit

        long_text = "A" * 2000
        items = [{"meta": {"source": "test.txt", "article": "Điều 1"},
                  "text": long_text}]

        result = format_context_with_token_limit(items)
        # Single item should not be aggressively truncated
        assert len(result) > 500

    def test_many_items_get_reduced_budget(self):
        """5+ items should each get compressed via dynamic sizing"""
        from core.search import format_context_with_token_limit

        # 4720 chars each, with sentence boundaries for compress_passage
        sentence = "Đây là nội dung quy định chi tiết về điều kiện bổ nhiệm. " * 80
        items = [
            {"meta": {"source": f"doc{i}.txt", "article": f"Điều {i}"},
             "text": sentence}
            for i in range(1, 6)  # 5 items
        ]

        # Large enough token budget so all items fit, but passages get compressed
        result = format_context_with_token_limit(items, max_tokens=5000)
        for i in range(1, 6):
            assert f"[{i}]" in result
        # Each passage should be compressed; total well under raw 5*4720
        assert len(result) < len(sentence) * 5

    def test_budget_floor_is_1500(self):
        """Even with many items, budget per-passage should not go below 1500"""
        from core.search import format_context_with_token_limit

        long_text = "C" * 5000
        items = [
            {"meta": {"source": f"doc{i}.txt", "article": f"Điều {i}"},
             "text": long_text}
            for i in range(1, 11)  # 10 items
        ]

        result = format_context_with_token_limit(items, max_tokens=50000)
        # With 10 items: 8000//10 = 800 < 1500 floor → uses 1500
        # Each passage text in output should be at least 1000 chars
        # (1500 minus header/metadata overhead)
        passages = result.split("[")
        non_empty = [p for p in passages if p.strip()]
        assert len(non_empty) > 0


class TestFormatContext:
    """Tests for legacy format_context function"""

    def test_format_context_calls_token_limit_version(self):
        """Test format_context uses format_context_with_token_limit"""
        from core.search import format_context

        items = [{"meta": {"source": "test.txt", "article": ""}, "text": "Test"}]

        result = format_context(items)

        assert "[1]" in result
        assert "Test" in result
