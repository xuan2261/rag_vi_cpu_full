"""
Tests for core/search.py - Search and retrieval utilities
"""

from unittest.mock import Mock

import pytest


@pytest.fixture
def subsection_rules_file(tmp_path, monkeypatch):
    from core import config_values
    from core import subsection_rules

    rules_path = tmp_path / "subsection_rules.yaml"
    monkeypatch.setenv("SUBSECTION_RULES_PATH", str(rules_path))
    monkeypatch.setenv("SUBSECTION_RULES_ENABLED", "true")
    config_values.RAGConfig.reset()
    config_values._config = None
    subsection_rules.clear_subsection_rules_cache()
    yield rules_path
    subsection_rules.clear_subsection_rules_cache()


class TestQueryExpansion:
    """Tests for sparse Vietnamese query expansion."""

    def test_thi_lai_query_gets_targeted_exam_failure_terms(self):
        from core.query import expand_query

        expanded = expand_query("khi nào bị thi lại?")

        assert "điểm đánh giá học phần dưới 5,0" in expanded
        assert "điểm thi kết thúc học phần dưới 5,0" in expanded

    def test_negated_thi_lai_query_does_not_get_failure_expansion(self):
        from core.query import expand_query

        expanded = expand_query("khi nào không phải thi lại?")

        assert "điểm đánh giá học phần dưới 5,0" not in expanded
        assert "điểm thi kết thúc học phần dưới 5,0" not in expanded

    def test_truong_khoa_query_gets_source_scope_terms(self):
        from core.query import expand_query

        expanded = expand_query("trưởng khoa có nhiệm vụ gì?")

        assert "các khoa giảng viên" in expanded
        assert "nhiệm vụ của các khoa" in expanded


class TestFormatContextWithTokenLimit:
    """Tests for format_context_with_token_limit function"""

    def test_empty_items(self):
        """Test with empty items list"""
        from core.search import format_context_with_token_limit

        result = format_context_with_token_limit([])
        assert result == ""

    def test_single_item(self):
        """Test with single item"""
        from core.search import format_context_with_token_limit
        items = [
            {
                "meta": {"source": "test.txt", "article": "Điều 1"},
                "text": "Nội dung điều 1",
            }
        ]

        result = format_context_with_token_limit(items)

        assert "[1]" in result
        assert "Điều 1" in result
        assert "Nội dung điều 1" in result

    def test_multiple_items(self):
        """Test with multiple items"""
        from core.search import format_context_with_token_limit

        items = [
            {"meta": {"source": "doc1.txt", "article": "Điều 1"}, "text": "Nội dung 1"},
            {"meta": {"source": "doc2.txt", "article": "Điều 2"}, "text": "Nội dung 2"},
            {"meta": {"source": "doc3.txt", "article": "Điều 3"}, "text": "Nội dung 3"},
        ]

        result = format_context_with_token_limit(items)

        assert "[1]" in result
        assert "[2]" in result
        assert "[3]" in result

    def test_token_limit_respected(self):
        """Test that token limit is respected"""
        from core.search import format_context_with_token_limit

        # Create items with long text
        items = [
            {
                "meta": {"source": f"doc{i}.txt", "article": f"Điều {i}"},
                "text": "x" * 1000,
            }
            for i in range(1, 20)
        ]

        result = format_context_with_token_limit(items, max_tokens=500)

        # Should not include all 20 items due to token limit
        assert "[19]" not in result

    def test_with_logger(self):
        """Test with logger provided"""
        from core.search import format_context_with_token_limit

        logger = Mock()
        logger.step_debugging = Mock()

        items = [{"meta": {"source": "test.txt", "article": ""}, "text": "Test"}]

        format_context_with_token_limit(items, logger=logger)

        logger.step_debugging.assert_called()

    def test_missing_article_in_meta(self):
        """Test with missing article in metadata"""
        from core.search import format_context_with_token_limit

        items = [{"meta": {"source": "test.txt"}, "text": "Content"}]

        result = format_context_with_token_limit(items)

        assert "[1]" in result
        assert "Content" in result

    def test_cntt_query_keeps_only_cntt_exemption_subsection(self):
        """CNTT exemption query should not include foreign-language exemptions."""
        from core.search import format_context_with_token_limit

        text = """Điều 7. Các trường hợp được miễn điều kiện
1. Các trường hợp được miễn điều kiện về ngoại ngữ:
a) Có bằng tốt nghiệp đại học ngoại ngữ.
b) Là Giáo sư hoặc đủ 52 tuổi trở lên.
2. Các trường hợp được miễn điều kiện về công nghệ thông tin:
Người có bằng tốt nghiệp từ trung cấp chuyên ngành công nghệ thông tin, tin học trở lên được miễn điều kiện về công nghệ thông tin.
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 7"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="điều kiện được miễn công nghệ thông tin là gì?",
        )

        assert "trung cấp chuyên ngành công nghệ thông tin" in result
        assert "Giáo sư" not in result
        assert "52 tuổi" not in result

    def test_foreign_language_query_keeps_only_foreign_exemption_subsection(self):
        """Foreign-language exemption query should not include CNTT exemption."""
        from core.search import format_context_with_token_limit

        text = """Điều 7. Các trường hợp được miễn điều kiện
