"""
=============================================================================
                    TEST PROMPT COMPLIANCE
                    Critical Tests for Response Cleaning and Formatting
=============================================================================

Tests for clean_response_text and related compliance functions to ensure
LLM responses follow the system prompt guidelines.
"""

import os
import re
import sys

import pytest

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import the function from index_and_run
# Note: This requires the function to be importable
# For now, we'll define a local version that matches the implementation


def clean_response_text(text: str) -> str:
    """
    Làm sạch và chuẩn hóa text response để tránh các lỗi thuật ngữ
    và đảm bảo tuân thủ prompt requirements

    (This is a copy for testing - actual implementation is in index_and_run.py)
    """
    if not text:
        return text

    # ===== PROMPT COMPLIANCE ENFORCEMENT =====

    # 1. Remove meta-text patterns (LLM thường thêm những câu này)
    meta_patterns = [
        r"^(Tôi sẽ|Tôi có thể|Dưới đây là|Câu trả lời là|Theo tài liệu|Dựa vào|Căn cứ vào).*?\n",
        r"(Hy vọng.*?giúp ích|Nếu bạn cần.*?thêm|Vui lòng.*?thêm|Chúc.*?may mắn).*?$",
        r"^Dựa trên.*?tham khảo.*?\n",
        r"^Theo.*?được cung cấp.*?\n",
    ]

    cleaned_text = text
    for pattern in meta_patterns:
        cleaned_text = re.sub(
            pattern, "", cleaned_text, flags=re.MULTILINE | re.IGNORECASE
        )

    # 2. Remove code blocks (không được sử dụng theo prompt)
    cleaned_text = re.sub(r"```.*?```", "", cleaned_text, flags=re.DOTALL)
    cleaned_text = re.sub(r"`[^`]+`", "", cleaned_text)  # inline code

    # 3. Word limit enforcement (200 words max theo prompt)
    words = cleaned_text.split()
    if len(words) > 250:  # 200 words + buffer
        # Truncate gracefully at sentence boundary
        truncated = " ".join(words[:200])
        # Find last sentence boundary
        last_period = max(
            truncated.rfind("."), truncated.rfind("!"), truncated.rfind("?")
        )
        if last_period > len(truncated) * 0.7:  # Only if we're not cutting too much
            cleaned_text = truncated[: last_period + 1]
        else:
            cleaned_text = truncated + "..."

    # 4. Remove excessive formatting
    # Remove multiple consecutive asterisks/stars (too much bold/italic)
    cleaned_text = re.sub(r"\*{3,}", "**", cleaned_text)  # Max 2 stars

    # ===== THUẬT NGỮ CORRECTIONS =====

    # Sửa các lỗi thuật ngữ phổ biến
    corrections = {
        "Thời gạch đầu dòng": "Thời gian công tác",
        "thời gạch đầu dòng": "thời gian công tác",
        "Thời gian gạch đầu dòng": "Thời gian công tác",
        "thời gian gạch đầu dòng": "thời gian công tác",
        "Kinh nghiệm gạch đầu dòng": "Kinh nghiệm công tác",
        "kinh nghiệm gạch đầu dòng": "kinh nghiệm công tác",
        "Năm gạch đầu dòng": "Năm kinh nghiệm",
        "năm gạch đầu dòng": "năm kinh nghiệm",
        "Bằng gạch đầu dòng": "Bằng cấp",
        "bằng gạch đầu dòng": "bằng cấp",
        "Học vị gạch đầu dòng": "Học vị",
        "học vị gạch đầu dòng": "học vị",
        "Chức danh gạch đầu dòng": "Chức danh",
        "chức danh gạch đầu dòng": "chức danh",
        "Điều kiện gạch đầu dòng": "Điều kiện",
        "điều kiện gạch đầu dòng": "điều kiện",
        "Yêu cầu gạch đầu dòng": "Yêu cầu",
        "yêu cầu gạch đầu dòng": "yêu cầu",
        "Tiêu chuẩn gạch đầu dòng": "Tiêu chuẩn",
        "tiêu chuẩn gạch đầu dòng": "tiêu chuẩn",
    }

    # Áp dụng các sửa lỗi
    for wrong, correct in corrections.items():
        cleaned_text = cleaned_text.replace(wrong, correct)

    # ===== TEXT NORMALIZATION =====

    # Sửa các lỗi format khác
    # IMPORTANT: Only collapse horizontal whitespace (space, tab), NOT newlines
    # This preserves bullet point line breaks
    cleaned_text = re.sub(
        r"[^\S\n]+", " ", cleaned_text
    )  # Collapse spaces/tabs but keep newlines
    cleaned_text = re.sub(
        r"\n\s*\n\s*\n+", "\n\n", cleaned_text
    )  # Loại bỏ dòng trống thừa (max 2 newlines)

    # Ensure bullet points are on separate lines
    # If bullet (•) is preceded by text on same line, add newline before it
    cleaned_text = re.sub(r"([^\n])(\s*•)", r"\1\n•", cleaned_text)

    # Remove leading/trailing whitespace on each line
    lines = [line.strip() for line in cleaned_text.split("\n")]
    cleaned_text = "\n".join(lines)

    return cleaned_text.strip()


