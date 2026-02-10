# Phase 3: Add Response Validation Helper

**Status:** pending | **Effort:** 1 day | **Priority:** Medium

---

## Overview

Tạo helper module để validate response từ LLM, kiểm tra:
- Có citation hay không
- Format đúng chuẩn
- Không có dấu hiệu hallucination

---

## Context Links

- [Code Standards](../../docs/code-standards.md)
- [prompt_manager.py](../../core/prompt_manager.py)

---

## Key Files

| File | Action |
|------|--------|
| `core/response_validator.py` | CREATE |
| `tests/test_response_validator.py` | CREATE |

---

## Implementation Steps

### Step 3.1: Create response_validator.py

```python
"""
Response Validator - Validate LLM responses for quality.

Checks:
- Citation presence
- Format compliance
- Hallucination indicators
"""

import re
import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple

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


class ResponseValidator:
    """Validate LLM responses for quality and compliance."""

    # Patterns
    CITATION_PATTERN = re.compile(r'\[(\d+)\]')
    SOURCE_SECTION_PATTERN = re.compile(r'(?:Nguồn|Nguồn tham khảo|Căn cứ):', re.IGNORECASE)
    STRUCTURED_HEADERS = [
        "Trả lời:",
        "Chi tiết:",
        "Nguồn:",
        "Căn cứ pháp lý:",
        "Giải thích:",
    ]

    # Hallucination indicators
    HALLUCINATION_PHRASES = [
        "có thể là",
        "có lẽ",
        "theo tôi biết",
        "thông thường",
        "một cách tổng quát",
        "nói chung",
        "thường thì",
        "theo kinh nghiệm",
    ]

    # Valid "not found" responses
    NOT_FOUND_PHRASES = [
        "không tìm thấy",
        "không có thông tin",
        "không đủ căn cứ",
        "không tìm thấy trong tài liệu",
    ]

    def validate(self, response: str, context: str = "") -> ValidationResult:
        """
        Validate a response for quality.

        Args:
            response: The LLM response to validate
            context: Original context (optional, for cross-check)

        Returns:
            ValidationResult with detailed analysis
        """
        issues = []

        # Check citations
        has_citations, citation_count = self._check_citations(response)
        if not has_citations and not self._is_not_found_response(response):
            issues.append("Missing citations")

        # Check structured format
        has_structured_format = self._check_structured_format(response)
        if not has_structured_format:
            issues.append("Response lacks structured format")

        # Check hallucination risk
        hallucination_risk = self._assess_hallucination_risk(response, context)
        if hallucination_risk == "high":
            issues.append("High hallucination risk detected")

        is_valid = len(issues) == 0 or self._is_not_found_response(response)

        return ValidationResult(
            is_valid=is_valid,
            has_citations=has_citations,
            citation_count=citation_count,
            has_structured_format=has_structured_format,
            hallucination_risk=hallucination_risk,
            issues=issues,
        )

    def _check_citations(self, response: str) -> Tuple[bool, int]:
        """Check if response has citations."""
        matches = self.CITATION_PATTERN.findall(response)
        return len(matches) > 0, len(matches)

    def _check_structured_format(self, response: str) -> bool:
        """Check if response follows structured format."""
        for header in self.STRUCTURED_HEADERS:
            if header in response:
                return True
        return False

    def _assess_hallucination_risk(self, response: str, context: str) -> str:
        """Assess hallucination risk level."""
        response_lower = response.lower()

        # Count hallucination phrases
        phrase_count = sum(
            1 for phrase in self.HALLUCINATION_PHRASES
            if phrase in response_lower
        )

        if phrase_count >= 3:
            return "high"
        elif phrase_count >= 1:
            return "medium"
        return "low"

    def _is_not_found_response(self, response: str) -> bool:
        """Check if response is a valid 'not found' response."""
        response_lower = response.lower()
        return any(phrase in response_lower for phrase in self.NOT_FOUND_PHRASES)


# Singleton
_validator: Optional[ResponseValidator] = None


def get_response_validator() -> ResponseValidator:
    """Get singleton ResponseValidator instance."""
    global _validator
    if _validator is None:
        _validator = ResponseValidator()
    return _validator
```

### Step 3.2: Create test file

```python
"""Tests for ResponseValidator."""

import pytest
from core.response_validator import ResponseValidator, get_response_validator


class TestResponseValidator:
    def setup_method(self):
        self.validator = ResponseValidator()

    def test_valid_response_with_citations(self):
        response = """
        **Trả lời:**
        Điều 15 quy định về nghĩa vụ của sĩ quan [1].

        **Nguồn:**
        [1] Luật Sĩ quan 2024
        """
        result = self.validator.validate(response)
        assert result.is_valid
        assert result.has_citations
        assert result.citation_count == 2

    def test_response_without_citations(self):
        response = "Điều 15 quy định về nghĩa vụ của sĩ quan."
        result = self.validator.validate(response)
        assert not result.is_valid
        assert "Missing citations" in result.issues

    def test_not_found_response_is_valid(self):
        response = "Không tìm thấy thông tin này trong tài liệu hiện có."
        result = self.validator.validate(response)
        assert result.is_valid

    def test_hallucination_detection_high(self):
        response = """
        Có thể là điều này đúng.
        Có lẽ theo kinh nghiệm thường thì như vậy.
        """
        result = self.validator.validate(response)
        assert result.hallucination_risk == "high"

    def test_hallucination_detection_low(self):
        response = """
        **Trả lời:**
        Theo Điều 15, nghĩa vụ bao gồm [1].

        **Nguồn:**
        [1] Luật Sĩ quan
        """
        result = self.validator.validate(response)
        assert result.hallucination_risk == "low"

    def test_singleton(self):
        v1 = get_response_validator()
        v2 = get_response_validator()
        assert v1 is v2
```

### Step 3.3: Integration (Optional)

Integrate validator into ask route for logging/monitoring:

```python
# In routes/ask.py (optional integration)
from core.response_validator import get_response_validator

# After LLM generates response
validator = get_response_validator()
validation = validator.validate(response)
if not validation.is_valid:
    logger.warning(f"Response validation issues: {validation.issues}")
```

---

## Todo Checklist

- [ ] Create `core/response_validator.py`
- [ ] Create `tests/test_response_validator.py`
- [ ] Run tests to verify
- [ ] (Optional) Integrate into ask route for monitoring

---

## Success Criteria

- [ ] ResponseValidator class implemented
- [ ] Citation checking works
- [ ] Hallucination detection works
- [ ] Singleton pattern implemented
- [ ] All tests pass
