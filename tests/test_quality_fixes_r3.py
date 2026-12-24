"""
TDD tests for Round 3 fixes: retry on missing citations, strip hallucinated articles,
and 'khởi đầu' rank detection.
"""

import re
import unittest
from unittest.mock import patch

from core.config_values import RAGConfig


class TestRetryOnMissingCitations(unittest.TestCase):
    """Fix C: Missing citations should trigger retry in validate_and_retry_response."""

    def test_missing_citations_triggers_retry_condition(self):
        """validate_and_retry should NOT return ans as-is when citations missing."""
        from core.response_validator import get_response_validator, reset_response_validator
        reset_response_validator()
        validator = get_response_validator()

        ans = "Không cần CNTT khi có bằng trung cấp CNTT theo Điều 85."
        validation = validator.validate(ans, context="[1] Điều 7...", question="miễn CNTT?")

        # Missing citations should be in issues
        self.assertTrue(
            any("Missing citations" in i for i in validation.issues),
            f"Expected 'Missing citations' in issues, got: {validation.issues}"
        )
        self.assertFalse(validation.is_valid)
        reset_response_validator()


class TestHallucinatedArticleInRetry(unittest.TestCase):
    """Fix C: Hallucinated article numbers should trigger retry."""

    def test_hallucinated_article_detected_in_validate(self):
        """validate_article_references should catch Điều 85 when only Điều 7 in passages."""
        from core.response_validator import get_response_validator, reset_response_validator
        reset_response_validator()
        validator = get_response_validator()

        ans = "Miễn CNTT theo Điều 85."
        passages_articles = ["Điều 7. Các trường hợp được miễn"]
        result = validator.validate_article_references(ans, passages_articles)

        self.assertFalse(result["valid"])
        self.assertIn("Điều 85", result["hallucinated"])
        reset_response_validator()


class TestStripHallucinatedArticles(unittest.TestCase):
    """Fix D: clean_response_text should strip hallucinated Điều N references."""

    def test_strips_hallucinated_dieu(self):
        """Strip 'theo Điều 85' when ctx_articles only has Điều 7."""
        from core.text_processing import clean_response_text

        text = "Miễn CNTT khi đáp ứng các trường hợp theo Điều 85."
        ctx_articles = ["Điều 7"]
        result = clean_response_text(text, ctx_articles=ctx_articles)
        self.assertNotIn("Điều 85", result)
        self.assertIn("Miễn CNTT", result)

    def test_keeps_valid_dieu(self):
        """Keep 'Điều 7' when ctx_articles has Điều 7."""
        from core.text_processing import clean_response_text

        text = "Miễn CNTT theo Điều 7 khoản 2 [1]."
        ctx_articles = ["Điều 7"]
        result = clean_response_text(text, ctx_articles=ctx_articles)
        self.assertIn("Điều 7", result)

    def test_keeps_valid_cross_reference_from_rich_context_evidence(self):
        """Keep supported cross-document references when evidence contains the article."""
        from core.text_processing import clean_response_text

        text = "Điều kiện này được thực hiện theo Điều 6 Nghị định số 40/2014/NĐ-CP [1]."
        ctx_articles = [
            "Điều 23. Giảng viên chính",
            "Nguồn trích dẫn: Điều 6 Nghị định số 40/2014/NĐ-CP quy định tiêu chuẩn chung.",
        ]
        result = clean_response_text(text, ctx_articles=ctx_articles)

        self.assertIn("Điều 6", result)
        self.assertIn("40/2014/NĐ-CP", result)

    def test_context_evidence_collects_article_refs_beyond_first_line(self):
        from routes.ask import _collect_context_article_evidence as collect_sync
        from routes.ask_streaming_handler import _collect_context_article_evidence as collect_stream

        ctx_items = [
            {
                "meta": {"source": "doc.txt", "article": "Điều 23. Giảng viên chính"},
                "text": (
                    "Điều 23. Giảng viên chính\n"
                    "Tiêu chuẩn chức danh thực hiện theo Điều 6 Nghị định số 40/2014/NĐ-CP."
                ),
            }
        ]

        for collect in (collect_sync, collect_stream):
            evidence = collect(ctx_items)
            self.assertTrue(any("Điều 6" in item for item in evidence))

    def test_no_strip_without_ctx_articles(self):
        """Without ctx_articles param, keep all Điều N references."""
        from core.text_processing import clean_response_text

        text = "Theo Điều 85 cần có bằng thạc sĩ."
        result = clean_response_text(text)
        self.assertIn("Điều 85", result)


