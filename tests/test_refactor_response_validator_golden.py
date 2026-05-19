"""Phase 04 - response_validator golden behaviour capture (CC1)."""

from __future__ import annotations

import pytest


class TestSingletonAccess:
    def test_get_response_validator_returns_instance(self):
        from core.response_validator import (
            ResponseValidator,
            get_response_validator,
            reset_response_validator,
        )

        reset_response_validator()
        v = get_response_validator()
        assert isinstance(v, ResponseValidator)

    def test_singleton_returns_same_instance(self):
        from core.response_validator import (
            get_response_validator,
            reset_response_validator,
        )

        reset_response_validator()
        a = get_response_validator()
        b = get_response_validator()
        assert a is b


class TestHallucinationScore:
    def test_returns_float(self):
        from core.response_validator import assess_hallucination_score

        score = assess_hallucination_score(
            "Dieu 9 quy dinh thi hoc phan",
            "Dieu 9 quy dinh thi hoc phan ket thuc",
        )
        assert isinstance(score, float)

    def test_no_overlap_returns_float(self):
        from core.response_validator import assess_hallucination_score

        score = assess_hallucination_score("ABC XYZ", "Different domain")
        assert isinstance(score, float)