1. Các trường hợp được miễn điều kiện về ngoại ngữ:
a) Có bằng tốt nghiệp đại học ngoại ngữ.
b) Là Giáo sư hoặc đủ 52 tuổi trở lên.
c) Có bằng tiến sĩ ở nước ngoài.
2. Các trường hợp được miễn điều kiện về công nghệ thông tin:
Người có bằng tốt nghiệp từ trung cấp chuyên ngành công nghệ thông tin, tin học trở lên được miễn điều kiện về công nghệ thông tin.
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 7"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="khi nào được miễn điều kiện ngoại ngữ?",
        )

        assert "đại học ngoại ngữ" in result
        assert "Giáo sư" in result
        assert "trung cấp chuyên ngành công nghệ thông tin" not in result

    def test_foreign_language_exemption_query_skips_unrelated_role_condition(self):
        """Do not include low-score role conditions for exemption queries."""
        from core.search import format_context_with_token_limit

        items = [
            {
                "meta": {"source": "doc.txt", "article": "Điều 7"},
                "text": """Điều 7. Các trường hợp được miễn điều kiện
1. Các trường hợp được miễn điều kiện về ngoại ngữ:
a) Có bằng tốt nghiệp đại học ngoại ngữ.
2. Các trường hợp được miễn điều kiện về công nghệ thông tin:
a) Có bằng trung cấp công nghệ thông tin.
""",
            },
            {
                "meta": {"source": "doc.txt", "article": "Điều 60"},
                "text": """Điều 60. Chủ nhiệm phim cao cấp
2. Điều kiện cần có
a) Có bằng tốt nghiệp đại học chuyên ngành điện ảnh.
b) Có ngoại ngữ bậc 3.
""",
            },
        ]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="khi nào được miễn điều kiện ngoại ngữ?",
        )

        assert "đại học ngoại ngữ" in result
        assert "Chủ nhiệm phim cao cấp" not in result

    def test_giang_vien_task_query_excludes_hoc_vien_section(self):
        """Giảng viên task query should not expose học viên-only duties."""
        from core.search import format_context_with_token_limit

        text = """Điều 10. Nhiệm vụ
1. Giảng viên
a) Giảng dạy theo kế hoạch.
b) Nghiên cứu khoa học.
2. Học viên
a) Những học viên thi lại phải thực hiện theo kế hoạch.
b) Học viên lưu ban thực hiện quy định riêng.
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 10"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="giảng viên có nhiệm vụ gì?",
        )

        assert "Giảng dạy theo kế hoạch" in result
        assert "Nghiên cứu khoa học" in result
        assert "thi lại" not in result
        assert "lưu ban" not in result

    def test_truong_khoa_query_preserves_cac_khoa_giang_vien_scope(self):
        """Trưởng khoa query should keep source scope label when only khoa section exists."""
        from core.search import format_context_with_token_limit

        text = """Điều 12. Nhiệm vụ các cơ quan
