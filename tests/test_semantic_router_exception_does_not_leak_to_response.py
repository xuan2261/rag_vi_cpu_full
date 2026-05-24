"""
Tests for Phase 05: Semantic Router Exception-Leak Fix.

Verify that exceptions thrown within pipelines do not leak internal database paths,
library versions, or stack traces to the user, and are mapped to correlation IDs.
"""

import pytest
import logging
from unittest.mock import patch, MagicMock

from core.semantic_router import SemanticRouter, reset_semantic_router
from core.intent_classifier import ClassificationResult, reset_intent_classifier


class TestSemanticRouterExceptionLeak:
    """Tests to verify exception sanitization and correlation_id logging in SemanticRouter."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Reset singletons before each test."""
        reset_semantic_router()
        reset_intent_classifier()
        yield
        reset_semantic_router()
        reset_intent_classifier()

    @patch("core.semantic_router.get_intent_classifier")
    def test_pipeline_failure_returns_generic_vietnamese_message(self, mock_get_classifier):
        """Mock pipeline to raise an exception containing sensitive internal database path and library version,

        assert that RouteResult contains a generic Vietnamese error message instead.
        """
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

        # Mock pipeline to raise RuntimeError with sensitive details
        sensitive_msg = "/srv/secrets/db.sqlite locked, version 3.41.2"
        mock_pipeline = MagicMock(side_effect=RuntimeError(sensitive_msg))
        router.pipelines["legal"] = mock_pipeline

        # Perform routing
        result = router.route("Điều 15 là gì?")

        # Assert generic message
        assert result.response == "Có lỗi khi xử lý câu hỏi của bạn. Vui lòng thử lại sau."
        
        # Assert no sensitive details leaked
        assert "/srv/secrets" not in result.response
        assert "db.sqlite" not in result.response
        assert "RuntimeError" not in result.response
        assert "3.41.2" not in result.response
        assert sensitive_msg not in result.response

        # Metadata should contain error: True
        assert result.metadata.get("error") is True

    @patch("core.semantic_router.get_intent_classifier")
    def test_pipeline_failure_logged_with_full_exception_and_correlation_id(self, mock_get_classifier, caplog):
        """Capture logs and verify that the full exception traceback and the generated correlation ID

        are logged with an ERROR level.
        """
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

        # Mock pipeline to raise RuntimeError with sensitive details
        sensitive_msg = "/srv/secrets/db.sqlite locked, version 3.41.2"
        mock_pipeline = MagicMock(side_effect=RuntimeError(sensitive_msg))
        router.pipelines["legal"] = mock_pipeline

        # Perform routing and capture logs
        with caplog.at_level(logging.ERROR):
            result = router.route("Điều 15 là gì?")

        # Retrieve the correlation ID from metadata
        correlation_id = result.metadata.get("correlation_id")
        assert correlation_id is not None
        assert len(correlation_id) == 12

        # Verify that ERROR level logs are recorded
        error_logs = [rec for rec in caplog.records if rec.levelno == logging.ERROR]
        assert len(error_logs) > 0

        # Verify log content includes the correlation ID and the original exception message
        log_text = "".join([rec.message for rec in error_logs])
        assert correlation_id in log_text
        # Ensure exc_info is logged by checking stack trace in caplog.text (or exception details)
        full_log_text = caplog.text
        assert "RuntimeError" in full_log_text
        assert "db.sqlite locked" in full_log_text

    @patch("core.semantic_router.get_intent_classifier")
    def test_correlation_id_exposed_in_metadata(self, mock_get_classifier):
        """Verify that the generated correlation_id is exposed in RouteResult.metadata

        as a 12-character hex string.
        """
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

        # Mock pipeline to fail
        router.pipelines["legal"] = MagicMock(side_effect=RuntimeError("Some error"))

        result = router.route("Điều 15 là gì?")

        # Retrieve and validate correlation_id
        correlation_id = result.metadata.get("correlation_id")
        assert correlation_id is not None
        assert isinstance(correlation_id, str)
        assert len(correlation_id) == 12
        # Check if valid hexadecimal string
        try:
            int(correlation_id, 16)
        except ValueError:
            pytest.fail("correlation_id is not a valid hexadecimal string")
