"""ResponseValidator class + retry/fallback orchestrator.

Phase 04 split from core.response_validator. Keeps the validation OO
surface (ValidationResult dataclass + ResponseValidator class) and the
retry/fallback orchestrator that wires citation/hallucination signals
into a single decision.
"""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from core.validation.citation_check import CITATION_PATTERN
from core.validation.hallucination_check import (
    GROUNDEDNESS_THRESHOLD,
    HALLUCINATION_PHRASES,
    NOT_FOUND_PHRASES,
    assess_hallucination_score,
    is_not_found_response,
)

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of response validation."""

    is_valid: bool
    has_citations: bool
    citation_count: int
    has_structured_format: bool
    hallucination_risk: str  # "low", "medium", "high"
    issues: List[str]
    # Groundedness is a SOFT signal (decision 2026-05-30): above the threshold it
    # flags is_grounded=False to trigger a retry, but it must NOT flip is_valid on
    # its own. Defaults keep backward compatibility for any direct constructor use.
    is_grounded: bool = True
    groundedness_score: float = 0.0


class ResponseValidator:
    """Validate LLM responses for quality and compliance."""

    CITATION_PATTERN = CITATION_PATTERN
    SOURCE_SECTION_PATTERN = re.compile(
        r"(?:Nguồn|Nguon|Nguồn tham khảo|Căn cứ|Can cu):", re.IGNORECASE
    )
    STRUCTURED_HEADERS = [
        "**Tra loi:**", "**Trả lời:**",
        "**Chi tiet:**", "**Chi tiết:**",
        "**Nguon:**", "**Nguồn:**",
        "**Can cu phap ly:**", "**Căn cứ pháp lý:**",
        "**Giai thich:**", "**Giải thích:**",
        "**Ket luan:**", "**Kết luận:**",
    ]
    HALLUCINATION_PHRASES = HALLUCINATION_PHRASES
    NOT_FOUND_PHRASES = NOT_FOUND_PHRASES

    _ARTICLE_RE = re.compile(r"Điều\s+(\d+)")

    def validate(self, response: str, context: str = "", question: str = "") -> ValidationResult:
        issues: List[str] = []
        if question and self._is_echo_response(response, question):
            issues.append("Echo response detected - LLM repeated the question")
        has_citations, citation_count = self._check_citations(response)
        if not has_citations and not self._is_not_found_response(response):
            issues.append("Missing citations")
        has_structured_format = self._check_structured_format(response)
        if not has_structured_format and not has_citations:
            issues.append("Response lacks structured format")
        hallucination_risk = self._assess_hallucination_risk(response, context)
        if hallucination_risk == "high":
            issues.append("High hallucination risk detected")
        is_not_found = self._is_not_found_response(response)
        # Token-overlap groundedness (soft signal). Not-found answers are exempt
        # (they legitimately share few tokens with the context). Above the
        # threshold flags is_grounded=False to trigger a retry — it does NOT
        # flip is_valid on its own (decision 2026-05-30: soft-warning + retry).
        groundedness_score = 0.0
        is_grounded = True
        if context and not is_not_found:
            groundedness_score = assess_hallucination_score(response, context)
            is_grounded = groundedness_score <= GROUNDEDNESS_THRESHOLD
        is_valid = len(issues) == 0 or is_not_found
        return ValidationResult(
            is_valid=is_valid,
            has_citations=has_citations,
            citation_count=citation_count,
            has_structured_format=has_structured_format,
            hallucination_risk=hallucination_risk,
            issues=issues,
            is_grounded=is_grounded,
            groundedness_score=groundedness_score,
        )

    def _check_citations(self, response: str) -> Tuple[bool, int]:
        matches = self.CITATION_PATTERN.findall(response)
        return len(matches) > 0, len(matches)

    def _check_structured_format(self, response: str) -> bool:
        for header in self.STRUCTURED_HEADERS:
            if header.lower() in response.lower():
                return True
        return False

    def _assess_hallucination_risk(self, response: str, context: str) -> str:
        from core.validation.hallucination_check import assess_hallucination_risk
        return assess_hallucination_risk(response, context)

    def _is_echo_response(self, response: str, question: str) -> bool:
        clean_response = re.sub(r"\*\*[^*]+\*\*", "", response).strip()
        clean_response = re.sub(r"\[\d+\]", "", clean_response).strip()
        for prefix in ["Tra loi:", "Trả lời:", "Nguon:", "Nguồn:"]:
            clean_response = clean_response.replace(prefix, "").strip()
        clean_question = question.strip().rstrip("?").strip()
        if not clean_response or not clean_question:
            return False
        response_lower = clean_response.lower().strip()
        question_lower = clean_question.lower().strip()
        if question_lower in response_lower and len(response_lower) < len(question_lower) * 2:
            return True
        if len(clean_response) < len(question) * 1.5 and question_lower in response_lower:
            return True
        return False

    def _is_not_found_response(self, response: str) -> bool:
        return is_not_found_response(response)

    def validate_citation_range(self, response: str, num_passages: int) -> dict:
        from core.validation.citation_check import validate_citation_range
        return validate_citation_range(response, num_passages)

    def validate_article_references(
        self,
        response: str,
        passages_articles: list,
        passages_text: Optional[list] = None,
    ) -> dict:
        from core.validation.citation_check import validate_article_references
        return validate_article_references(
            response, passages_articles, passages_text=passages_text
        )


_validator: Optional[ResponseValidator] = None
_validator_lock = threading.Lock()


def get_response_validator() -> ResponseValidator:
    global _validator
    if _validator is None:
        with _validator_lock:
            if _validator is None:
                _validator = ResponseValidator()
    return _validator


def reset_response_validator() -> None:
    global _validator
    with _validator_lock:
        _validator = None


__all__ = [
    "ResponseValidator",
    "ValidationResult",
    "get_response_validator",
    "reset_response_validator",
]
