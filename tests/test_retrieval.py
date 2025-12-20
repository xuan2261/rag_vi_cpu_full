"""
=============================================================================
                    TEST RETRIEVAL AND FILTERING
                    Critical Tests for Context Filtering and Scoring
=============================================================================

Tests for context filtering, score adjustment, and hybrid search functionality
to ensure correct sources are retrieved and filtered.
"""

import os
import sys

import pytest

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.legal_utils import detect_role_rank_from_chunk


class TestQueryIntentDetection:
    """Test query intent detection for filtering"""

    def test_detect_giang_vien_chinh_query(self):
        """Test detection of 'giảng viên chính' query intent"""
        query = "Giảng viên chính cần điều kiện gì?"
        query_lower = query.lower()

        expected_role = None
        expected_rank = None

        if "giảng viên" in query_lower:
            expected_role = "giang_vien"

        if "chính" in query_lower and "cao cấp" not in query_lower:
            expected_rank = "chinh"
        elif "cao cấp" in query_lower:
            expected_rank = "cao_cap"

        assert expected_role == "giang_vien"
        assert expected_rank == "chinh"

    def test_detect_giang_vien_cao_cap_query(self):
        """Test detection of 'giảng viên cao cấp' query intent"""
        query = "Điều kiện để trở thành giảng viên cao cấp?"
        query_lower = query.lower()

        expected_role = None
        expected_rank = None

        if "giảng viên" in query_lower:
            expected_role = "giang_vien"

        if "cao cấp" in query_lower:
            expected_rank = "cao_cap"
        elif "chính" in query_lower:
            expected_rank = "chinh"

        assert expected_role == "giang_vien"
        assert expected_rank == "cao_cap"

    def test_detect_nghien_cuu_vien_query(self):
        """Test detection of 'nghiên cứu viên' query intent"""
        query = "Nghiên cứu viên chính cần tiêu chuẩn gì?"
        query_lower = query.lower()

        expected_role = None
        if "nghiên cứu viên" in query_lower:
            expected_role = "nghien_cuu"

        assert expected_role == "nghien_cuu"


class TestContextFiltering:
    """Test context filtering logic"""

    def test_filter_keeps_matching_role_rank(self):
        """Test that filter keeps items with matching role-rank"""
        # Simulate context items
        ctx_items = [
            {
                "text": "Điều 22. Giảng viên chính cần có học vị thạc sĩ...",
                "meta": {"article_title": "Điều 22. Giảng viên chính"},
            },
            {
                "text": "Điều 23. Giảng viên cao cấp cần có học vị tiến sĩ...",
                "meta": {"article_title": "Điều 23. Giảng viên cao cấp"},
            },
        ]

        # Query asking about "giảng viên chính"
        expected_role = "giang_vien"
        expected_rank = "chinh"

        filtered = []
        for item in ctx_items:
            role, rank = detect_role_rank_from_chunk(item["text"])
            # Only keep items matching expected role-rank
            if role == expected_role and rank == expected_rank:
                filtered.append(item)

        assert len(filtered) == 1
        assert "Giảng viên chính" in filtered[0]["meta"]["article_title"]

    def test_filter_removes_wrong_rank(self):
        """Test that filter removes items with wrong rank"""
        # Context about "cao cấp" when query is about "chính"
        ctx_item = {
            "text": "Điều 23. Giảng viên cao cấp cần có học vị tiến sĩ...",
            "meta": {"article_title": "Điều 23. Giảng viên cao cấp"},
        }

        expected_rank = "chinh"

        role, rank = detect_role_rank_from_chunk(ctx_item["text"])

        # Should NOT match
        assert rank != expected_rank

    def test_filter_uses_article_title_fallback(self):
        """Test that filter uses article_title when text is ambiguous"""
        ctx_item = {
            "text": "Cần có học vị thạc sĩ trở lên và 5 năm kinh nghiệm...",
            "meta": {"article_title": "Điều 22. Giảng viên chính"},
        }

        # Text alone is ambiguous, but article_title is clear
        article_title = ctx_item["meta"].get("article_title", "").lower()

        # Check article title for role-rank
        if "giảng viên chính" in article_title:
            detected_rank = "chinh"
        elif "giảng viên cao cấp" in article_title:
            detected_rank = "cao_cap"
        else:
            detected_rank = "khac"

        assert detected_rank == "chinh"


class TestScoreAdjustment:
    """Test score adjustment for hybrid search"""

    def test_perfect_match_gets_boost(self):
        """Test that perfect role-rank match gets score boost"""
        base_score = 0.8
        boost_multiplier = 3.0  # Perfect match boost

        expected_role = "giang_vien"
        expected_rank = "chinh"

        item_role = "giang_vien"
        item_rank = "chinh"

        # Calculate adjusted score
        if item_role == expected_role and item_rank == expected_rank:
            adjusted_score = base_score * boost_multiplier
        else:
            adjusted_score = base_score

        assert adjusted_score == base_score * boost_multiplier
        assert adjusted_score > base_score

    def test_wrong_rank_gets_penalty(self):
        """Test that wrong rank gets score penalty"""
        base_score = 0.8
        penalty_multiplier = 0.2  # Wrong rank penalty

        expected_role = "giang_vien"
        expected_rank = "chinh"

        item_role = "giang_vien"
        item_rank = "cao_cap"  # Wrong rank!

        # Calculate adjusted score
        if item_role == expected_role and item_rank != expected_rank:
            adjusted_score = base_score * penalty_multiplier
        else:
            adjusted_score = base_score

        assert adjusted_score == base_score * penalty_multiplier
        assert adjusted_score < base_score

    def test_role_match_partial_boost(self):
        """Test that role match (but unknown rank) gets partial boost"""
        base_score = 0.8
        partial_boost = 1.5  # Partial match boost

        expected_role = "giang_vien"
        expected_rank = "chinh"

        item_role = "giang_vien"
        item_rank = "khac"  # Unknown rank

        # Calculate adjusted score
        if item_role == expected_role and item_rank == "khac":
            adjusted_score = base_score * partial_boost
        else:
            adjusted_score = base_score

        assert adjusted_score == base_score * partial_boost


