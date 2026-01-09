"""
Tests for RRF Fusion module.
"""
import pytest
from core.rrf_fusion import (
    fuse_with_rrf,
    generate_query_variants_rules,
)


class TestRRFFusion:
    """Test RRF fusion algorithm"""

    def test_rrf_fusion_basic(self):
        """Test RRF fusion with simple ranked lists"""
        list1 = [
            {"meta": {"source": "doc1", "order": 1}, "text": "a"},
            {"meta": {"source": "doc2", "order": 1}, "text": "b"},
        ]
        list2 = [
            {"meta": {"source": "doc2", "order": 1}, "text": "b"},
            {"meta": {"source": "doc3", "order": 1}, "text": "c"},
        ]

        fused = fuse_with_rrf([list1, list2], k=60, top_n=3)

        # doc2 should rank highest (appears in both lists)
        assert fused[0]["meta"]["source"] == "doc2"
        assert len(fused) == 3
        assert "rrf_score" in fused[0]

    def test_rrf_fusion_single_list(self):
        """Test RRF with single list returns same order"""
        docs = [
            {"meta": {"source": "doc1", "order": 0}, "text": "first"},
            {"meta": {"source": "doc2", "order": 1}, "text": "second"},
        ]

        fused = fuse_with_rrf([docs], k=60, top_n=5)

        assert len(fused) == 2
        assert fused[0]["meta"]["source"] == "doc1"

    def test_rrf_fusion_empty_list(self):
        """Test RRF with empty input"""
        fused = fuse_with_rrf([], k=60, top_n=5)
        assert fused == []

    def test_rrf_score_calculation(self):
        """Test RRF score is calculated correctly"""
        # Doc appears at rank 1 in both lists
        list1 = [{"meta": {"source": "doc1", "order": 0}, "text": "a"}]
        list2 = [{"meta": {"source": "doc1", "order": 0}, "text": "a"}]

        fused = fuse_with_rrf([list1, list2], k=60, top_n=1)

        # RRF score = 1/(60+1) + 1/(60+1) = 2/61
        expected_score = 2.0 / 61.0
        assert abs(fused[0]["rrf_score"] - expected_score) < 0.0001


class TestQueryVariantsRules:
    """Test rule-based query expansion"""

    def test_query_variants_basic(self):
        """Test basic query variant generation"""
        variants = generate_query_variants_rules("điều kiện giảng viên")

        assert len(variants) >= 1
        assert variants[0] == "điều kiện giảng viên"

    def test_query_variants_with_synonym(self):
        """Test query expansion with known synonym"""
        variants = generate_query_variants_rules("quy định về nghĩa vụ")

        assert len(variants) >= 1
        # Original should always be first
        assert variants[0] == "quy định về nghĩa vụ"

    def test_query_variants_max_limit(self):
        """Test max variants limit is respected"""
        variants = generate_query_variants_rules(
            "quy định điều kiện nghĩa vụ giảng viên",
            max_variants=2
        )

        assert len(variants) <= 2

    def test_query_variants_no_match(self):
        """Test query with no matching synonyms"""
        variants = generate_query_variants_rules("unknown query text")

        assert len(variants) == 1
        assert variants[0] == "unknown query text"


class TestRRFIntegration:
    """Integration tests for RRF fusion"""

    def test_rrf_preserves_doc_structure(self):
        """Test that RRF preserves document structure"""
        docs = [
            {
                "meta": {"source": "test.pdf", "order": 0, "title": "Test Doc"},
                "text": "Some content here",
                "extra_field": "preserved"
            }
        ]

        fused = fuse_with_rrf([docs], k=60, top_n=5)

        assert fused[0]["meta"]["title"] == "Test Doc"
        assert fused[0]["text"] == "Some content here"
        assert fused[0]["extra_field"] == "preserved"

    def test_rrf_deduplication(self):
        """Test that RRF deduplicates across lists"""
        # Same doc in multiple lists
        doc = {"meta": {"source": "doc1", "order": 0}, "text": "content"}
        list1 = [doc]
        list2 = [doc]
        list3 = [doc]

        fused = fuse_with_rrf([list1, list2, list3], k=60, top_n=5)

        # Should only have one result
        assert len(fused) == 1
