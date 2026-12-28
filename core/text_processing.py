"""Text processing facade (Phase 04 split).

Implementation lives in core/text_pkg/* — this module re-exports the
public surface so existing callers keep working unchanged.

Submodules:
  - core.text_pkg.basics                — normalize_text, tokenize_vi,
                                          estimate_tokens, nice_title,
                                          shared regex patterns
  - core.text_pkg.internals             — private streaming helpers
  - core.text_pkg.streaming_orchestrator — normalize_streaming_answer_text,
                                           lightweight_validate_answer_text
  - core.text_pkg.clean_response        — clean_response_text
"""

from __future__ import annotations

from core.text_pkg.basics import (
    _PAT_BULLET_LINE,
    _PAT_CITATION,
    _PAT_THINK_BLOCK,
    _PAT_THINK_OPEN,
    _PAT_WHITESPACE_RUN,
    _PAT_WORD_TOKEN,
    _normalize_vi_for_match,
    estimate_tokens,
    nice_title,
    normalize_text,
    tokenize_vi,
    tokenize_vi_bigram,
    tokenize_vi_dual,
)
from core.text_pkg.clean_response import clean_response_text
from core.text_pkg.internals import (
    _add_missing_citations_by_overlap,
    _append_citation_to_last_line,
    _best_citation_for_fragment,
    _clamp_out_of_range_citations,
    _close_dangling_condition_intro_lines,
    _compact_list_heavy_answer,
    _compact_rewrite_from_context,
    _context_institution_citations,
    _context_passage_tokens,
    _correct_truong_khoa_scope,
    _drop_context_header_lines,
    _drop_irrelevant_object_lines,
    _drop_question_echo_heading,
    _ensure_line_level_citations,
    _fix_repeated_condition_phrase,
    _fix_starter_lecturer_time_alternative,
    _flatten_condition_heading_lists,
    _institution_key,
    _merge_standalone_citation_lines,
    _normalize_bracket_enumerations,
    _normalize_placeholder_citations,
    _normalize_source_header_for_match,
    _rewrite_exam_eligibility_answer,
    _rewrite_retake_answer,
    _rewrite_starter_lecturer_answer,
    _tokens_for_overlap,
)
from core.text_pkg.streaming_orchestrator import (
    lightweight_validate_answer_text,
    normalize_streaming_answer_text,
)


__all__ = [
    "normalize_text",
    "tokenize_vi",
    "tokenize_vi_dual",
    "tokenize_vi_bigram",
    "clean_response_text",
    "normalize_streaming_answer_text",
    "lightweight_validate_answer_text",
    "estimate_tokens",
    "nice_title",
]
