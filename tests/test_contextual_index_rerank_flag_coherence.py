"""Contextual index/rerank flags must be coherent or warn at startup.

`CONTEXTUAL_INDEXING_ENABLED` enriches chunk text at index time, while
`CONTEXTUAL_RERANKING_ENABLED` controls whether the reranker scores that
enriched text. When they disagree the reranker scores text shaped differently
from what was indexed (a train/serve mismatch). This must emit a WARNING (not
hard-fail, since some deployments deliberately mix them).
"""

from __future__ import annotations

from unittest.mock import MagicMock

from core.contextual_flag_coherence import check_contextual_flag_coherence


def _cfg(indexing, reranking):
    cfg = MagicMock()
    cfg.CONTEXTUAL_INDEXING_ENABLED = indexing
    cfg.CONTEXTUAL_RERANKING_ENABLED = reranking
    return cfg


def test_index_enabled_rerank_disabled_warns():
    logger = MagicMock()
    coherent = check_contextual_flag_coherence(_cfg(True, False), logger=logger)
    assert coherent is False
    assert logger.warning.called


def test_index_disabled_rerank_enabled_warns():
    logger = MagicMock()
    coherent = check_contextual_flag_coherence(_cfg(False, True), logger=logger)
    assert coherent is False
    assert logger.warning.called


def test_both_enabled_does_not_warn():
    logger = MagicMock()
    coherent = check_contextual_flag_coherence(_cfg(True, True), logger=logger)
    assert coherent is True
    assert not logger.warning.called


def test_both_disabled_does_not_warn():
    logger = MagicMock()
    coherent = check_contextual_flag_coherence(_cfg(False, False), logger=logger)
    assert coherent is True
    assert not logger.warning.called
