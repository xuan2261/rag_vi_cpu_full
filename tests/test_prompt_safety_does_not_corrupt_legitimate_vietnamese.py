from __future__ import annotations

import pytest
from core.prompt_safety import escape_user_query

VIETNAMESE_PHRASES = [
    "Điều kiện thi học phần là gì?",
    "Làm sao để đăng ký ký túc xá?",
    "Học phí kỳ này bao nhiêu tiền vậy ạ?",
    "Tôi muốn hỏi về thủ tục rút hồ sơ học tập.",
    "Lịch thi học kỳ phụ của trường được công bố ở đâu?",
    "Cần chuẩn bị giấy tờ gì khi đi nhập học?",
    "Điểm chuẩn ngành Công nghệ thông tin năm ngoái là bao nhiêu?",
    "Học bổng khuyến khích học tập được tính thế nào?",
    "Quy trình xin phúc khảo điểm thi kết thúc học phần.",
    "Tôi có thể đăng ký học cải thiện điểm không?",
    "Thời gian nộp học phí muộn nhất là khi nào?",
    "Sinh viên năm nhất có bắt buộc học quân sự không?",
    "Làm thế nào để liên hệ với cố vấn học tập?",
    "Các câu lạc bộ của trường đang tuyển thành viên mới à?",
    "Tôi bị mất thẻ sinh viên thì phải làm sao để làm lại?",
    "Lịch nghỉ Tết Nguyên Đán năm nay kéo dài bao lâu?",
    "Em muốn đăng ký lớp học phần bị trùng lịch thì phải làm thế nào?",
    "Có được bảo lưu kết quả học tập không và thời hạn là bao lâu?",
    "Cách tính điểm trung bình tích lũy hệ 4.",
    "Thư viện trường mở cửa đến mấy giờ vào cuối tuần?"
]

def test_vietnamese_phrases_survive_uncorrupted():
    for phrase in VIETNAMESE_PHRASES:
        out = escape_user_query(phrase)
        assert len(out) > 0
        # Vietnamese words and structures should be preserved, no massive corruption
        words = phrase.split()
        for w in words[:2]:  # Test that the first few words are still in the cleaned query
            # Strip potential control chars or newlines from comparison
            clean_w = w.strip().replace("\r", "").replace("\n", "")
            if clean_w:
                assert clean_w in out
