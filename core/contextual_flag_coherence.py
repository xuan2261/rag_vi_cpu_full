"""Startup coherence check for contextual retrieval flags.

`CONTEXTUAL_INDEXING_ENABLED` decides whether chunk text is enriched with
document/article metadata before embedding. `CONTEXTUAL_RERANKING_ENABLED`
decides whether the cross-encoder reranker scores that same enriched text.

When the two disagree the reranker scores text shaped differently from what
was indexed — a train/serve mismatch that quietly degrades ranking quality.
This is surfaced as a warning rather than a hard failure because some
deployments intentionally index enriched text but rerank raw text (or vice
versa) while comparing configurations.
"""

from __future__ import annotations

from typing import Optional


def check_contextual_flag_coherence(config, logger=None) -> bool:
    """Warn when the contextual index/rerank flags disagree.

    Args:
        config: Object exposing ``CONTEXTUAL_INDEXING_ENABLED`` and
            ``CONTEXTUAL_RERANKING_ENABLED`` boolean attributes.
        logger: Optional logger with a ``warning(category, message)`` method.

    Returns:
        True when the flags agree (coherent), False when they disagree.
    """
    indexing = bool(getattr(config, "CONTEXTUAL_INDEXING_ENABLED", False))
    reranking = bool(getattr(config, "CONTEXTUAL_RERANKING_ENABLED", False))

    if indexing == reranking:
        return True

    if logger is not None:
        logger.warning(
            "STARTUP",
            "Contextual flags disagree: CONTEXTUAL_INDEXING_ENABLED="
            f"{indexing}, CONTEXTUAL_RERANKING_ENABLED={reranking}. "
            "The reranker will score text shaped differently from the index "
            "(train/serve mismatch). Set both on or both off for consistent ranking.",
        )
    return False


__all__ = ["check_contextual_flag_coherence"]
