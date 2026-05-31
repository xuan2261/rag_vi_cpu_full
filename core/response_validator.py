"""Response validator facade (Phase 04 split).

The implementation lives in core/validation/* — this module re-exports
the public surface so existing callers keep working unchanged.

Submodules:
  - core.validation.citation_check       — CITATION_PATTERN, validate(), validate_citation_range, validate_article_references, CitationValidationResult
  - core.validation.hallucination_check  — HALLUCINATION_PHRASES, NOT_FOUND_PHRASES, assess_hallucination_risk, assess_hallucination_score, is_not_found_response
  - core.validation.response_validator_core — ResponseValidator class, ValidationResult dataclass, get_response_validator/reset_response_validator
  - core.validation.retry_orchestrator   — validate_and_retry_response, validate_response_with_feedback, _build_fallback_answer
"""

from __future__ import annotations

from core.validation.citation_check import (
    CITATION_PATTERN,
    CitationValidationResult,
    validate,
    validate_article_references,
    validate_citation_range,
)
from core.validation.hallucination_check import (
    HALLUCINATION_PHRASES,
    NOT_FOUND_PHRASES,
    assess_hallucination_risk,
    assess_hallucination_score,
    is_not_found_response,
)
from core.validation.response_validator_core import (
    ResponseValidator,
    ValidationResult,
    get_response_validator,
    reset_response_validator,
)
from core.validation.retry_orchestrator import (
    _build_fallback_answer,
    validate_and_retry_response,
    validate_response_with_feedback,
)

__all__ = [
    "CITATION_PATTERN",
    "CitationValidationResult",
    "HALLUCINATION_PHRASES",
    "NOT_FOUND_PHRASES",
    "ResponseValidator",
    "ValidationResult",
    "assess_hallucination_risk",
    "assess_hallucination_score",
    "get_response_validator",
    "is_not_found_response",
    "reset_response_validator",
    "validate",
    "validate_and_retry_response",
    "validate_response_with_feedback",
    "validate_article_references",
    "validate_citation_range",
]