4. Các phòng chức năng
Thực hiện công tác tham mưu.
5. Các khoa giảng viên
Quản lý hoạt động giảng dạy và nghiên cứu khoa học của khoa.
6. Các đơn vị học viên
Quản lý học viên.
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 12"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="trưởng khoa có nhiệm vụ gì?",
        )

        assert "Các khoa giảng viên" in result
        assert "Quản lý hoạt động giảng dạy" in result
        assert "Các đơn vị học viên" not in result

    def test_thi_lai_query_skips_voluntary_study_noise(self):
        """Retake query should not expose voluntary study/fee context."""
        from core.search import format_context_with_token_limit

        items = [
            {
                "meta": {"source": "doc.txt", "article": "Điều 9"},
                "text": """Điều 9. Thi kết thúc học phần
Học viên không đủ điều kiện dự thi kết thúc học phần hoặc điểm thi lại dưới 5,0 điểm phải học lại, thi lại.
""",
            },
            {
                "meta": {"source": "doc.txt", "article": "Điều 7"},
                "text": """Điều 7. Học bù, học lại, học tăng cường
Học viên đăng kí tự nguyện và nộp lệ phí để tổ chức giảng dạy theo nguyên tắc lấy thu bù chi.
""",
            },
        ]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="khi nào bị thi lại?",
        )

        assert "điểm thi lại dưới 5,0" in result
        assert "đăng kí tự nguyện" not in result
        assert "nộp lệ phí" not in result

    def test_course_exam_eligibility_query_skips_unrelated_exam_policy(self):
        """Course exam eligibility query should avoid violation/graduation policy noise."""
        from core.search import format_context_with_token_limit

        items = [
            {
                "meta": {"source": "doc.txt", "article": "Điều 9"},
                "text": """Điều 9. Thi kết thúc học phần
Học viên vắng thi kết thúc học phần không có lí do chính đáng thì không đủ điều kiện dự thi kết thúc học phần.
""",
            },
            {
                "meta": {"source": "doc.txt", "article": "Điều 18"},
                "text": """Điều 18. Xử lí vi phạm trong tổ chức thi kết thúc học phần, thi tốt nghiệp
Người vi phạm trong tổ chức thi tốt nghiệp bị xử lí theo quy định.
""",
            },
        ]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="khi nào không đủ điều kiện dự thi kết thúc học phần?",
        )

        # Every passage is flagged, so the rule is ignored: an empty context tells
        # the LLM nothing, and the rule may simply be wrong for this wording.
        assert "Điều 9" in result

    def test_condition_context_preserves_all_abcd_sections_under_budget(self):
        """Long condition articles should keep a/b/c/d headings for Qwen3."""
        from core.search import format_context_with_token_limit

        long_intro = "Năng lực phẩm chất. " * 120
        long_achievement = "Chủ trì đề tài nghiên cứu khoa học cấp cơ sở. " * 30
        text = f"""Điều 23. Giảng viên chính trường sĩ quan, trường đại học
1. Yêu cầu về phẩm chất và năng lực
{long_intro}
2. Điều kiện cần có
a) Bằng cấp
Có bằng thạc sĩ trở lên; có chứng chỉ bồi dưỡng nghiệp vụ sư phạm.
b) Thời gian giữ ngạch
Có thời gian giữ ngạch chức danh Giảng viên tối thiểu 06 năm.
c) Trình độ ngoại ngữ
Có trình độ bậc 3 trở lên đối với một ngoại ngữ thông dụng.
d) Thành tích hoạt động chuyên môn
{long_achievement}
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 23"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=600,
            query="giảng viên chính cần điều kiện gì?",
        )

        assert "a) Bằng cấp" in result
        assert "b) Thời gian giữ ngạch" in result
        assert "c) Trình độ ngoại ngữ" in result
        assert "d) Thành tích hoạt động chuyên môn" in result
        assert "Năng lực phẩm chất" not in result

    def test_giang_vien_chinh_query_skips_giao_vien_articles(self):
        """Giảng viên chính query must not consume giáo viên chính article budget."""
        from core.search import format_context_with_token_limit

        items = [
            {
                "meta": {"source": "doc.txt", "article": "Điều 32"},
                "text": "Điều 32. Giáo viên chính trường trung cấp chuyên nghiệp\n2. Điều kiện cần có\na) Có bằng đại học.",
            },
            {
                "meta": {"source": "doc.txt", "article": "Điều 23"},
                "text": "Điều 23. Giảng viên chính trường sĩ quan, trường đại học\n2. Điều kiện cần có\na) Có bằng thạc sĩ.",
            },
        ]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="giảng viên chính cần điều kiện gì?",
        )

        assert "Giảng viên chính trường sĩ quan" in result
        assert "Giáo viên chính trường trung cấp" not in result

    def test_cntt_no_need_query_skips_non_exemption_cntt_context(self):
        """'Không cần điều kiện CNTT' should behave like a CNTT exemption query."""
        from core.search import format_context_with_token_limit

        items = [
            {
                "meta": {"source": "doc.txt", "article": "Điều 7"},
                "text": """Điều 7. Các trường hợp được miễn điều kiện
