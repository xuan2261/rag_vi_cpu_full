"""Streaming answer normalisation orchestrator (Phase 04 split).

Composes the internals helpers in a fixed order to clean / repair / cite
a streaming LLM answer before the client sees the final render.

Phase 03 Cycle 8 added the regression-pinning golden tests in
tests/_golden/text_processing/. Both call paths
(normalize_streaming_answer_text + lightweight_validate_answer_text) are
covered there — keep their composition order stable.
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from core.text_pkg.internals import (
    _add_missing_citations_by_overlap,
    _clamp_out_of_range_citations,
    _close_dangling_condition_intro_lines,
    _compact_list_heavy_answer,
    _compact_rewrite_from_context,
    _correct_truong_khoa_scope,
    _drop_context_header_lines,
    _drop_irrelevant_object_lines,
    _drop_question_echo_heading,
    _ensure_line_level_citations,
    _fix_repeated_condition_phrase,
    _fix_starter_lecturer_time_alternative,
    _flatten_condition_heading_lists,
    _merge_standalone_citation_lines,
    _normalize_bracket_enumerations,
    _normalize_placeholder_citations,
    _rewrite_exam_eligibility_answer,
    _rewrite_retake_answer,
    _rewrite_starter_lecturer_answer,
)


def normalize_streaming_answer_text(
    text: str,
    question: Optional[str] = None,
    context: Optional[str] = None,
    num_passages: int = 0,
) -> tuple[str, List[str]]:
    """Normalize streaming final answer while preserving valid generated structure."""
    actions: List[str] = []
    if not text:
        return text, actions

    result = _normalize_placeholder_citations(text, num_passages, actions)
    result = _merge_standalone_citation_lines(result)
    result = _drop_question_echo_heading(result, question, actions)
    result = _fix_repeated_condition_phrase(result, actions)
    result = _drop_irrelevant_object_lines(result, question)
    result = _flatten_condition_heading_lists(result, actions)
    result = _close_dangling_condition_intro_lines(result, actions)
    result = _compact_list_heavy_answer(result)
    result = _normalize_bracket_enumerations(result, context, num_passages, actions)
    result = _clamp_out_of_range_citations(result, context, num_passages, actions)
    result = _correct_truong_khoa_scope(result, question, context, actions)
    result = _rewrite_exam_eligibility_answer(
        result, question, context, num_passages, actions
    )
    result = _rewrite_retake_answer(
        result, question, context, num_passages, actions
    )
    result = _fix_starter_lecturer_time_alternative(
        result, question, context, actions
    )
    result = _rewrite_starter_lecturer_answer(
        result, question, context, num_passages, actions
    )
    result = _drop_context_header_lines(result, context, actions)
    result = _ensure_line_level_citations(result, context, num_passages, actions)
    result = _merge_standalone_citation_lines(result)

    if not result.strip():
        fallback = _compact_rewrite_from_context(context, question)
        if fallback:
            actions.append("fallback_rewrite_from_context")
        return fallback.strip(), actions

    is_not_found = "không tìm thấy" in result.lower()
    if not is_not_found and not re.search(r"\[\d+\]", result):
        result = _add_missing_citations_by_overlap(result, context, num_passages)
        actions.append("added_missing_citations")

    return result.strip(), actions


def lightweight_validate_answer_text(
    text: str,
    question: Optional[str] = None,
    context: Optional[str] = None,
    num_passages: int = 0,
) -> str:
    """Cheap post-generation validation/normalization for streaming answers."""
    result, _actions = normalize_streaming_answer_text(
        text,
        question=question,
        context=context,
        num_passages=num_passages,
    )
    return result

__all__ = [
    "normalize_streaming_answer_text",
    "lightweight_validate_answer_text",
]
