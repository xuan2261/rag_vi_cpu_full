"""Cycle 9 (log half) — Log PII redaction (Phase 01).

Closes:
  H10-sec — RAG_LOG_REDACT_QUERIES=1 swaps raw user queries in log lines
            for `<redacted-{hash[:8]}>`. Default off (preserves debug
            ergonomics for ops); set to 1 in production deployments.
"""
from __future__ import annotations

import re
import logging

import pytest


class TestLogQueryRedaction:
    def test_redaction_helper_swaps_question_substring(self, monkeypatch):
        monkeypatch.setenv("RAG_LOG_REDACT_QUERIES", "1")
        from core.rag_logger import _redact_if_needed
        out = _redact_if_needed("Question received: secret-patient-data")
        assert "secret-patient-data" not in out
        assert re.search(r"<redacted-[0-9a-f]{8}>", out) is not None

    def test_redaction_off_passes_through(self, monkeypatch):
        monkeypatch.setenv("RAG_LOG_REDACT_QUERIES", "0")
        from core.rag_logger import _redact_if_needed
        out = _redact_if_needed("Question received: visible-data")
        assert out == "Question received: visible-data"

    def test_redaction_default_is_off(self, monkeypatch):
        monkeypatch.delenv("RAG_LOG_REDACT_QUERIES", raising=False)
        from core.rag_logger import _redact_if_needed
        out = _redact_if_needed("Question received: foo")
        assert out == "Question received: foo"

    def test_redaction_handles_multiple_known_patterns(self, monkeypatch):
        monkeypatch.setenv("RAG_LOG_REDACT_QUERIES", "1")
        from core.rag_logger import _redact_if_needed
        out = _redact_if_needed("question: alpha and query: beta")
        assert "alpha" not in out and "beta" not in out

    def test_logger_info_redacts_when_enabled(self, monkeypatch, caplog):
        monkeypatch.setenv("RAG_LOG_REDACT_QUERIES", "1")
        from core.rag_logger import RAGLogger
        log = RAGLogger()
        with caplog.at_level(logging.INFO, logger="RAG"):
            log.info("ASK", "Question received: hidden-value-123")
        joined = "\n".join(rec.getMessage() for rec in caplog.records)
        assert "hidden-value-123" not in joined
        assert "<redacted-" in joined

    def test_logger_info_does_not_redact_by_default(self, monkeypatch, caplog):
        monkeypatch.delenv("RAG_LOG_REDACT_QUERIES", raising=False)
        from core.rag_logger import RAGLogger
        log = RAGLogger()
        with caplog.at_level(logging.INFO, logger="RAG"):
            log.info("ASK", "Question received: plain-value-456")
        joined = "\n".join(rec.getMessage() for rec in caplog.records)
        assert "plain-value-456" in joined
