"""
Attack rerun test: Verify that when a pipeline internally fails (e.g. raises an exception
containing database path or specific versions like RuntimeError("/srv/secrets/db.sqlite locked, version 3.41.2")),
the semantic router catches it and does not leak any internal directories, files, database info,
or library versions in the response message. It must map the error to a 12-char hex correlation_id
in the metadata and log the traceback.
"""

from __future__ import annotations

import pytest
import logging
from unittest.mock import patch, MagicMock
from core.semantic_router import SemanticRouter, reset_semantic_router
from core.intent_classifier import ClassificationResult, reset_intent_classifier


@pytest.fixture(autouse=True)
def setup_router():
    """Reset semantic router singletons."""
    reset_semantic_router()
    reset_intent_classifier()
    yield
    reset_semantic_router()
    reset_intent_classifier()


@patch("core.semantic_router.get_intent_classifier")
def test_attack_semantic_router_failure_no_internal_leak(mock_get_classifier, caplog):
    """
    Simulate a pipeline raising an exception with sensitive internal paths/details.
    Assert that the response remains perfectly clean and sanitized, returning a generic message in Vietnamese,
    while mapping the exception to a 12-character hex correlation_id with a full traceback logged.
    """
    # Setup classifier mock to return "legal" pipeline
    mock_classifier = MagicMock()
    mock_result = ClassificationResult(
        intent="legal",
        confidence=0.9,
        matched_keywords=["dieu"],
        pipeline="legal",
        prompt_template="qa_legal",
        search_config={"alpha": 0.5, "top_k": 5, "use_rerank": True},
    )
    mock_classifier.classify.return_value = mock_result
    mock_get_classifier.return_value = mock_classifier

    router = SemanticRouter()

    # Raise an exception containing highly sensitive information: internal paths and database details
    sensitive_msg = "/srv/secrets/db.sqlite locked, version 3.41.2"
    mock_pipeline = MagicMock(side_effect=RuntimeError(sensitive_msg))
    router.pipelines["legal"] = mock_pipeline

    # Perform query routing while capturing logs at ERROR level
    with caplog.at_level(logging.ERROR):
        result = router.route("Điều 15 là gì?")

    # 1. Assert response is perfectly generic and matches target Vietnamese response exactly
    assert result.response == "Có lỗi khi xử lý câu hỏi của bạn. Vui lòng thử lại sau."

    # 2. Assert no sensitive leaks whatsoever exist in the response
    assert "/srv/secrets" not in result.response
    assert "db.sqlite" not in result.response
    assert "RuntimeError" not in result.response
    assert "3.41.2" not in result.response

    # 3. Assert correlation_id is present, a 12-character hex string, and correctly typed
    correlation_id = result.metadata.get("correlation_id")
    assert correlation_id is not None
    assert isinstance(correlation_id, str)
    assert len(correlation_id) == 12
    # Ensure it's valid hex
    int(correlation_id, 16)

    # 4. Assert metadata has error set to True
    assert result.metadata.get("error") is True

    # 5. Assert the logs contain the correlation_id, original exception type, and the sensitive details
    error_logs = [rec for rec in caplog.records if rec.levelno == logging.ERROR]
    assert len(error_logs) > 0
    
    combined_log_text = caplog.text
    assert correlation_id in combined_log_text
    assert "RuntimeError" in combined_log_text
    assert "/srv/secrets/db.sqlite" in combined_log_text
    assert "3.41.2" in combined_log_text
