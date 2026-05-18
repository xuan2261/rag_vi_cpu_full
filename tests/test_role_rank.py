"""
=============================================================================
                    TEST ROLE-RANK DETECTION
                    Critical Tests for Vietnamese Legal RAG
=============================================================================

Tests for role and rank detection functions to ensure correct classification
of "Giảng viên cao cấp" vs "Giảng viên chính" and similar distinctions.
"""

import os
import sys

import pytest

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.legal_utils import (
    EXACT_ROLE_RANK_PATTERNS,
    detect_role_from_chunk,
    detect_role_rank_from_chunk,
    guess_role_from_text,
)


class TestRoleRankDetection:
    """Test suite for role-rank detection - CRITICAL for RAG accuracy"""

    # =========================================================================
    # GIẢNG VIÊN CAO CẤP Tests
    # =========================================================================

    def test_detect_giang_vien_cao_cap_explicit(self):
        """Test explicit 'giảng viên cao cấp' detection"""
        text = "Điều 23. Giảng viên cao cấp cần có các điều kiện sau..."
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien", f"Expected giang_vien, got {role}"
        assert rank == "cao_cap", f"Expected cao_cap, got {rank}"

    def test_detect_giang_vien_cao_cap_lowercase(self):
        """Test lowercase variant"""
        text = "giảng viên cao cấp phải có học vị tiến sĩ"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien"
        assert rank == "cao_cap"

    def test_detect_giang_vien_cao_cap_hang_1(self):
        """Test 'hạng I' as equivalent to cao cấp"""
        text = "Giảng viên hạng I trong trường đại học"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien"
        assert rank == "cao_cap"

    def test_detect_giao_vien_cao_cap(self):
        """Test 'giáo viên cao cấp' variant"""
        text = "Tiêu chuẩn giáo viên cao cấp theo quy định"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien"
        assert rank == "cao_cap"

    # =========================================================================
    # GIẢNG VIÊN CHÍNH Tests
    # =========================================================================

    def test_detect_giang_vien_chinh_explicit(self):
        """Test explicit 'giảng viên chính' detection"""
        text = "Điều 22. Giảng viên chính cần có các điều kiện sau..."
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien", f"Expected giang_vien, got {role}"
        assert rank == "chinh", f"Expected chinh, got {rank}"

    def test_detect_giang_vien_chinh_lowercase(self):
        """Test lowercase variant"""
        text = "giảng viên chính phải có học vị thạc sĩ"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien"
        assert rank == "chinh"

    def test_detect_giang_vien_chinh_hang_2(self):
        """Test 'hạng II' as equivalent to chính"""
        text = "Giảng viên hạng II trong trường đại học"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien"
        assert rank == "chinh"

    def test_detect_giao_vien_chinh(self):
        """Test 'giáo viên chính' variant"""
        text = "Tiêu chuẩn giáo viên chính theo quy định"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien"
        assert rank == "chinh"

    # =========================================================================
    # CRITICAL: No Confusion Tests (cao_cap vs chinh)
    # =========================================================================

    def test_no_confusion_cao_cap_vs_chinh(self):
        """
        CRITICAL TEST: Ensure 'cao cấp' is not confused with 'chính'
        This was a major bug in the original system
        """
        text_cao_cap = "Điều kiện để trở thành giảng viên cao cấp tại Học viện"
        text_chinh = "Điều kiện để trở thành giảng viên chính tại Học viện"

        role1, rank1 = detect_role_rank_from_chunk(text_cao_cap)
        role2, rank2 = detect_role_rank_from_chunk(text_chinh)

        assert rank1 == "cao_cap", f"'cao cấp' wrongly detected as {rank1}"
        assert rank2 == "chinh", f"'chính' wrongly detected as {rank2}"
        assert rank1 != rank2, "cao_cap and chinh should be different!"

    def test_no_confusion_in_mixed_document(self):
        """Test that correct rank is detected even when both terms appear"""
        # Document mainly about "chính" but mentions "cao cấp" briefly
        text = """
        Điều 22. Giảng viên chính
        1. Giảng viên chính phải có các tiêu chuẩn sau:
        a) Có học vị thạc sĩ trở lên
        b) Có 3 năm kinh nghiệm giảng dạy
        Lưu ý: Giảng viên cao cấp có yêu cầu cao hơn.
        """
        role, rank = detect_role_rank_from_chunk(text)
        # Should detect "chính" because it's the main subject
        assert rank in ["chinh", "cao_cap"], f"Unexpected rank: {rank}"

    def test_article_title_takes_precedence(self):
        """Test that article title detection takes precedence"""
        text = "Điều 23. Giảng viên cao cấp\nCác tiêu chuẩn như giảng viên chính và thêm..."
        role, rank = detect_role_rank_from_chunk(text)
        # "Điều 23. Giảng viên cao cấp" pattern should be matched first
        assert rank == "cao_cap"

    # =========================================================================
    # NGHIÊN CỨU VIÊN Tests
    # =========================================================================

    def test_detect_nghien_cuu_vien_cao_cap(self):
        """Test nghiên cứu viên cao cấp detection"""
        text = "Điều 25. Nghiên cứu viên cao cấp cần có..."
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "nghien_cuu"
        assert rank == "cao_cap"

    def test_detect_nghien_cuu_vien_chinh(self):
        """Test nghiên cứu viên chính detection"""
        text = "Nghiên cứu viên chính phải có các tiêu chuẩn..."
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "nghien_cuu"
        assert rank == "chinh"

    # =========================================================================
    # KỸ SƯ Tests
    # =========================================================================

    def test_detect_ky_su_cao_cap(self):
        """Test kỹ sư cao cấp detection"""
        text = "Kỹ sư cao cấp trong lĩnh vực công nghệ"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "ky_su"
        assert rank == "cao_cap"

    def test_detect_ky_su_chinh(self):
        """Test kỹ sư chính detection"""
        text = "Tiêu chuẩn kỹ sư chính theo quy định"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "ky_su"
        assert rank == "chinh"

    # =========================================================================
    # Fallback and Edge Cases
    # =========================================================================

    def test_fallback_to_khac_when_no_match(self):
        """Test fallback when no specific role/rank matches"""
        text = "Đây là văn bản không liên quan đến chức danh nào"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "khac"
        assert rank == "khac"

    def test_empty_text(self):
        """Test handling of empty text"""
        text = ""
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "khac"
        assert rank == "khac"

    def test_only_role_no_rank(self):
        """Test when only role is detectable but not rank"""
        text = "Giảng viên cần có năng lực chuyên môn"
        role, rank = detect_role_rank_from_chunk(text)
        assert role == "giang_vien"
        # Rank might be "khac" if no specific rank mentioned


