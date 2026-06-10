"""When query redaction is on, the WHOLE query must be redacted, not just word one.

The cache-path log lines emit `... query: <user question>...`. The redaction
patterns historically captured a single `\\S+` token, so a multi-word Vietnamese
query leaked every word after the first even with RAG_LOG_REDACT_QUERIES=1.
The default-off behaviour is locked by tests/test_log_pii_redaction.py and must
stay unchanged.
"""

from __future__ import annotations

import re

import pytest


def test_multi_word_query_fully_redacted(monkeypatch):
    monkeypatch.setenv("RAG_LOG_REDACT_QUERIES", "1")
    from core.rag_logger import _redact_if_needed

    msg = "Cache MISS - query: điều kiện giảng viên khởi đầu là gì..."
    out = _redact_if_needed(msg)

    # None of the query content words may survive.
    for leaked in ("điều", "kiện", "giảng", "viên", "khởi", "đầu"):
        assert leaked not in out, f"query word leaked despite redaction: {out!r}"
    assert re.search(r"<redacted-[0-9a-f]{8}>", out) is not None


def test_default_still_off(monkeypatch):
    monkeypatch.delenv("RAG_LOG_REDACT_QUERIES", raising=False)
    from core.rag_logger import _redact_if_needed

    msg = "Cache MISS - query: điều kiện giảng viên"
    assert _redact_if_needed(msg) == msg
