"""Citation validator for context (Phase 04 split from core.context).

Independent of core.validation.citation_check — this validator is
called from the routing layer to fix up invalid [N] markers using the
ctx_items list (not chunks)."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple


def validate_citations_against_query(
    answer: str, citations: List[str], query: str, ctx_items: List[Dict]
) -> Tuple[str, List[str]]:
    """Validate citations in answer match the provided context.

    Returns:
        (validated_answer, warnings)
    """
    warnings: List[str] = []
    citation_refs = re.findall(r"\[(\d+)\]", answer)
    if not citation_refs:
        return answer, warnings

    max_valid_citation = len(citations)
    invalid_refs: List[int] = []

    for ref in citation_refs:
        ref_num = int(ref)
        if ref_num < 1 or ref_num > max_valid_citation:
            invalid_refs.append(ref_num)

    if invalid_refs:
        warnings.append(
            f"Phát hiện {len(invalid_refs)} citation không hợp lệ: {invalid_refs}"
        )

        validated_answer = answer
        for invalid_ref in set(invalid_refs):
            if max_valid_citation > 0:
                validated_answer = validated_answer.replace(
                    f"[{invalid_ref}]", f"[{max_valid_citation}]"
                )
            else:
                validated_answer = validated_answer.replace(f"[{invalid_ref}]", "")
        return validated_answer, warnings

    return answer, warnings


__all__ = ["validate_citations_against_query"]
