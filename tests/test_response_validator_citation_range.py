"""Phase 02 Cycle 1 - citation range validation wired into validate().

Closes:
  M2-correctness  - validate_citation_range existed but the main validate()
                    path never called it. Out-of-range citations slipped
                    through. Wire range check + Phase 01 sanitize_answer
                    into a single module-level validate() entry point.
"""
from __future__ import annotations

import pytest


class TestCitationRangeWired:
    def test_out_of_range_citation_marks_invalid(self):
        from core.response_validator import validate
        result = validate(
            answer="Theo Dieu 9.3 [99] noi dung mau.",
            chunks=[{"id": 1}, {"id": 2}, {"id": 3}],
            context="Dieu 9.3 quy dinh ...",
        )
        assert result.is_valid is False
        assert "out of range" in result.reason.lower()

    def test_zero_citation_marks_invalid(self):
        from core.response_validator import validate
        result = validate(
            answer="Theo Dieu 9 [0] hoc vien duoc thi.",
            chunks=[{"id": 1}],
            context="Dieu 9 ...",
        )
        assert result.is_valid is False
        assert "out of range" in result.reason.lower()

    def test_in_range_citation_passes(self):
        from core.response_validator import validate
        result = validate(
            answer="Theo Dieu 9.3 [2] noi dung mau.",
            chunks=[{"id": 1}, {"id": 2}, {"id": 3}],
            context="Dieu 9.3 quy dinh ...",
        )
        assert result.is_valid is True
        assert result.reason == ""

    def test_no_citation_in_short_answer_does_not_explode(self):
        from core.response_validator import validate
        result = validate(
            answer="Khong tim thay thong tin trong tai lieu.",
            chunks=[],
            context="",
        )
        # Empty chunks + valid not-found phrase => acceptable
        assert isinstance(result.is_valid, bool)
        # No range complaint when there are no citations to check
        assert "out of range" not in (result.reason or "").lower()


class TestSanitizationAtValidationExit:
    def test_script_tag_stripped_from_sanitized_answer(self):
        from core.response_validator import validate
        result = validate(
            answer="<script>alert(1)</script> noi dung [1]",
            chunks=[{"id": 1}],
            context="noi dung",
        )
        assert "<script" not in result.sanitized_answer.lower()

    def test_event_handler_stripped_from_sanitized_answer(self):
        from core.response_validator import validate
        result = validate(
            answer='<p onclick="x()">noi dung [1]</p>',
            chunks=[{"id": 1}],
            context="noi dung",
        )
        assert "onclick" not in result.sanitized_answer.lower()

    def test_sanitized_answer_keeps_valid_text(self):
        from core.response_validator import validate
        result = validate(
            answer="Dieu 9.3a quy dinh dieu kien thi hoc phan [1].",
            chunks=[{"id": 1}],
            context="Dieu 9.3a quy dinh dieu kien thi hoc phan",
        )
        assert "Dieu 9.3a" in result.sanitized_answer
        assert "[1]" in result.sanitized_answer