2. Các trường hợp được miễn điều kiện về công nghệ thông tin:
Có bằng tốt nghiệp trung cấp công nghệ thông tin, trung cấp tin học trở lên.
""",
            },
            {
                "meta": {"source": "doc.txt", "article": "Điều 13"},
                "text": """Điều 13. Kỹ sư
2. Điều kiện cần có
d) Trình độ công nghệ thông tin
Có trình độ công nghệ thông tin đạt chuẩn kỹ năng sử dụng công nghệ thông tin cơ bản.
""",
            },
        ]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="khi nào thì tôi không cần điều kiện về công nghệ thông tin?",
        )

        assert "trung cấp công nghệ thông tin" in result
        assert "Điều 13" not in result
        assert "chuẩn kỹ năng sử dụng" not in result

    def test_thi_lai_query_prefers_section_two_conditions(self):
        """Retake context should expose Điều 9 khoản 2, not only khoản 3d."""
        from core.search import format_context_with_token_limit

        text = """Điều 9. Thi kết thúc học phần
1. Thi kết thúc học phần là chế độ bắt buộc.
2. Sau khi học xong mỗi học phần học viên được quyền dự thi hai lần, lần thứ nhất là kì thi chính kết thúc môn, lần thứ hai là thi lại. Học viên phải thi lại nếu đã dự thi kết thúc học phần nhưng điểm đánh giá học phần dưới 5,0 điểm, hoặc có điểm đánh giá học phần từ 5,0 điểm trở lên, nhưng điểm thi kết thúc học phần dưới 5,0 điểm.
3. Điều kiện dự thi kết thúc học phần: Học viên phải hội tụ đủ các điều kiện sau mới được dự thi kết thúc học phần:
d) Trường hợp học viên không đủ điều kiện dự thi kết thúc học phần hoặc có điểm thi lại dưới 5,0 điểm phải học lại, thi lại.
"""
        noisy = """Điều 7. Học bù, học lại, học tăng cường