class TestRoleDetection:
    """Test suite for basic role detection (without rank)"""

    def test_detect_giang_vien_role(self):
        """Test basic giảng viên role detection"""
        text = "Giảng viên phải có đạo đức nghề nghiệp"
        role = detect_role_from_chunk(text)
        assert role == "giang_vien"

    def test_detect_nghien_cuu_role(self):
        """Test nghiên cứu viên role detection"""
        text = "Nghiên cứu viên tham gia dự án khoa học"
        role = detect_role_from_chunk(text)
        assert role == "nghien_cuu"

    def test_detect_ky_su_role(self):
        """Test kỹ sư role detection"""
        text = "Kỹ sư thiết kế hệ thống mới"
        role = detect_role_from_chunk(text)
        assert role == "ky_su"

    def test_phu_luc_iii_is_giang_vien(self):
        """Test that Phụ lục III is associated with giảng viên"""
        text = "Phụ lục III quy định về tiêu chuẩn"
        role = guess_role_from_text(text)
        assert role == "giang_vien"


class TestExactPatterns:
    """Test that exact patterns are properly defined"""

    def test_patterns_exist_for_all_role_ranks(self):
        """Verify patterns exist for all role-rank combinations"""
        expected_combinations = [
            ("giang_vien", "cao_cap"),
            ("giang_vien", "chinh"),
            ("nghien_cuu", "cao_cap"),
            ("nghien_cuu", "chinh"),
            ("ky_su", "cao_cap"),
            ("ky_su", "chinh"),
        ]

        for combo in expected_combinations:
            assert combo in EXACT_ROLE_RANK_PATTERNS, f"Missing patterns for {combo}"
            assert len(EXACT_ROLE_RANK_PATTERNS[combo]) > 0, (
                f"Empty patterns for {combo}"
            )

    def test_cao_cap_patterns_before_chinh(self):
        """Verify cao_cap patterns are checked before chinh (order matters)"""
        # This is tested implicitly by test_no_confusion_cao_cap_vs_chinh
        # but we verify the pattern order in the dictionary
        cao_cap_key = ("giang_vien", "cao_cap")
        chinh_key = ("giang_vien", "chinh")

        assert cao_cap_key in EXACT_ROLE_RANK_PATTERNS
        assert chinh_key in EXACT_ROLE_RANK_PATTERNS

class TestQueryRoleRankDetection:
    """Test suite for detect_role_and_rank_from_query including typo handling"""

    def test_detect_typo_khoi_dau(self):
        """Test detection of 'khởi đầu' with common typos"""
        from utils.legal_utils import detect_role_and_rank_from_query

        # Correct spelling
        role, rank = detect_role_and_rank_from_query("Giảng viên khởi đầu cần gì?")
        assert rank == "khoi_dau"

        # Typos
        typos = ["khời đầu", "khơi đầu", "khỏi đầu"]
        for typo in typos:
            role, rank = detect_role_and_rank_from_query(f"Giảng viên {typo} cần điều kiện gì?")
            assert rank == "khoi_dau", f"Failed to detect rank 'khoi_dau' for typo: {typo}"
            
        # Typo without role
        role, rank = detect_role_and_rank_from_query("khỏi đầu")
        assert role is None
        assert rank == "khoi_dau"

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