class TestCompactAnswerNormalization(unittest.TestCase):
    """Normalize list-heavy answers and citation placement."""

    def test_standalone_citation_line_is_merged(self):
        """A citation marker must not remain on its own line."""
        from core.text_processing import clean_response_text

        text = "- Có bằng thạc sĩ\n[1]\n- Có 6 năm công tác\n[2]"
        result = clean_response_text(text)

        self.assertNotRegex(result, r"(?m)^\[\d+\]$")
        self.assertIn("Có bằng thạc sĩ [1]", result)
        self.assertIn("Có 6 năm công tác [2]", result)

    def test_streaming_single_passage_missing_citation_gets_light_fix(self):
        """Streaming post-validation should add [1] for one-passage answers."""
        from core.text_processing import lightweight_validate_answer_text

        result = lightweight_validate_answer_text(
            "Được miễn khi có bằng trung cấp công nghệ thông tin.",
            question="điều kiện được miễn công nghệ thông tin là gì?",
            context="[1] Điều 7\nNgười có bằng trung cấp CNTT được miễn.",
            num_passages=1,
        )

        self.assertTrue(result.endswith("[1]"))

    def test_leading_citation_moves_to_sentence_end(self):
        """A leading source citation should render at the end of the sentence."""
        from core.text_processing import lightweight_validate_answer_text

        result = lightweight_validate_answer_text(
            "[1] Khi có bằng tốt nghiệp trung cấp công nghệ thông tin.",
            question="khi nào không cần điều kiện công nghệ thông tin?",
            context="[1] Điều 7\nCó bằng trung cấp công nghệ thông tin.",
            num_passages=1,
        )

        self.assertEqual(
            result,
            "Khi có bằng tốt nghiệp trung cấp công nghệ thông tin. [1]",
        )

    def test_bracket_numbering_converts_to_valid_bullets(self):
        """Bracketed item numbers should not become fake citation refs."""
        from core.text_processing import lightweight_validate_answer_text

        result = lightweight_validate_answer_text(
            "[1] Chịu trách nhiệm về chương trình thực tập.\n"
            "[2] Căn cứ kế hoạch đào tạo để xây dựng quy trình.\n"
            "[3] Phân công giảng viên hướng dẫn.",
            question="trưởng khoa có nhiệm vụ gì?",
            context=(
                "[1] Điều 20\n5. Các khoa giảng viên\n"
                "Chịu trách nhiệm về chương trình thực tập. Phân công giảng viên.\n"
                "[2] Điều 48\nCác khoa xây dựng quy trình theo kế hoạch đào tạo.\n"
            ),
            num_passages=2,
        )

        self.assertIn("- Chịu trách nhiệm", result)
        self.assertIn("- Căn cứ kế hoạch", result)
        self.assertIn("- Phân công giảng viên", result)
        refs = {int(x) for x in re.findall(r"\[(\d+)\]", result)}
        self.assertTrue(refs)
        self.assertLessEqual(max(refs), 2)
        self.assertNotIn("[3]", result)

    def test_condition_heading_list_preserves_child_bullets(self):
        """Numbered condition headings must not collapse child bullets with semicolons."""
        from core.text_processing import lightweight_validate_answer_text

        result = lightweight_validate_answer_text(
            "1. **Bằng cấp** [1]\n"
            "- Có bằng thạc sĩ. [1]\n"
            "- Có chứng chỉ nghiệp vụ. [1]\n"
            "2. **Thời gian** [1]\n"
            "- Có 06 năm giữ ngạch. [1]",
            question="giảng viên chính cần điều kiện gì?",
            context="[1] Điều 23\nCó bằng thạc sĩ. Có 06 năm giữ ngạch.",
            num_passages=1,
        )

        self.assertIn("- **Bằng cấp:** [1]", result)
        self.assertIn("- Có bằng thạc sĩ. [1]", result)
        self.assertIn("- Có chứng chỉ nghiệp vụ. [1]", result)
        self.assertIn("- **Thời gian:** [1]", result)
        self.assertIn("- Có 06 năm giữ ngạch. [1]", result)
        self.assertNotIn(":;", result)
        self.assertNotIn("; Có chứng chỉ nghiệp vụ", result)
        self.assertNotRegex(result, r"(?m)^1\.\s+\*\*Bằng cấp")

    def test_institution_condition_groups_do_not_semicolon_collapse(self):
        """Final answer for multi-institution conditions should keep readable groups."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "1. **TRƯỜNG SQ/ĐH**\n"
            "- Điều kiện cần có:\n"
            "- Có bằng thạc sĩ. [1]\n"
            "- Có 06 năm giữ ngạch. [1]\n"
            "2. **HV CHUYÊN NGÀNH**\n"
            "- Điều kiện cần có:\n"
            "- Có bằng thạc sĩ. [2]\n"
            "- Có 06 năm giữ ngạch. [2]",
            question="giảng viên chính cần điều kiện gì?",
            context=(
                "[1] Điều 23\n=== TRƯỜNG SQ/ĐH ===\n"
                "Có bằng thạc sĩ. Có 06 năm giữ ngạch.\n"
                "[2] Điều 20\n=== HV CHUYÊN NGÀNH ===\n"
                "Có bằng thạc sĩ. Có 06 năm giữ ngạch."
            ),
            num_passages=2,
        )

        self.assertIn("flattened_condition_heading_lists", actions)
        self.assertIn("**TRƯỜNG SQ/ĐH**", result)
        self.assertIn("**HV CHUYÊN NGÀNH**", result)
        self.assertGreaterEqual(result.count("\n"), 5)
        self.assertNotIn(":;", result)
        self.assertNotIn("; Có 06 năm", result)

    def test_dangling_condition_intro_gets_closed_and_cited(self):
        """Orphan 'các điều kiện sau:' lines should not render as empty lists."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "- **Giảng viên chính trường sĩ quan, trường đại học**\n"
            "- Có bằng thạc sĩ [1].\n"
            "- Trong thời gian giữ ngạch khởi đầu, có thành tích hoạt động "
            "chuyên môn đáp ứng các điều kiện sau:\n\n"
            "- **Giảng viên chính học viện chuyên ngành**\n"
            "- Có bằng thạc sĩ [2].\n"
            "- Trong thời gian giữ ngạch khởi đầu, có thành tích hoạt động "
            "chuyên môn đáp ứng các điều kiện sau:",
            question="giảng viên chính cần điều kiện gì?",
            context=(
                "[1] Điều 23\n=== TRƯỜNG SQ/ĐH ===\nCó thành tích hoạt động chuyên môn.\n"
                "[2] Điều 20\n=== HV CHUYÊN NGÀNH ===\nCó thành tích hoạt động chuyên môn."
            ),
            num_passages=2,
        )

        self.assertIn("closed_dangling_condition_intro", actions)
        self.assertNotIn("các điều kiện sau:", result)
        self.assertIn("đáp ứng quy định. [1]", result)
        self.assertIn("đáp ứng quy định. [2]", result)

    def test_dangling_condition_intro_with_citation_period_gets_closed(self):
        """A cited orphan intro ending with a period is still a dangling list."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "- **Giảng viên chính trường sĩ quan, trường đại học**\n"
            "- Trong thời gian giữ ngạch khởi đầu, có thành tích hoạt động "
            "chuyên môn đáp ứng các điều kiện sau. [1]\n\n"
            "- **Giảng viên chính học viện chuyên ngành**\n"
            "- Có bằng thạc sĩ [2].",
            question="giảng viên chính cần điều kiện gì?",
            context=(
                "[1] Điều 23\n=== TRƯỜNG SQ/ĐH ===\nCó thành tích hoạt động chuyên môn.\n"
                "[2] Điều 20\n=== HV CHUYÊN NGÀNH ===\nCó bằng thạc sĩ."
            ),
            num_passages=2,
        )

        self.assertIn("closed_dangling_condition_intro", actions)
        self.assertNotIn("các điều kiện sau", result)
        self.assertIn("đáp ứng quy định [1].", result)

    def test_copied_context_source_headers_are_dropped(self):
        """LLM-copied context headers must not appear as answer bullets."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "**Trường Sĩ quan/Đại học**\n"
            "- Bằng cấp: Có bằng thạc sĩ [1].\n"
            "- Điều 23. Giảng viên chính trường sĩ quan, trường đại học Tieuchuanchucdanhsqkt [1]\n"
            "- Điều 20. Giảng viên chính học viện chuyên ngành Tieuchuanchucdanhsqkt [2]",
            question="giảng viên chính cần điều kiện gì?",
            context=(
                "[1] Điều 23. Giảng viên chính trường sĩ quan, trường đại học Tieuchuanchucdanhsqkt\n"
                "=== TRƯỜNG SQ/ĐH ===\nCó bằng thạc sĩ.\n"
                "[2] Điều 20. Giảng viên chính học viện chuyên ngành Tieuchuanchucdanhsqkt\n"
                "=== HV CHUYÊN NGÀNH ===\nCó bằng thạc sĩ."
            ),
            num_passages=2,
        )

        self.assertIn("dropped_context_header_lines", actions)
        self.assertIn("Bằng cấp: Có bằng thạc sĩ [1].", result)
        self.assertNotIn("Tieuchuanchucdanhsqkt", result)
        self.assertNotIn("Điều 20. Giảng viên chính học viện", result)

    def test_streaming_multi_passage_missing_citations_preserves_format(self):
        """Do not replace a good streamed answer with context-only fallback."""
        from core.text_processing import lightweight_validate_answer_text

        answer = (
            "**Bằng cấp:** Có bằng thạc sĩ trở lên.\n"
            "- **Thời gian:** Có 6 năm giữ chức danh giảng viên.\n"
            "- **Ngoại ngữ/CNTT:** Đáp ứng bậc ngoại ngữ và chuẩn CNTT."
        )
        context = (
            "[1] Điều 23. Giảng viên chính\n"
            "Có bằng thạc sĩ trở lên. Có 6 năm giữ chức danh giảng viên.\n"
            "[2] Điều 20. Giảng viên chính\n"
            "Đáp ứng bậc ngoại ngữ và chuẩn công nghệ thông tin.\n"
        )

        result = lightweight_validate_answer_text(
            answer,
            question="giảng viên chính cần điều kiện gì?",
            context=context,
            num_passages=2,
        )

        self.assertIn("**Bằng cấp:**", result)
        self.assertIn("- **Thời gian:**", result)
        self.assertIn("- **Ngoại ngữ/CNTT:**", result)
        self.assertNotIn("Điều 23. Giảng viên chính [1];", result)
        self.assertRegex(result, r"\[\d+\]")

    @unittest.skip("Removed hardcoded domain rewriter in V7 Batch 1 (streaming_orchestrator.py)")
    def test_truong_khoa_answer_keeps_source_scope(self):
        """If source only says 'các khoa giảng viên', don't overstate as individual trưởng khoa."""
        from core.text_processing import lightweight_validate_answer_text

        result = lightweight_validate_answer_text(
            "Trưởng khoa có nhiệm vụ như sau: quản lý hoạt động giảng dạy [1].",
            question="trưởng khoa có nhiệm vụ gì?",
            context="[1] Điều 12\n5. Các khoa giảng viên\nQuản lý hoạt động giảng dạy.",
            num_passages=1,
        )

        self.assertTrue(result.startswith("Theo mục các khoa giảng viên"))
        self.assertNotIn("Trưởng khoa có nhiệm vụ", result)

    @unittest.skip("Removed hardcoded domain rewriter in V7 Batch 1 (streaming_orchestrator.py)")
    def test_truong_khoa_bullets_get_scope_and_missing_citations(self):
        """Bullet answer must keep source scope and cite every factual bullet."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "- Chịu trách nhiệm về nội dung thực tập [1].\n"
            "- Phân công giảng viên hướng dẫn.\n"
            "- Làm dự trù bảo đảm vật chất huấn luyện.",
            question="trưởng khoa có nhiệm vụ gì?",
            context=(
                "[1] Điều 20\n5. Các khoa giảng viên\n"
                "Chịu trách nhiệm về nội dung thực tập. "
                "Phân công giảng viên hướng dẫn. "
                "Làm dự trù bảo đảm vật chất huấn luyện."
            ),
            num_passages=1,
        )

        self.assertTrue(result.startswith("Theo mục các khoa giảng viên"))
        self.assertIn("corrected_truong_khoa_scope", actions)
        self.assertIn("added_line_level_citations", actions)
        self.assertRegex(result, r"Phân công giảng viên hướng dẫn\. \[1\]")
        self.assertRegex(result, r"Làm dự trù bảo đảm vật chất huấn luyện\. \[1\]")

    @unittest.skip("Removed hardcoded domain rewriter in V7 Batch 1 (streaming_orchestrator.py)")
    def test_truong_khoa_bullets_remove_personal_overstatement(self):
        """Source says 'các khoa giảng viên', so bullets should not overstate individual trưởng khoa."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "- Trưởng khoa có nhiệm vụ chịu trách nhiệm về nội dung thực tập [1].\n"
            "- Trưởng khoa phân công giảng viên hướng dẫn [1].",
            question="trưởng khoa có nhiệm vụ gì?",
            context="[1] Điều 20\n5. Các khoa giảng viên\nChịu trách nhiệm. Phân công.",
            num_passages=1,
        )

        self.assertIn("removed_truong_khoa_personal_overstatement", actions)
        self.assertIn("Theo mục các khoa giảng viên", result)
        self.assertIn("- Chịu trách nhiệm", result)
        self.assertIn("- Phân công giảng viên", result)
        self.assertNotIn("Trưởng khoa có nhiệm vụ", result)

    @unittest.skip("Removed hardcoded domain rewriter in V7 Batch 1 (streaming_orchestrator.py)")
    def test_exam_eligibility_missing_facts_rewritten_from_context(self):
        """Eligibility answer must include 80%, kiểm tra, and quá trình facts."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "- Học viên tham gia học tập trên lớp dưới 80% thì không đủ điều kiện dự thi [1].",
            question="khi nào không đủ điều kiện dự thi kết thúc học phần?",
            context=(
                "[1] Điều 9\n"
                "a) Tham gia học tập trên lớp từ 80% trở lên; dự đủ số lần kiểm tra "
                "thường xuyên, kiểm tra định kì và điểm trung bình đánh giá quá trình "
                "đạt từ 5,0 điểm trở lên."
            ),
            num_passages=1,
        )

        self.assertIn("rewrote_exam_eligibility_from_context", actions)
        self.assertIn("dưới 80%", result)
        self.assertIn("Không dự đủ số lần kiểm tra", result)
        self.assertIn("Điểm trung bình đánh giá quá trình dưới 5,0", result)

    @unittest.skip("Removed hardcoded domain rewriter in V7 Batch 1 (streaming_orchestrator.py)")
    def test_retake_missing_second_condition_rewritten_from_context(self):
        """Retake answer must include both Điều 9 score conditions."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "- Khi học viên đã dự thi kết thúc học phần nhưng điểm đánh giá "
            "học phần dưới 5,0 điểm, họ phải thi lại. [1]",
            question="khi nào bị thi lại?",
            context=(
                "[1] Điều 9\n"
                "Sau khi học xong mỗi học phần học viên được quyền dự thi hai lần, "
                "lần thứ nhất là kì thi chính kết thúc môn, lần thứ hai là thi lại. "
                "Học viên phải thi lại nếu đã dự thi kết thúc học phần nhưng điểm "
                "đánh giá học phần dưới 5,0 điểm, hoặc có điểm đánh giá học phần "
                "từ 5,0 điểm trở lên, nhưng điểm thi kết thúc học phần dưới 5,0 điểm."
            ),
            num_passages=1,
        )

        self.assertIn("rewrote_retake_answer_from_context", actions)
        self.assertIn("điểm đánh giá học phần dưới 5,0", result)
        self.assertIn("điểm thi kết thúc học phần dưới 5,0", result)
        self.assertEqual(result.count("\n- "), 1)

    @unittest.skip("Removed hardcoded domain rewriter in V7 Batch 1 (streaming_orchestrator.py)")
    def test_starter_lecturer_time_alternative_uses_source_wording(self):
        """Do not keep vague 'bản chất tương đương' in starter lecturer answers."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "- Thời gian công tác: Có thời gian làm công tác giảng dạy "
            "tối thiểu 01 năm hoặc có bản chất tương đương [1].",
            question="giảng viên ngạch khởi đầu cần điều kiện gì?",
            context=(
                "[1] Điều 19\n"
                "Có thời gian làm công tác giảng dạy tối thiểu 01 năm tính đến "
                "thời điểm đăng ký hồ sơ xét duyệt chức danh Giảng viên, đang "
                "làm công tác giảng dạy đào tạo đại học, sau đại học tại học viện "
                "hoặc có bằng thạc sĩ trở lên."
            ),
            num_passages=1,
        )

        self.assertIn("fixed_starter_lecturer_time_alternative", actions)
        self.assertIn("hoặc có bằng thạc sĩ trở lên", result)
        self.assertNotIn("bản chất tương đương", result)

    @unittest.skip("Removed hardcoded domain rewriter in V7 Batch 1 (streaming_orchestrator.py)")
    def test_starter_lecturer_answer_rewritten_when_core_conditions_missing(self):
        """Starter lecturer answer must keep CNTT, pedagogy certificate, and thạc sĩ alternative."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "**TRƯỜNG SQ/ĐH**\n"
            "- Bằng cấp: Có bằng tốt nghiệp đại học trở lên [1].\n"
            "- Thời gian công tác: Có 01 năm giảng dạy [1].\n"
            "- Trình độ ngoại ngữ: Bậc 2 [1].\n\n"
            "**HV CHUYÊN NGÀNH**\n"
            "- Thời gian công tác: Có 01 năm hoặc có bản chất giáo dục [3].\n\n"
            "**TRƯỜNG CĐ**\n"
            "- Trình độ ngoại ngữ: Bậc 1 [2].",
            question="giảng viên ngạch khởi đầu cần điều kiện gì?",
            context=(
                "[1] Điều 22. Giảng viên trường sĩ quan, trường đại học\n"
                "=== TRƯỜNG SQ/ĐH ===\n"
                "Có chứng chỉ bồi dưỡng nghiệp vụ sư phạm cho giảng viên. "
                "Có thời gian làm công tác giảng dạy tối thiểu 01 năm hoặc có bằng thạc sĩ trở lên. "
                "Có trình độ công nghệ thông tin đạt chuẩn kỹ năng sử dụng công nghệ thông tin cơ bản.\n"
                "[2] Điều 25. Giảng viên trường cao đẳng\n"
                "=== TRƯỜNG CĐ ===\n"
                "Có chứng chỉ bồi dưỡng nghiệp vụ sư phạm cho giảng viên. "
                "Có thời gian làm công tác giảng dạy tối thiểu 01 năm hoặc có bằng thạc sĩ trở lên. "
                "Có trình độ công nghệ thông tin đạt chuẩn kỹ năng sử dụng công nghệ thông tin cơ bản.\n"
                "[3] Điều 19. Giảng viên học viện chuyên ngành\n"
                "=== HV CHUYÊN NGÀNH ===\n"
                "Có chứng chỉ bồi dưỡng nghiệp vụ sư phạm cho giảng viên. "
                "Có thời gian làm công tác giảng dạy tối thiểu 01 năm hoặc có bằng thạc sĩ trở lên. "
                "Có trình độ công nghệ thông tin đạt chuẩn kỹ năng sử dụng công nghệ thông tin cơ bản."
            ),
            num_passages=3,
        )

        self.assertIn("rewrote_starter_lecturer_from_context", actions)
        self.assertEqual(result.count("Trình độ công nghệ thông tin"), 3)
        self.assertIn("chứng chỉ bồi dưỡng nghiệp vụ sư phạm", result)
        self.assertIn("hoặc có bằng thạc sĩ trở lên", result)
        self.assertNotIn("bản chất", result)

    def test_grouped_institution_answer_gets_matching_citations(self):
        """Missing citations under institution headings should use that group's source."""
        from core.text_processing import normalize_streaming_answer_text

        answer = (
            "- **TRƯỜNG SQ/ĐH**\n"
            "- Bằng cấp: Có bằng thạc sĩ.\n"
            "- **HV CHUYÊN NGÀNH**\n"
            "- Bằng cấp: Có bằng thạc sĩ."
        )
        context = (
            "[1] Điều 20\n=== HV CHUYÊN NGÀNH ===\nCó bằng thạc sĩ.\n"
            "[2] Điều 23\n=== TRƯỜNG SQ/ĐH ===\nCó bằng thạc sĩ."
        )

        result, actions = normalize_streaming_answer_text(
            answer,
            question="giảng viên chính cần điều kiện gì?",
            context=context,
            num_passages=2,
        )

        self.assertIn("added_line_level_citations", actions)
        self.assertRegex(result, r"TRƯỜNG SQ/ĐH\*\*\n- Bằng cấp: Có bằng thạc sĩ\. \[2\]")
        self.assertRegex(result, r"HV CHUYÊN NGÀNH\*\*\n- Bằng cấp: Có bằng thạc sĩ\. \[1\]")

    def test_not_found_answer_does_not_get_synthetic_citation(self):
        """Low-confidence not-found answers must stay uncited when no passages exist."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "Không tìm thấy thông tin này trong tài liệu hiện có. "
            "Vui lòng kiểm tra lại Knowledge Base đang chọn.",
            question="khi nào bị thi lại?",
            context="",
            num_passages=0,
        )

        self.assertNotIn("[1]", result)
        self.assertNotIn("added_line_level_citations", actions)

    def test_placeholder_citations_are_normalized(self):
        """Qwen placeholder citations must not survive final normalization."""
        from core.text_processing import normalize_streaming_answer_text

        result, actions = normalize_streaming_answer_text(
            "- Có bằng trung cấp CNTT.\n[n][1]\n- Có ngoại ngữ bậc 3 [n1].\nn [1]",
            question="điều kiện là gì?",
            context="[1] Điều 7\nCó bằng trung cấp CNTT. Có ngoại ngữ bậc 3.",
            num_passages=1,
        )

        self.assertIn("normalized_placeholder_citations", actions)
        self.assertNotRegex(result, r"\[(?:n|N)\d*\]")
        self.assertNotRegex(result, r"(?m)^\s*n\s*\[\d+\]\s*$")
        self.assertIn("[1]", result)

    @unittest.skip("Removed hardcoded domain rewriter in V7 Batch 1 (streaming_orchestrator.py)")
    def test_streaming_change_actions_separate_cleaning_from_final_normalization(self):
        """Think stripping happens in clean_response_text; scope correction is final normalization."""
        from core.text_processing import clean_response_text, normalize_streaming_answer_text

        raw = "<think>draft</think>Trưởng khoa có nhiệm vụ như sau: quản lý thực tập [1]."
        cleaned = clean_response_text(raw, question="trưởng khoa có nhiệm vụ gì?", ctx_articles=["Điều 20"])
        final, actions = normalize_streaming_answer_text(
            cleaned,
            question="trưởng khoa có nhiệm vụ gì?",
            context="[1] Điều 20\n5. Các khoa giảng viên\nQuản lý thực tập.",
            num_passages=1,
        )

        self.assertNotEqual(raw.strip(), cleaned.strip())
        self.assertNotEqual(cleaned.strip(), final.strip())
        self.assertIn("corrected_truong_khoa_scope", actions)

    def test_giang_vien_task_keeps_exam_list_duty(self):
        """A real giảng viên duty can mention học viên/dự thi and must be kept."""
        from core.text_processing import lightweight_validate_answer_text

        answer = (
            "- Lập danh sách học viên không được dự thi kết thúc học phần "
            "do mình giảng dạy để thủ trưởng khoa phê duyệt [1].\n"
            "- Những học viên thi lần hai phải nộp lệ phí [1]."
        )
        result = lightweight_validate_answer_text(
            answer,
            question="giảng viên có nhiệm vụ gì?",
            context="[1] Điều 49\n1. Giảng viên\nLập danh sách học viên không được dự thi.",
            num_passages=1,
        )

        self.assertIn("Lập danh sách học viên không được dự thi", result)
        self.assertNotIn("nộp lệ phí", result)


class TestLowConfidenceGuard(unittest.TestCase):
    """Very weak retrieval should not be sent to LLM for hallucinated answers."""

    def test_very_low_confidence_context_is_blocked(self):
        from routes.ask import _is_very_low_confidence_context

        ctx_items = [
            {"text": "Điều 100. Hiệu lực thi hành", "rerank_score": 0.001, "low_confidence": True},
            {"text": "Điều 101. Trách nhiệm thi hành", "rerank_score": 0.0002, "low_confidence": True},
        ]

        self.assertTrue(_is_very_low_confidence_context(ctx_items))

    def test_low_confidence_but_useful_context_is_not_blocked(self):
        from routes.ask import _is_very_low_confidence_context

        ctx_items = [
            {"text": "Điều 9. Thi kết thúc học phần", "rerank_score": 0.20, "low_confidence": True}
        ]

        self.assertFalse(_is_very_low_confidence_context(ctx_items))


class TestKhoiDauRankDetection(unittest.TestCase):
    """Fix E: 'khởi đầu' rank should be detected in filter_context_by_query_intent."""

    def test_detects_khoi_dau_rank(self):
        """Query with 'khởi đầu' should filter out 'chính' and 'cao cấp' passages."""
        from core.context import filter_context_by_query_intent

        query = "giảng viên ngạch khởi đầu cần điều kiện gì?"
        ctx_items = [
            {
                "text": "Điều 25. Giảng viên trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 25. Giảng viên trường cao đẳng"},
                "rerank_score": 0.390,
            },
            {
                "text": "Điều 26. Giảng viên chính trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 26. Giảng viên chính trường cao đẳng"},
                "rerank_score": 0.704,
            },
            {
                "text": "Điều 27. Giảng viên cao cấp trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 27. Giảng viên cao cấp trường cao đẳng"},
                "rerank_score": 0.514,
            },
        ]

        filtered, warnings = filter_context_by_query_intent(query, ctx_items)

        # Should keep Điều 25 (khởi đầu), filter out Điều 26 (chính) and 27 (cao cấp)
        articles = [item["meta"]["article"] for item in filtered]
        self.assertTrue(
            any("Điều 25" in a for a in articles),
            f"Should keep Điều 25 (khởi đầu). Got: {articles}"
        )
        # Điều 26 (chính) should be filtered
        self.assertFalse(
            any("chính" in a.lower() for a in articles),
            f"Should filter 'chính'. Got: {articles}"
        )

    def test_khoi_dau_with_typo(self):
        """Query with 'khời đầu' (typo) should also work."""
        from core.context import filter_context_by_query_intent

        query = "giảng viên ngạch khời đầu cần điều kiện gì?"
        ctx_items = [
            {
                "text": "Điều 25. Giảng viên trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 25. Giảng viên trường cao đẳng"},
                "rerank_score": 0.390,
            },
            {
                "text": "Điều 26. Giảng viên chính trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 26. Giảng viên chính trường cao đẳng"},
                "rerank_score": 0.704,
            },
        ]

        filtered, _ = filter_context_by_query_intent(query, ctx_items)
        articles = [item["meta"]["article"] for item in filtered]
        self.assertTrue(any("Điều 25" in a for a in articles))


class TestLiveRegressionSemanticChecks(unittest.TestCase):
    """The live regression script must catch semantic omissions, not just formatting."""

    def test_retake_semantic_failure_detects_missing_second_condition(self):
        from scripts.run_live_10_query_regression import analyze_result

        analysis = analyze_result(
            {
                "question": "khi nào bị thi lại?",
                "answer": (
                    "- Khi học viên đã dự thi kết thúc học phần nhưng điểm "
                    "đánh giá học phần dưới 5,0 điểm, họ phải thi lại. [1]"
                ),
                "citations": [{"citation_number": 1}],
            }
        )

        self.assertIn(
            "missing_retake_exam_score_condition",
            analysis["quality_failures"],
        )

    def test_semantic_failure_detects_vague_equivalent_hallucination(self):
        from scripts.run_live_10_query_regression import analyze_result

        analysis = analyze_result(
            {
                "question": "giảng viên ngạch khởi đầu cần điều kiện gì?",
                "answer": "- Thời gian công tác hoặc có bản chất giáo dục [1].",
                "citations": [{"citation_number": 1}],
            }
        )

        self.assertIn(
            "hallucinated_equivalent_phrase",
            analysis["quality_failures"],
        )

    def test_semantic_failure_detects_missing_starter_core_conditions(self):
        from scripts.run_live_10_query_regression import analyze_result

        analysis = analyze_result(
            {
                "question": "giảng viên ngạch khởi đầu cần điều kiện gì?",
                "answer": (
                    "**TRƯỜNG SQ/ĐH**\n- Bằng cấp [1].\n"
                    "**TRƯỜNG CĐ**\n- Bằng cấp [2].\n"
                    "**HV CHUYÊN NGÀNH**\n- Bằng cấp [3]."
                ),
                "citations": [{"citation_number": 1}, {"citation_number": 2}, {"citation_number": 3}],
            }
        )

        self.assertIn(
            "missing_starter_lecturer_it_conditions",
            analysis["quality_failures"],
        )
        self.assertIn(
            "missing_starter_lecturer_pedagogy_certificate",
            analysis["quality_failures"],
        )


if __name__ == "__main__":
    unittest.main()