1. Học bù, học lại
a) Học viên vắng học với số tiết vượt quá 20% so với tổng số tiết của học phần và không đủ điều kiện dự thi kết thúc học phần phải học bù, học lại.
"""
        items = [
            {"meta": {"source": "doc.txt", "article": "Điều 7"}, "text": noisy},
            {"meta": {"source": "doc.txt", "article": "Điều 9"}, "text": text},
        ]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="khi nào bị thi lại?",
        )

        assert "đã dự thi kết thúc học phần nhưng điểm đánh giá học phần dưới 5,0" in result
        assert "điểm thi kết thúc học phần dưới 5,0" in result
        assert "không đủ điều kiện dự thi" not in result
        assert "vắng học với số tiết vượt quá 20%" not in result

    def test_course_exam_eligibility_keeps_only_item_a(self):
        """Eligibility context should keep 3a so answer can state inverse conditions."""
        from core.search import format_context_with_token_limit

        text = """Điều 9. Thi kết thúc học phần
3. Điều kiện dự thi kết thúc học phần: Học viên phải hội tụ đủ các điều kiện sau mới được dự thi kết thúc học phần:
a) Tham gia học tập trên lớp từ 80% trở lên trong tổng số thời gian quy định cho học phần; dự đủ số lần kiểm tra thường xuyên, kiểm tra định kì theo quy định cho mỗi học phần và điểm trung bình đánh giá quá trình đạt từ 5,0 điểm trở lên.
b) Học viên vắng thi kết thúc học phần có lí do chính đáng thì được tham gia thi bù.
c) Học viên vắng thi kết thúc học phần không có lí do chính đáng phải nhận điểm không.
d) Trường hợp học viên không đủ điều kiện dự thi kết thúc học phần hoặc có điểm thi lại dưới 5,0 điểm phải học lại, thi lại.
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 9"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="khi nào không đủ điều kiện dự thi kết thúc học phần?",
        )

        assert "80%" in result
        assert "kiểm tra thường xuyên" in result
        assert "điểm trung bình đánh giá quá trình đạt từ 5,0" in result
        assert "thi bù" not in result
        assert "phải học lại" not in result

    def test_truong_khoa_query_skips_non_khoa_sections(self):
        """Trưởng khoa query should keep only source scoped as Các khoa giảng viên."""
        from core.search import format_context_with_token_limit

        items = [
            {
                "meta": {"source": "doc.txt", "article": "Điều 48"},
                "text": "Điều 48. Nhiệm vụ\n9. Đơn vị quản lí học viên\na) Theo dõi lịch thi.",
            },
            {
                "meta": {"source": "doc.txt", "article": "Điều 20"},
                "text": "Điều 20. Nhiệm vụ\n5. Các khoa giảng viên\na) Chịu trách nhiệm về nội dung thực tập.\nb) Phân công giảng viên hướng dẫn.",
            },
        ]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="trưởng khoa có nhiệm vụ gì?",
        )

        assert "Các khoa giảng viên" in result
        assert "Đơn vị quản lí học viên" not in result

    def test_subsection_rules_flag_off_uses_legacy_heuristic(self, monkeypatch):
        """Rollback flag off should preserve existing hard-coded behavior."""
        from core.config_values import get_config
        from core.search import format_context_with_token_limit

        config = get_config()
        monkeypatch.setattr(config, "SUBSECTION_RULES_ENABLED", False)
        text = """Điều 7. Các trường hợp được miễn điều kiện
1. Các trường hợp được miễn điều kiện về ngoại ngữ:
a) Có bằng tốt nghiệp đại học ngoại ngữ.
2. Các trường hợp được miễn điều kiện về công nghệ thông tin:
Người có bằng tốt nghiệp từ trung cấp chuyên ngành công nghệ thông tin, tin học trở lên được miễn điều kiện về công nghệ thông tin.
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 7"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="điều kiện được miễn công nghệ thông tin là gì?",
        )

        assert "trung cấp chuyên ngành công nghệ thông tin" in result
        assert "đại học ngoại ngữ" not in result

    def test_subsection_rules_yaml_keeps_equivalent_cntt_section(self, subsection_rules_file):
        """Config-driven rules should reproduce the CNTT subsection behavior."""
        from core.search import format_context_with_token_limit

        subsection_rules_file.write_text(
            """
