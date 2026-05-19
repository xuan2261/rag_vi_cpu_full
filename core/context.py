"""Context-processing facade (Phase 04 split).

Implementation lives in core/context_pkg/* — this module re-exports the
public surface so existing callers keep working unchanged.

Submodules:
  - core.context_pkg.intent_filter       — filter_context_by_query_intent, _normalize_vi
  - core.context_pkg.dedup               — deduplicate_by_article_topic, _deduplicate_by_role_rank,
                                           _get_topic_key, _extract_article_number
  - core.context_pkg.citation_validator  — validate_citations_against_query
  - core.context_pkg.compression         — compress_passage, compress_context_items, _find_structured_section
  - core.context_pkg.formatter           — format_context_for_llm
"""

from __future__ import annotations

# Re-exported for tests that patch `core.context.detect_role_rank_from_chunk`.
# The submodule reads it back via `core.context` so the monkey-patch sticks.
from utils.legal_utils import detect_role_rank_from_chunk

from core.context_pkg.intent_filter import (
    _normalize_vi,
    filter_context_by_query_intent,
)
from core.context_pkg.dedup import (
    _deduplicate_by_role_rank,
    _extract_article_number,
    _get_topic_key,
    deduplicate_by_article_topic,
)
from core.context_pkg.citation_validator import validate_citations_against_query
from core.context_pkg.compression import (
    _find_structured_section,
    compress_context_items,
    compress_passage,
)
from core.context_pkg.formatter import format_context_for_llm

__all__ = [
    "filter_context_by_query_intent",
    "deduplicate_by_article_topic",
    "compress_passage",
    "compress_context_items",
    "validate_citations_against_query",
    "format_context_for_llm",
]