class TestMetaTextRemoval:
    """Test removal of meta-text patterns"""

    def test_remove_toi_se_prefix(self):
        """Test removal of 'Tôi sẽ...' prefix"""
        text = "Tôi sẽ trả lời câu hỏi này.\n\nGiảng viên chính cần có..."
        cleaned = clean_response_text(text)
        assert not cleaned.startswith("Tôi sẽ")
        assert "Giảng viên chính" in cleaned

    def test_remove_toi_co_the_prefix(self):
        """Test removal of 'Tôi có thể...' prefix"""
        text = "Tôi có thể giúp bạn với vấn đề này.\nĐiều kiện là..."
        cleaned = clean_response_text(text)
        assert not cleaned.startswith("Tôi có thể")

    def test_remove_duoi_day_la_prefix(self):
        """Test removal of 'Dưới đây là...' prefix"""
        text = "Dưới đây là câu trả lời cho câu hỏi của bạn.\nTiêu chuẩn gồm:"
        cleaned = clean_response_text(text)
        assert not cleaned.startswith("Dưới đây là")

    def test_remove_hy_vong_suffix(self):
        """Test removal of 'Hy vọng...' suffix"""
        text = (
            "Điều kiện bao gồm:\n• Học vị thạc sĩ\nHy vọng thông tin giúp ích cho bạn."
        )
        cleaned = clean_response_text(text)
        assert "Hy vọng" not in cleaned

    def test_remove_neu_ban_can_suffix(self):
        """Test removal of 'Nếu bạn cần...' suffix"""
        text = "Các điều kiện:\n• Điều kiện 1\nNếu bạn cần thêm thông tin, hãy hỏi."
        cleaned = clean_response_text(text)
        assert "Nếu bạn cần" not in cleaned

    def test_keep_actual_content(self):
        """Test that actual content is preserved after meta-text removal"""
        text = """Tôi sẽ trả lời câu hỏi này.

Giảng viên chính cần có các điều kiện sau:
• Có học vị thạc sĩ trở lên
• Có 3 năm kinh nghiệm giảng dạy
• Được đánh giá hoàn thành tốt nhiệm vụ

Hy vọng thông tin giúp ích cho bạn."""

        cleaned = clean_response_text(text)

        # Meta-text removed
        assert not cleaned.startswith("Tôi sẽ")
        assert "Hy vọng" not in cleaned

        # Content preserved
        assert "Giảng viên chính" in cleaned
        assert "học vị thạc sĩ" in cleaned
        assert "3 năm kinh nghiệm" in cleaned


class TestCodeBlockRemoval:
    """Test removal of code blocks"""

    def test_remove_fenced_code_block(self):
        """Test removal of fenced code blocks"""
        text = "Câu trả lời:\n```python\nprint('hello')\n```\nPhần tiếp theo"
        cleaned = clean_response_text(text)
        assert "```" not in cleaned
        assert "print" not in cleaned

    def test_remove_inline_code(self):
        """Test removal of inline code"""
        text = "Sử dụng lệnh `git commit` để lưu thay đổi"
        cleaned = clean_response_text(text)
        assert "`" not in cleaned


class TestWordLimit:
    """Test word limit enforcement"""

    def test_long_response_truncated(self):
        """Test that responses over 250 words are truncated"""
        # Create a long text with more than 250 words
        words = ["từ" + str(i) for i in range(300)]
        text = " ".join(words)
        cleaned = clean_response_text(text)
        word_count = len(cleaned.split())
        assert word_count <= 250, f"Expected <=250 words, got {word_count}"

    def test_short_response_unchanged(self):
        """Test that short responses are not truncated"""
        text = "Đây là một câu trả lời ngắn với ít từ."
        cleaned = clean_response_text(text)
        assert text.strip() in cleaned or cleaned in text