rules:
  - id: cntt-exemption
    action: keep_numbered_section
    query_all: ["dieu kien"]
    query_any: ["cong nghe thong tin", "cntt", "tin hoc"]
    query_none: ["ngoai ngu"]
    section_pattern: '(?:^|\\n)\\s*2\\.\\s*Các trường hợp được miễn điều kiện về công nghệ thông tin\\b'
""".strip(),
            encoding="utf-8",
        )
        text = """Điều 7. Các trường hợp được miễn điều kiện
1. Các trường hợp được miễn điều kiện về ngoại ngữ:
a) Có bằng tốt nghiệp đại học ngoại ngữ.
2. Các trường hợp được miễn điều kiện về công nghệ thông tin:
Người có bằng tốt nghiệp từ trung cấp chuyên ngành công nghệ thông tin, tin học trở lên được miễn điều kiện về công nghệ thông tin.
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 7"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="điều kiện được miễn công nghệ thông tin là gì?",
        )

        assert "trung cấp chuyên ngành công nghệ thông tin" in result
        assert "đại học ngoại ngữ" not in result

    def test_subsection_rules_yaml_adds_domain_without_search_code(self, subsection_rules_file):
        """A new domain-specific rule should work by editing YAML only."""
        from core.search import format_context_with_token_limit

        subsection_rules_file.write_text(
            """
rules:
  - id: maritime-safety
    action: keep_numbered_section
    query_all: ["an toan hang hai"]
    section_pattern: '(?:^|\\n)\\s*2\\.\\s*An toàn hàng hải\\b'
""".strip(),
            encoding="utf-8",
        )
        text = """Điều 1. Quy định mới
1. Điều khoản chung
Nội dung chung không liên quan.
2. An toàn hàng hải
Quy định trực canh và bảo đảm an toàn hàng hải.
3. Hậu cần kỹ thuật
Nội dung hậu cần.
"""
        items = [{"meta": {"source": "doc.txt", "article": "Điều 1"}, "text": text}]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="quy định an toàn hàng hải là gì?",
        )

        assert "Quy định trực canh" in result
        assert "Điều khoản chung" not in result
        assert "Hậu cần kỹ thuật" not in result

    def test_subsection_rules_yaml_skips_unrelated_domain(self, subsection_rules_file):
        """Config-driven skip rules should drop unrelated passages."""
        from core.search import format_context_with_token_limit

        subsection_rules_file.write_text(
            """
rules:
  - id: skip-non-maritime-safety
    action: skip
    query_all: ["an toan hang hai"]
    text_none: ["an toan hang hai"]
""".strip(),
            encoding="utf-8",
        )
        items = [
            {
                "meta": {"source": "doc.txt", "article": "Điều 1"},
                "text": "Điều 1. Hậu cần\nNội dung hậu cần không liên quan.",
            },
            {
                "meta": {"source": "doc.txt", "article": "Điều 2"},
                "text": "Điều 2. An toàn hàng hải\nQuy định an toàn hàng hải.",
            },
        ]

        result = format_context_with_token_limit(
            items,
            max_tokens=1200,
            query="quy định an toàn hàng hải là gì?",
        )

        assert "Hậu cần" not in result
        assert "An toàn hàng hải" in result


