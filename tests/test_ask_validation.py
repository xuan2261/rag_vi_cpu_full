"""
Tests for routes/ask.py - AskReq validation and endpoint logic
"""

import pytest
from pydantic import ValidationError


class TestAskReqValidation:
    """Tests for AskReq request model validation"""

    def test_valid_request(self):
        """Test valid request passes validation"""
        from routes.ask import AskReq

        req = AskReq(question="Quy định về nghỉ phép?", kb="noi_quy", top_k=5)

        assert req.question == "Quy định về nghỉ phép?"
        assert req.kb == "noi_quy"
        assert req.top_k == 5

    def test_question_required(self):
        """Test question is required"""
        from routes.ask import AskReq

        with pytest.raises(ValidationError) as exc_info:
            AskReq(kb="default")

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("question",) for e in errors)

    def test_question_min_length(self):
        """Test question minimum length validation"""
        from routes.ask import AskReq

        with pytest.raises(ValidationError):
            AskReq(question="")

    def test_question_max_length(self):
        """Test question maximum length validation (10000 chars)"""
        from routes.ask import AskReq

        # Should fail with > 10000 chars
        with pytest.raises(ValidationError):
            AskReq(question="x" * 10001)

    def test_question_whitespace_only(self):
        """Test question cannot be whitespace only"""
        from routes.ask import AskReq

        with pytest.raises(ValidationError):
            AskReq(question="   \t\n   ")

    def test_question_stripped(self):
        """Test question is stripped of leading/trailing whitespace"""
        from routes.ask import AskReq

        req = AskReq(question="  Câu hỏi test  ")
        assert req.question == "Câu hỏi test"

    def test_kb_default_value(self):
        """Test KB defaults to 'default'"""
        from routes.ask import AskReq

        req = AskReq(question="Test question")
        assert req.kb == "default"

    def test_kb_lowercase(self):
        """Test KB is converted to lowercase"""
        from routes.ask import AskReq

        req = AskReq(question="Test", kb="NoiQuy")
        assert req.kb == "noiquy"

    def test_kb_path_traversal_rejected(self):
        """Test KB rejects path traversal attempts"""
        from routes.ask import AskReq

        with pytest.raises(ValidationError):
            AskReq(question="Test", kb="../secret")

        with pytest.raises(ValidationError):
            AskReq(question="Test", kb="kb/../../etc")

        with pytest.raises(ValidationError):
            AskReq(question="Test", kb="kb\\..\\secret")

    def test_kb_max_length(self):
        """Test KB max length (100 chars)"""
        from routes.ask import AskReq

        with pytest.raises(ValidationError):
            AskReq(question="Test", kb="x" * 101)

    def test_top_k_default(self):
        """Test top_k defaults to 5"""
        from routes.ask import AskReq

        req = AskReq(question="Test")
        assert req.top_k == 5

    def test_top_k_min_value(self):
        """Test top_k minimum value (1)"""
        from routes.ask import AskReq

        with pytest.raises(ValidationError):
            AskReq(question="Test", top_k=0)

        with pytest.raises(ValidationError):
            AskReq(question="Test", top_k=-1)

    def test_top_k_max_value(self):
        """Test top_k maximum value (50)"""
        from routes.ask import AskReq

        with pytest.raises(ValidationError):
            AskReq(question="Test", top_k=51)

    def test_top_k_valid_range(self):
        """Test top_k accepts valid range"""
        from routes.ask import AskReq

        req1 = AskReq(question="Test", top_k=1)
        assert req1.top_k == 1

        req50 = AskReq(question="Test", top_k=50)
        assert req50.top_k == 50

    def test_boolean_defaults(self):
        """Test boolean field defaults"""
        from routes.ask import AskReq

        req = AskReq(question="Test")

        assert req.use_hybrid is True
        assert req.use_reranker is True
        assert req.multi_hop is False
        assert req.force_vietnamese is False
        assert req.include_debug is False

    def test_optional_model_paths(self):
        """Test optional model paths default to None"""
        from routes.ask import AskReq

        req = AskReq(question="Test")

        assert req.llm_model is None
        assert req.emb_model is None

    def test_vietnamese_question(self):
        """Test Vietnamese question with special characters"""
        from routes.ask import AskReq

        question = "Quy định về việc nghỉ phép năm của sĩ quan là gì?"
        req = AskReq(question=question)

        assert req.question == question

    def test_question_with_numbers_and_symbols(self):
        """Test question with numbers and common symbols"""
        from routes.ask import AskReq

        question = "Điều 15 quy định gì? (xem thêm Điều 16-20)"
        req = AskReq(question=question)

        assert req.question == question

    def test_full_valid_request(self):
        """Test full request with all fields"""
        from routes.ask import AskReq

        req = AskReq(
            question="Câu hỏi test",
            kb="test_kb",
            top_k=10,
            use_hybrid=False,
            use_reranker=False,
            multi_hop=True,
            llm_model="/path/to/model.gguf",
            emb_model="/path/to/embedding",
            force_vietnamese=True,
            include_debug=True,
        )

        assert req.question == "Câu hỏi test"
        assert req.kb == "test_kb"
        assert req.top_k == 10
        assert req.use_hybrid is False
        assert req.use_reranker is False
        assert req.multi_hop is True
        assert req.llm_model == "/path/to/model.gguf"
        assert req.emb_model == "/path/to/embedding"
        assert req.force_vietnamese is True
        assert req.include_debug is True


class TestAskReqEdgeCases:
    """Edge case tests for AskReq"""

    def test_unicode_normalization(self):
        """Test Unicode characters in question"""
        from routes.ask import AskReq

        # Vietnamese with various diacritics
        question = "Điều kiện để được xét tặng danh hiệu Anh hùng LLVTND?"
        req = AskReq(question=question)
        assert req.question == question

    def test_multiline_question(self):
        """Test multiline question"""
        from routes.ask import AskReq

        question = """Câu hỏi gồm nhiều dòng:
        - Điểm 1
        - Điểm 2
        Hãy trả lời chi tiết."""
        req = AskReq(question=question)
        assert "Điểm 1" in req.question

    def test_kb_with_underscore_and_hyphen(self):
        """Test KB name with underscore and hyphen"""
        from routes.ask import AskReq

        req = AskReq(question="Test", kb="noi-quy_2024")
        assert req.kb == "noi-quy_2024"

    def test_empty_kb_becomes_default(self):
        """Test empty KB string becomes default"""
        from routes.ask import AskReq

        # Empty string after strip should become default
        req = AskReq(question="Test", kb="   ")
        assert req.kb == "default"