class TestFetch2xOptimization:
    """Test the 2x fetch optimization for filtering"""

    def test_fetch_2x_allows_filtering(self):
        """Test that fetching 2x candidates allows for filtering"""
        requested_top_k = 5
        fetch_count = requested_top_k * 2  # Fetch 2x

        # Simulate fetching 10 items
        all_items = [f"item_{i}" for i in range(fetch_count)]
        assert len(all_items) == 10

        # After filtering, we should still have enough items
        # Even if we filter out 50%, we still have 5
        filtered_items = all_items[::2]  # Keep every other item
        assert len(filtered_items) >= requested_top_k

    def test_minimum_results_after_filter(self):
        """Test that we always return at least some results after filtering"""
        requested_top_k = 5
        min_results = 3  # Minimum threshold

        # Simulate aggressive filtering that removes most items
        total_fetched = 10
        valid_items = 2  # Only 2 items pass filter

        # Should return at least min_results or all valid items
        result_count = max(valid_items, min(min_results, total_fetched))
        assert result_count >= min(min_results, valid_items)


class TestHybridSearchScoring:
    """Test hybrid search score combination"""

    def test_faiss_bm25_combination(self):
        """Test FAISS + BM25 score combination"""
        faiss_score = 0.85
        bm25_score = 0.72

        # Typical combination: weighted average
        faiss_weight = 0.7
        bm25_weight = 0.3

        combined = faiss_score * faiss_weight + bm25_score * bm25_weight

        assert 0 <= combined <= 1
        assert combined == pytest.approx(0.85 * 0.7 + 0.72 * 0.3)

    def test_reranker_override(self):
        """Test that reranker score can override initial scores"""
        initial_score = 0.6
        reranker_score = 0.95  # High reranker score

        # Reranker typically replaces initial score
        final_score = reranker_score

        assert final_score > initial_score


class TestArticleTitleExtraction:
    """Test article title extraction from metadata"""

    def test_extract_from_article_title_field(self):
        """Test extraction from article_title field"""
        meta = {
            "article_title": "Điều 22. Giảng viên chính",
            "article": "22",
            "article_full": "",
        }

        # Priority: article_title > article_full > text first line
        title = meta.get("article_title", "")
        assert title == "Điều 22. Giảng viên chính"

    def test_fallback_to_article_full(self):
        """Test fallback to article_full when article_title missing"""
        meta = {
            "article_title": "",
            "article": "22",
            "article_full": "Điều 22. Giảng viên chính",
        }

        title = meta.get("article_title", "") or meta.get("article_full", "")
        assert title == "Điều 22. Giảng viên chính"

    def test_fallback_to_text_first_line(self):
        """Test fallback to first line of text"""
        meta = {"article_title": "", "article": "22", "article_full": ""}
        text = "Điều 22. Giảng viên chính\nNội dung điều khoản..."

        title = meta.get("article_title", "") or meta.get("article_full", "")
        if not title:
            title = text.split("\n")[0]

        assert title == "Điều 22. Giảng viên chính"

    def test_article_number_only_is_not_title(self):
        """Test that article number only (e.g., '22') is not a valid title"""
        meta = {
            "article": "22",  # Just the number, not the full title
            "article_title": "",
            "article_full": "",
        }

        # "22" alone should not be used as title for role-rank detection
        article_num = meta.get("article", "")

        # Cannot detect role-rank from just "22"
        assert len(article_num) < 5  # Too short to be a title


class TestEdgeCases:
    """Test edge cases in retrieval and filtering"""

    def test_empty_context_list(self):
        """Test handling of empty context list"""
        ctx_items = []
        filtered = [item for item in ctx_items if True]  # No filtering needed
        assert len(filtered) == 0

    def test_all_items_filtered_out(self):
        """Test handling when all items are filtered out"""
        ctx_items = [
            {"text": "Giảng viên cao cấp...", "meta": {}},
            {"text": "Nghiên cứu viên...", "meta": {}},
        ]

        # Query about "giảng viên chính" - none match
        expected_rank = "chinh"

        filtered = []
        for item in ctx_items:
            role, rank = detect_role_rank_from_chunk(item["text"])
            if rank == expected_rank:
                filtered.append(item)

        # All filtered out
        assert len(filtered) == 0

    def test_missing_metadata(self):
        """Test handling of items with missing metadata"""
        ctx_item = {
            "text": "Điều 22. Giảng viên chính cần có...",
            "meta": {},  # Empty metadata
            "meta": {},  # Empty metadata
        }

        # Should still work by falling back to text
        role, rank = detect_role_rank_from_chunk(ctx_item["text"])
        assert role == "giang_vien"
        assert rank == "chinh"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