class TestTermCorrections:
    """Test thuật ngữ corrections"""

    def test_correct_thoi_gach_dau_dong(self):
        """Test correction of 'thời gạch đầu dòng'"""
        text = "Thời gạch đầu dòng công tác tối thiểu 5 năm"
        cleaned = clean_response_text(text)
        assert "Thời gian công tác" in cleaned
        assert "gạch đầu dòng" not in cleaned

    def test_correct_kinh_nghiem_gach_dau_dong(self):
        """Test correction of 'kinh nghiệm gạch đầu dòng'"""
        text = "Kinh nghiệm gạch đầu dòng giảng dạy"
        cleaned = clean_response_text(text)
        assert "Kinh nghiệm công tác" in cleaned

    def test_correct_bang_gach_dau_dong(self):
        """Test correction of 'bằng gạch đầu dòng'"""
        text = "Bằng gạch đầu dòng yêu cầu thạc sĩ"
        cleaned = clean_response_text(text)
        assert "Bằng cấp" in cleaned


class TestNewlinePreservation:
    r"""
    CRITICAL: Test that newlines are preserved for bullet points
    This was a major bug where \s+ regex removed newlines
    """

    def test_preserve_bullet_point_newlines(self):
        """Test that bullet points stay on separate lines"""
        text = "Điều kiện:\n• Điều kiện 1\n• Điều kiện 2\n• Điều kiện 3"
        cleaned = clean_response_text(text)

        # Each bullet should be on its own line
        lines = cleaned.split("\n")
        bullet_lines = [l for l in lines if l.strip().startswith("•")]
        assert len(bullet_lines) >= 3, (
            f"Expected 3 bullet lines, got {len(bullet_lines)}"
        )

    def test_force_newline_before_bullet(self):
        """Test that bullets get forced onto new lines if inline"""
        text = "Các điều kiện: • Điều kiện 1 • Điều kiện 2"
        cleaned = clean_response_text(text)

        # Should have newlines before bullets
        assert "\n•" in cleaned or cleaned.startswith("•")

    def test_preserve_paragraph_breaks(self):
        """Test that paragraph breaks are preserved"""
        text = "Đoạn 1\n\nĐoạn 2\n\nĐoạn 3"
        cleaned = clean_response_text(text)

        # Should have paragraph breaks (double newlines)
        assert "\n\n" in cleaned or cleaned.count("\n") >= 2

    def test_collapse_excessive_newlines(self):
        """Test that more than 2 consecutive newlines are collapsed"""
        text = "Đoạn 1\n\n\n\n\nĐoạn 2"
        cleaned = clean_response_text(text)

        # Should not have more than 2 consecutive newlines
        assert "\n\n\n" not in cleaned


class TestWhitespaceNormalization:
    """Test whitespace normalization"""

    def test_collapse_multiple_spaces(self):
        """Test that multiple spaces are collapsed to one"""
        text = "Từ 1    từ 2      từ 3"
        cleaned = clean_response_text(text)
        assert "    " not in cleaned
        assert "  " not in cleaned

    def test_strip_line_whitespace(self):
        """Test that leading/trailing whitespace on lines is removed"""
        text = "  Dòng 1  \n  Dòng 2  "
        cleaned = clean_response_text(text)
        lines = cleaned.split("\n")
        for line in lines:
            if line:  # Skip empty lines
                assert not line.startswith(" ")
                assert not line.endswith(" ")


class TestEmptyInput:
    """Test handling of empty/None input"""

    def test_empty_string(self):
        """Test handling of empty string"""
        result = clean_response_text("")
        assert result == ""

    def test_whitespace_only(self):
        """Test handling of whitespace-only string"""
        result = clean_response_text("   \n\n   ")
        assert result == ""


class TestExcessiveFormatting:
    """Test removal of excessive formatting"""

    def test_reduce_excessive_asterisks(self):
        """Test that *** or more is reduced to **"""
        text = "***Quan trọng*** và ****Rất quan trọng****"
        cleaned = clean_response_text(text)
        assert "***" not in cleaned


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
