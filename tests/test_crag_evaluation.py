"""
Tests for CRAG-lite evaluation module.
"""
import pytest
from core.crag_evaluation import (
    crag_lite_filter,
    grade_relevance_batch,
    rewrite_query,
)


class MockLLM:
    """Mock LLM that returns configurable responses"""

    def __init__(self, batch_response=None, rewrite_response=None):
        self.batch_response = batch_response or '[{"doc_id": 1, "score": 0.8}, {"doc_id": 2, "score": 0.3}]'
        self.rewrite_response = rewrite_response or '{"rewrites": ["new query 1", "new query 2"]}'

    def create_chat_completion(self, messages, **kwargs):
        content = messages[-1]["content"]
        if "Danh gia" in content:
            return {"choices": [{"message": {"content": self.batch_response}}]}
        else:
            return {"choices": [{"message": {"content": self.rewrite_response}}]}


class TestGradeRelevanceBatch:
    """Test batch relevance grading"""

    def test_batch_grading_basic(self):
        """Test basic batch grading returns scores"""
        llm = MockLLM()
        docs = [
            {"text": "Document about giang vien requirements", "meta": {}},
            {"text": "Irrelevant document about weather", "meta": {}},
        ]

        scores = grade_relevance_batch(llm, "dieu kien giang vien", docs)

        assert len(scores) == 2
        assert scores[0] == 0.8
        assert scores[1] == 0.3

    def test_batch_grading_empty_docs(self):
        """Test batch grading with empty docs list"""
        llm = MockLLM()
        scores = grade_relevance_batch(llm, "test query", [])
        assert scores == []

    def test_batch_grading_malformed_response(self):
        """Test batch grading with malformed LLM response"""
        llm = MockLLM(batch_response="not valid json")
        docs = [{"text": "test", "meta": {}}]

        scores = grade_relevance_batch(llm, "test", docs)

        # Should return default scores on failure
        assert len(scores) == 1
        assert scores[0] == 0.5


class TestRewriteQuery:
    """Test query rewriting"""

    def test_rewrite_returns_alternatives(self):
        """Test query rewrite returns alternative queries"""
        llm = MockLLM()
        rewrites = rewrite_query(llm, "original query")

        assert len(rewrites) == 2
        assert "new query 1" in rewrites

    def test_rewrite_malformed_response(self):
        """Test rewrite with malformed response returns empty"""
        llm = MockLLM(rewrite_response="invalid json")
        rewrites = rewrite_query(llm, "query")
        assert rewrites == []


class TestCragLiteFilter:
    """Test CRAG-lite filtering"""

    def test_filter_passes_relevant_docs(self):
        """Test that relevant docs pass the filter"""
        llm = MockLLM()
        docs = [
            {"text": "Relevant document about giang vien", "meta": {}},
            {"text": "Irrelevant document", "meta": {}},
        ]

        filtered, rewrites = crag_lite_filter(
            llm=llm,
            query="dieu kien giang vien",
            docs=docs,
            threshold=0.5
        )

        assert len(filtered) == 1
        assert filtered[0]["crag_score"] == 0.8
        assert rewrites is None

    def test_filter_triggers_rewrite_when_all_fail(self):
        """Test query rewrite is triggered when all docs fail threshold"""
        llm = MockLLM(batch_response='[{"doc_id": 1, "score": 0.2}]')
        docs = [{"text": "Bad document", "meta": {}}]

        filtered, rewrites = crag_lite_filter(
            llm=llm,
            query="test query",
            docs=docs,
            threshold=0.5
        )

        assert len(filtered) == 0
        assert rewrites is not None
        assert len(rewrites) == 2

    def test_filter_empty_docs(self):
        """Test filter with empty docs list"""
        llm = MockLLM()
        filtered, rewrites = crag_lite_filter(
            llm=llm,
            query="test",
            docs=[],
            threshold=0.5
        )

        assert filtered == []
        assert rewrites is None

    def test_filter_sorts_by_score(self):
        """Test that filtered docs are sorted by CRAG score"""
        llm = MockLLM(batch_response='[{"doc_id": 1, "score": 0.6}, {"doc_id": 2, "score": 0.9}]')
        docs = [
            {"text": "Doc 1", "meta": {}},
            {"text": "Doc 2", "meta": {}},
        ]

        filtered, _ = crag_lite_filter(
            llm=llm,
            query="test",
            docs=docs,
            threshold=0.5
        )

        assert len(filtered) == 2
        assert filtered[0]["crag_score"] == 0.9  # Higher score first
        assert filtered[1]["crag_score"] == 0.6

    def test_filter_attaches_scores_to_docs(self):
        """Test that CRAG scores are attached to the RETURNED documents.

        Scores are attached to shallow copies so the caller's input dicts stay
        unmodified; the consumer reads scores off the returned list.
        """
        llm = MockLLM()
        docs = [
            {"text": "Doc 1", "meta": {}},
            {"text": "Doc 2", "meta": {}},
        ]

        filtered, _ = crag_lite_filter(
            llm=llm, query="test", docs=docs, threshold=0.0
        )

        assert all("crag_score" in doc for doc in filtered)
        # Input dicts must not be mutated in place.
        assert "crag_score" not in docs[0]
        assert "crag_score" not in docs[1]


class TestCragIntegration:
    """Integration tests for CRAG"""

    def test_threshold_boundary(self):
        """Test exact threshold boundary behavior"""
        llm = MockLLM(batch_response='[{"doc_id": 1, "score": 0.5}]')
        docs = [{"text": "Boundary doc", "meta": {}}]

        # Score exactly at threshold should pass
        filtered, _ = crag_lite_filter(
            llm=llm,
            query="test",
            docs=docs,
            threshold=0.5
        )

        assert len(filtered) == 1

    def test_batch_size_respected(self):
        """Test that batch size parameter works"""
        call_count = 0

        class CountingLLM:
            def create_chat_completion(self, messages, **kwargs):
                nonlocal call_count
                call_count += 1
                return {"choices": [{"message": {"content": '[{"doc_id": 1, "score": 0.7}]'}}]}

        docs = [{"text": f"Doc {i}", "meta": {}} for i in range(10)]

        crag_lite_filter(
            llm=CountingLLM(),
            query="test",
            docs=docs,
            threshold=0.5,
            batch_size=5
        )

        # Should make 2 calls for 10 docs with batch_size=5
        assert call_count == 2
