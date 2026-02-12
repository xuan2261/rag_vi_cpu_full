"""Tests for ResponseValidator."""

import pytest
from core.response_validator import ResponseValidator, get_response_validator


class TestResponseValidator:
    def setup_method(self):
        self.validator = ResponseValidator()

    def test_valid_response_with_citations(self):
        response = """
        **Tra loi:**
        Dieu 15 quy dinh ve nghia vu cua si quan [1].

        **Nguon:**
        [1] Luat Si quan 2024
        """
        result = self.validator.validate(response)
        assert result.is_valid
        assert result.has_citations
        assert result.citation_count == 2
        assert result.has_structured_format

    def test_response_without_citations(self):
        response = "Dieu 15 quy dinh ve nghia vu cua si quan."
        result = self.validator.validate(response)
        assert not result.is_valid
        assert "Missing citations" in result.issues

    def test_not_found_response_is_valid(self):
        response = "Khong tim thay thong tin nay trong tai lieu hien co."
        result = self.validator.validate(response)
        assert result.is_valid

    def test_not_found_response_with_diacritics(self):
        response = "Không tìm thấy thông tin này trong tài liệu hiện có."
        result = self.validator.validate(response)
        assert result.is_valid

    def test_hallucination_detection_high(self):
        response = """
        Co the la dieu nay dung.
        Co le theo kinh nghiem thuong thi nhu vay.
        """
        result = self.validator.validate(response)
        assert result.hallucination_risk == "high"

    def test_hallucination_detection_medium(self):
        response = """
        **Tra loi:**
        Co the la dieu nay dung [1].

        **Nguon:**
        [1] Tai lieu
        """
        result = self.validator.validate(response)
        assert result.hallucination_risk == "medium"

    def test_hallucination_detection_low(self):
        response = """
        **Tra loi:**
        Theo Dieu 15, nghia vu bao gom [1].

        **Nguon:**
        [1] Luat Si quan
        """
        result = self.validator.validate(response)
        assert result.hallucination_risk == "low"

    def test_structured_format_detection(self):
        response = """
        **Tra loi:**
        Noi dung tra loi [1].

        **Nguon:**
        [1] Tai lieu
        """
        result = self.validator.validate(response)
        assert result.has_structured_format

    def test_unstructured_format_detection(self):
        response = "Day la cau tra loi khong co cau truc."
        result = self.validator.validate(response)
        assert not result.has_structured_format

    def test_legal_format_detection(self):
        response = """
        **Can cu phap ly:**
        Dieu 10, Khoan 2 [1].

        **Nguon:**
        [1] Luat Hai quan
        """
        result = self.validator.validate(response)
        assert result.has_structured_format
        assert result.is_valid

    def test_singleton(self):
        v1 = get_response_validator()
        v2 = get_response_validator()
        assert v1 is v2

    def test_citation_count(self):
        response = "Theo [1], [2] va [3], thong tin nay dung."
        result = self.validator.validate(response)
        assert result.citation_count == 3

    def test_empty_response(self):
        response = ""
        result = self.validator.validate(response)
        assert not result.is_valid
        assert not result.has_citations

    def test_response_with_context_validation(self):
        response = """
        **Tra loi:**
        Hoc vien Hai quan thanh lap nam 1955 [1].

        **Nguon:**
        [1] Lich su Hoc vien
        """
        context = "Hoc vien Hai quan Viet Nam thanh lap nam 1955."
        result = self.validator.validate(response, context)
        assert result.is_valid
        assert result.hallucination_risk == "low"
