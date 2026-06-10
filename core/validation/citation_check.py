"""Citation validation — Phase 04 split from core.response_validator.

Two responsibilities:
  - validate_citation_range: reject [N] markers outside 1..len(chunks).
  - validate_article_references: catch hallucinated "Điều N" references.

Public-surface boundary: core.response_validator re-exports the names
listed in __all__ at the bottom; downstream code keeps its existing
imports.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, List, Optional


CITATION_PATTERN = re.compile(r"\[(\d+)\]")
_ARTICLE_RE = re.compile(r"Điều\s+(\d+)")


@dataclass
class CitationValidationResult:
    """Result of the module-level validate() entry point."""

    is_valid: bool
    reason: str
    sanitized_answer: str
    citation_numbers: List[int]
    out_of_range: List[int]


def validate_citation_range(response: str, num_passages: int) -> dict:
    """Validate that citation numbers in response are within range.

    Returns:
        {valid: bool, citation_numbers: list, out_of_range: list}
    """
    matches = CITATION_PATTERN.findall(response)
    citation_numbers = sorted({int(m) for m in matches})
    if not citation_numbers:
        return {"valid": True, "citation_numbers": [], "out_of_range": []}
    out_of_range = [n for n in citation_numbers if n < 1 or n > num_passages]
    return {
        "valid": len(out_of_range) == 0,
        "citation_numbers": citation_numbers,
        "out_of_range": out_of_range,
    }


def validate_article_references(
    response: str,
    passages_articles: list,
    passages_text: Optional[list] = None,
) -> dict:
    """Catch hallucinated 'Điều N' references not in the retrieved passages.

    An article is considered grounded when it appears either in passage article
    metadata (``passages_articles``) OR in the passage body text
    (``passages_text``). Accepting in-text references avoids false positives on
    legitimate cross-references quoted from a passage (e.g. a chunk for Điều 5
    whose body says "…áp dụng Điều 12").

    Returns:
        {valid: bool, referenced: list, hallucinated: list}
    """
    response_articles = {int(m) for m in _ARTICLE_RE.findall(response)}
    if not response_articles:
        return {"valid": True, "referenced": [], "hallucinated": []}

    passage_article_nums: set = set()
    for art in passages_articles:
        for m in _ARTICLE_RE.findall(str(art)):
            passage_article_nums.add(int(m))
    for body in passages_text or []:
        for m in _ARTICLE_RE.findall(str(body)):
            passage_article_nums.add(int(m))

    hallucinated = sorted(
        f"Điều {n}" for n in response_articles if n not in passage_article_nums
    )
    return {
        "valid": len(hallucinated) == 0,
        "referenced": sorted(f"Điều {n}" for n in response_articles),
        "hallucinated": hallucinated,
    }


def validate(
    answer: str,
    chunks: Optional[List[Any]] = None,
    context: str = "",
) -> CitationValidationResult:
    """Module-level validation gate run before an answer leaves the server.

    Combines two safeguards into one boundary:
      1. validate_citation_range — reject hallucinated citation numbers.
      2. sanitize_answer (Phase 01) — strip XSS markup defence-in-depth.
    """
    from core.output_safety import sanitize_answer

    chunks = chunks or []
    num_passages = len(chunks)
    range_result = validate_citation_range(answer or "", num_passages)
    is_valid = bool(range_result.get("valid", True))
    out_of_range = list(range_result.get("out_of_range") or [])
    citation_numbers = list(range_result.get("citation_numbers") or [])
    reason = ""
    if not is_valid:
        reason = (
            f"citation(s) out of range: {out_of_range} "
            f"(passages={num_passages})"
        )
    sanitized = sanitize_answer(answer or "")
    return CitationValidationResult(
        is_valid=is_valid,
        reason=reason,
        sanitized_answer=sanitized,
        citation_numbers=citation_numbers,
        out_of_range=out_of_range,
    )


__all__ = [
    "CITATION_PATTERN",
    "CitationValidationResult",
    "validate",
    "validate_citation_range",
    "validate_article_references",
]
