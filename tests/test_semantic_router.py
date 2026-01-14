"""
Tests for Semantic Router (Phase 4).

Tests routing logic with mocked pipeline execution.
"""

import pytest
from unittest.mock import patch, MagicMock
from dataclasses import asdict

from core.semantic_router import (
    SemanticRouter,
    RouteResult,
    get_semantic_router,
    reset_semantic_router,
)
from core.intent_classifier import ClassificationResult, reset_intent_classifier


class TestSemanticRouter:
    """Tests for SemanticRouter class."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Reset singletons before each test."""
        reset_semantic_router()
        reset_intent_classifier()
        yield
        reset_semantic_router()
        reset_intent_classifier()

    @patch("core.semantic_router.get_intent_classifier")
    def test_register_pipeline(self, mock_get_classifier):
        """Test registering custom pipeline."""
        mock_classifier = MagicMock()
        mock_get_classifier.return_value = mock_classifier

        router = SemanticRouter()
        custom_handler = lambda **kwargs: {"response": "custom", "citations": []}
        router.register_pipeline("custom", custom_handler)

        assert "custom" in router.pipelines

    @patch("core.semantic_router.get_intent_classifier")
    def test_classify_only(self, mock_get_classifier):
        """Test classify_only method."""
        mock_classifier = MagicMock()
        mock_result = ClassificationResult(
            intent="legal",
            confidence=0.8,
            matched_keywords=["dieu"],
            pipeline="legal",
            prompt_template="qa_legal",
            search_config={"alpha": 0.7, "top_k": 8, "use_rerank": True},
        )
        mock_classifier.classify.return_value = mock_result
        mock_get_classifier.return_value = mock_classifier

        router = SemanticRouter()
        result = router.classify_only("Điều 15 là gì?")

        assert result.intent == "legal"
        mock_classifier.classify.assert_called_once_with("Điều 15 là gì?")

    @patch("core.semantic_router.get_intent_classifier")
    def test_route_with_mocked_pipeline(self, mock_get_classifier):
        """Test routing with mocked pipeline."""
        # Setup classifier mock
        mock_classifier = MagicMock()
        mock_result = ClassificationResult(
            intent="legal",
            confidence=0.8,
            matched_keywords=["dieu"],
            pipeline="legal",
            prompt_template="qa_legal",
            search_config={"alpha": 0.7, "top_k": 8, "use_rerank": True},
        )
        mock_classifier.classify.return_value = mock_result
        mock_get_classifier.return_value = mock_classifier

        router = SemanticRouter()

        # Register mock pipeline
        mock_pipeline = MagicMock(return_value={
            "response": "Test response",
            "citations": [{"source": "test.pdf", "title": "Test"}],
            "metrics": {"retrieval_time": 0.1},
        })
        router.pipelines["legal"] = mock_pipeline

        result = router.route("Điều 15 là gì?")

        assert result.intent == "legal"
        assert result.confidence == 0.8
        assert result.response == "Test response"
        assert len(result.citations) == 1
        mock_pipeline.assert_called_once()

    @patch("core.semantic_router.get_intent_classifier")
    def test_route_fallback_to_general(self, mock_get_classifier):
        """Test fallback when specified pipeline not found."""
        mock_classifier = MagicMock()
        mock_result = ClassificationResult(
            intent="unknown",
            confidence=0.5,
            matched_keywords=[],
            pipeline="unknown_pipeline",
            prompt_template="qa_default",
            search_config={"alpha": 0.75, "top_k": 5, "use_rerank": True},
        )
        mock_classifier.classify.return_value = mock_result
        mock_get_classifier.return_value = mock_classifier

        router = SemanticRouter()
        router.pipelines = {}  # Clear all pipelines

        # Register general pipeline
        general_handler = lambda **kwargs: {"response": "general response", "citations": []}
        router.pipelines["general"] = general_handler

        result = router.route("random query")

        assert result.pipeline_name == "general"
        assert result.response == "general response"

    @patch("core.semantic_router.get_intent_classifier")
    def test_get_stats(self, mock_get_classifier):
        """Test getting router statistics."""
        mock_classifier = MagicMock()
        mock_classifier.list_intents.return_value = {"legal": "Legal queries", "general": "General"}
        mock_get_classifier.return_value = mock_classifier

        router = SemanticRouter()
        router.pipelines = {"legal": lambda: None, "general": lambda: None}

        stats = router.get_stats()

        assert "registered_pipelines" in stats
        assert "intents" in stats
        assert "legal" in stats["registered_pipelines"]

    def test_singleton_pattern(self):
        """Test that get_semantic_router returns singleton."""
        with patch("core.semantic_router.get_intent_classifier"):
            router1 = get_semantic_router()
            router2 = get_semantic_router()

            assert router1 is router2


class TestRouteResult:
    """Tests for RouteResult dataclass."""

    def test_route_result_fields(self):
        """Test RouteResult has all required fields."""
        result = RouteResult(
            intent="legal",
            confidence=0.8,
            pipeline_name="legal",
            response="Test response",
            citations=[{"source": "test.pdf"}],
            session_id="test-session",
            metadata={"key": "value"},
        )

        assert result.intent == "legal"
        assert result.confidence == 0.8
        assert result.pipeline_name == "legal"
        assert result.response == "Test response"
        assert len(result.citations) == 1
        assert result.session_id == "test-session"
        assert result.metadata["key"] == "value"

    def test_route_result_default_metadata(self):
        """Test RouteResult default metadata is empty dict."""
        result = RouteResult(
            intent="general",
            confidence=0.0,
            pipeline_name="general",
            response="",
            citations=[],
            session_id=None,
        )

        assert result.metadata == {}


class TestPipelineIntegration:
    """Integration tests for pipelines (requires config files)."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Reset singletons before each test."""
        reset_semantic_router()
        reset_intent_classifier()
        yield
        reset_semantic_router()
        reset_intent_classifier()

    def test_pipelines_importable(self):
        """Test that all pipelines can be imported."""
        from pipelines import (
            general_pipeline,
            legal_pipeline,
            technical_pipeline,
            comparison_pipeline,
            definition_pipeline,
        )

        assert callable(general_pipeline)
        assert callable(legal_pipeline)
        assert callable(technical_pipeline)
        assert callable(comparison_pipeline)
        assert callable(definition_pipeline)

    def test_base_pipeline_exists(self):
        """Test that base_pipeline module exists."""
        from pipelines.base_pipeline import execute_rag_pipeline

        assert callable(execute_rag_pipeline)
