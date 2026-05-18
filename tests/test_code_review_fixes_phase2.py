import pytest
from core.query import expand_query
from utils.legal_utils import detect_role_and_rank_from_query
from core.context import compress_passage, filter_context_by_query_intent
import inspect

def test_expand_query_limit():
    # Test query with many EDU intent hits
    q = "điều kiện ngoại ngữ tin học bằng cấp giảng viên chính"
    expanded = expand_query(q)
    # Check that not all extra terms are added, maybe count words to see if it's limited
    # We can check that the expanded string only added a max of 3 edu expansions
    edu_terms = ["yêu cầu tiêu chuẩn cần có", "tiếng anh bậc khung năng lực", "công nghệ thông tin máy tính", "học vị chứng chỉ văn bằng"]
    count_edu = sum(1 for term in edu_terms if term in expanded)
    assert count_edu <= 3, f"Expected max 3 EDU expansions, got {count_edu}"
    
    # Role expansions limit check
    role_terms = ["giảng viên", "giáo viên", "nhà giáo", "giảng dạy", "đứng lớp", "giảng viên chính"]
    count_role = sum(1 for term in role_terms if term in expanded and term not in q)
    assert count_role <= 2, f"Expected max 2 ROLE expansions, got {count_role}"

def test_detect_role_and_rank_from_query():
    r, rank = detect_role_and_rank_from_query("Giảng viên cao cấp cần gì?")
    assert r == "giang_vien"
    assert rank == "cao_cap"
    
    r, rank = detect_role_and_rank_from_query("Kỹ sư chính")
    assert r == "ky_su"
    assert rank == "chinh"

def test_compress_passage_default_max_chars():
    sig = inspect.signature(compress_passage)
    assert sig.parameters['max_chars'].default == 800, "max_chars should default to 800"


def test_compress_passage_does_not_emit_copyable_ellipsis_markers():
    text = (
        "Điều 23. Giảng viên chính trường sĩ quan, trường đại học\n"
        "1. Yêu cầu về phẩm chất và năng lực\n"
        + ("Nội dung mở đầu không trực tiếp liên quan. " * 30)
        + "\n2. Điều kiện cần có\n"
        "a) Có bằng thạc sĩ trở lên phù hợp với chuyên ngành giảng dạy;\n"
        "b) Có thời gian giữ ngạch chức danh Giảng viên tối thiểu 06 năm;\n"
        "c) Có trình độ ngoại ngữ bậc 3 trở lên;\n"
        "d) Có thành tích hoạt động chuyên môn đáp ứng quy định."
    )

    compressed = compress_passage(text, max_chars=360)

    assert "Điều 23. Giảng viên chính" in compressed
    assert "2. Điều kiện cần có" in compressed
    assert "[...]" not in compressed
    assert "..." not in compressed

from unittest.mock import patch

def test_filter_context_uses_central_logic():
    # Mock detect_role_and_rank_from_query to return something specific
    with patch('utils.legal_utils.detect_role_and_rank_from_query', return_value=("ky_su", "cao_cap")):
        ctx_items = [{"text": "Kỹ sư cao cấp", "meta": {"role": "ky_su", "rank": "cao_cap"}}]
        # Even if query says "Giảng viên", the mock will force "ky_su" "cao_cap"
        filtered, _ = filter_context_by_query_intent("Giảng viên", ctx_items)
        assert len(filtered) == 1