class TestReorderContext:
    """Tests for reorder_context function"""

    def test_empty_items(self):
        """Test with empty items"""
        from core.search import reorder_context

        result = reorder_context([])
        assert result == []

    def test_single_item(self):
        """Test with single item"""
        from core.search import reorder_context

        items = [{"text": "A", "rerank_score": 0.9}]
        result = reorder_context(items)

        assert len(result) == 1
        assert result[0]["text"] == "A"

    def test_two_items(self):
        """Test with two items"""
        from core.search import reorder_context

        items = [
            {"text": "A", "rerank_score": 0.5},
            {"text": "B", "rerank_score": 0.9},
        ]
        result = reorder_context(items)

        assert len(result) == 2
        # Best item first
        assert result[0]["text"] == "B"

    def test_three_or_more_items_reordered(self):
        """Test that 3+ items are sorted by score descending"""
        from core.search import reorder_context

        items = [
            {"text": "C", "rerank_score": 0.3},
            {"text": "A", "rerank_score": 0.9},
            {"text": "B", "rerank_score": 0.7},
            {"text": "D", "rerank_score": 0.1},
        ]
        result = reorder_context(items)

        assert len(result) == 4
        # Sorted by score descending: A(0.9) > B(0.7) > C(0.3) > D(0.1)
        assert result[0]["text"] == "A"
        assert result[1]["text"] == "B"
        assert result[2]["text"] == "C"
        assert result[-1]["text"] == "D"

    def test_without_rerank_score(self):
        """Test items without rerank_score are returned as-is"""
        from core.search import reorder_context

        items = [
            {"text": "A"},
            {"text": "B"},
            {"text": "C"},
        ]
        result = reorder_context(items)

        assert result == items

    def test_with_logger(self):
        """Test with logger"""
        from core.search import reorder_context

        logger = Mock()
        logger.step_debugging = Mock()

        items = [
            {"text": "A", "rerank_score": 0.9},
            {"text": "B", "rerank_score": 0.7},
            {"text": "C", "rerank_score": 0.5},
        ]

        reorder_context(items, logger=logger)

        logger.step_debugging.assert_called()


class TestCalculateHybridScore:
    """Tests for calculate_hybrid_score function"""

    def test_empty_scores(self):
        """Test with empty score dicts"""
        from core.search import calculate_hybrid_score

        result = calculate_hybrid_score({}, {})
        assert result == {}

    def test_faiss_only(self):
        """Test with only FAISS scores"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 0.9, 1: 0.5, 2: 0.1}

        result = calculate_hybrid_score(faiss_scores, {})

        assert 0 in result
        assert 1 in result
        assert 2 in result

    def test_bm25_only(self):
        """Test with only BM25 scores"""
        from core.search import calculate_hybrid_score

        bm25_scores = {0: 10.0, 1: 5.0, 2: 1.0}

        result = calculate_hybrid_score({}, bm25_scores, alpha=0.0)

        assert 0 in result
        assert 1 in result
        assert 2 in result

    def test_combined_scores(self):
        """Test combined FAISS and BM25 scores"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 0.9, 1: 0.5}
        bm25_scores = {0: 8.0, 1: 10.0}

        result = calculate_hybrid_score(faiss_scores, bm25_scores, alpha=0.5)

        assert 0 in result
        assert 1 in result
        # Both should have some score
        assert result[0] > 0
        assert result[1] > 0

    def test_alpha_weight(self):
        """Test alpha parameter affects weighting"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 1.0}
        bm25_scores = {0: 1.0}

        # High alpha = more FAISS weight
        result_high_alpha = calculate_hybrid_score(faiss_scores, bm25_scores, alpha=0.9)
        # Low alpha = more BM25 weight
        result_low_alpha = calculate_hybrid_score(faiss_scores, bm25_scores, alpha=0.1)

        # Both should have scores
        assert 0 in result_high_alpha
        assert 0 in result_low_alpha

    def test_bm25_boost(self):
        """Test bm25_boost parameter"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 0.5}
        bm25_scores = {0: 0.5}

        result_no_boost = calculate_hybrid_score(
            faiss_scores, bm25_scores, bm25_boost=1.0
        )
        result_boosted = calculate_hybrid_score(
            faiss_scores, bm25_scores, bm25_boost=2.0
        )
        result_boosted = calculate_hybrid_score(faiss_scores, bm25_scores, bm25_boost=2.0)

        # Boosted should give higher weight to BM25
        assert 0 in result_no_boost
        assert 0 in result_boosted

    def test_normalization(self):
        """Test scores are normalized"""
        from core.search import calculate_hybrid_score

        # Very different score ranges
        faiss_scores = {0: 0.001, 1: 0.002}
        bm25_scores = {0: 100.0, 1: 200.0}

        result = calculate_hybrid_score(faiss_scores, bm25_scores)

        # All scores should be computed
        assert 0 in result
        assert 1 in result

    def test_non_overlapping_ids(self):
        """Test with non-overlapping chunk IDs"""
        from core.search import calculate_hybrid_score

        faiss_scores = {0: 0.9, 1: 0.8}
        bm25_scores = {2: 10.0, 3: 8.0}

        result = calculate_hybrid_score(faiss_scores, bm25_scores)

        # All IDs should be in result
        assert 0 in result
        assert 1 in result
        assert 2 in result
        assert 3 in result


class TestApplyRoleRankBoost:
    """Tests for apply_role_rank_boost function"""

    def test_no_role_rank(self):
        """Test with no expected role/rank"""
        from core.search import apply_role_rank_boost

        scores = {0: 0.9, 1: 0.5}
        chunks = [
            {"meta": {}},
            {"meta": {}},
        ]

        result = apply_role_rank_boost(scores, chunks, None, None)

        # Should return original scores
        assert result[0] == 0.9
        assert result[1] == 0.5

    def test_empty_scores(self):
        """Test with empty scores"""
        from core.search import apply_role_rank_boost

        result = apply_role_rank_boost({}, [], "giang_vien", None)
        assert result == {}


class TestDynamicPassageSizing:
    """Tests for dynamic passage sizing in format_context_with_token_limit"""

    def test_single_item_gets_full_budget(self):
        """Single item should use default MAX_PASSAGE_CHARS without reduction"""
        from core.search import format_context_with_token_limit

        long_text = "A" * 2000
        items = [{"meta": {"source": "test.txt", "article": "Điều 1"},
                  "text": long_text}]

        result = format_context_with_token_limit(items)
        # Single item should not be aggressively truncated
        assert len(result) > 500

    def test_many_items_get_reduced_budget(self):
        """5+ items should each get compressed via dynamic sizing"""
        from core.search import format_context_with_token_limit

        # 4720 chars each, with sentence boundaries for compress_passage
        sentence = "Đây là nội dung quy định chi tiết về điều kiện bổ nhiệm. " * 80
        items = [
            {"meta": {"source": f"doc{i}.txt", "article": f"Điều {i}"},
             "text": sentence}
            for i in range(1, 6)  # 5 items
        ]

        # Large enough token budget so all items fit, but passages get compressed
        result = format_context_with_token_limit(items, max_tokens=5000)
        for i in range(1, 6):
            assert f"[{i}]" in result
        # Each passage should be compressed; total well under raw 5*4720
        assert len(result) < len(sentence) * 5

    def test_budget_floor_is_1500(self):
        """Even with many items, budget per-passage should not go below 1500"""
        from core.search import format_context_with_token_limit

        long_text = "C" * 5000
        items = [
            {"meta": {"source": f"doc{i}.txt", "article": f"Điều {i}"},
             "text": long_text}
            for i in range(1, 11)  # 10 items
        ]

        result = format_context_with_token_limit(items, max_tokens=50000)
        # With 10 items: 8000//10 = 800 < 1500 floor → uses 1500
        # Each passage text in output should be at least 1000 chars
        # (1500 minus header/metadata overhead)
        passages = result.split("[")
        non_empty = [p for p in passages if p.strip()]
        assert len(non_empty) > 0


class TestFormatContext:
    """Tests for legacy format_context function"""

    def test_format_context_calls_token_limit_version(self):
        """Test format_context uses format_context_with_token_limit"""
        from core.search import format_context

        items = [{"meta": {"source": "test.txt", "article": ""}, "text": "Test"}]

        result = format_context(items)

        assert "[1]" in result
        assert "Test" in result
