# Phase 03: Kiểm thử Regression & Nghiệm thu E2E

## Overview
Xây dựng hoặc cập nhật các test case để đảm bảo các thay đổi trong Phase 01 và 02 hoạt động đúng. Bổ sung một Regression Test để đảm bảo rằng các tinh chỉnh Prompt (buộc liệt kê nhiều đối tượng) không gây ra hiện tượng "dài dòng bất thường" cho các câu hỏi đơn giản, không mơ hồ.

## Requirements
- Viết test unit cho `detect_role_and_rank_from_query` với các trường hợp gõ sai (khởi, khời, khơi, khỏi).
- Có một bài test E2E để kiểm chứng câu hỏi phức tạp không bị bẫy từ khóa.
- Có một bài test Regression cho một câu hỏi đơn giản để kiểm chứng tính súc tích của Qwen3 vẫn được duy trì.

## Related Code Files
- `[MODIFY] tests/test_legal_utils.py`
- `[MODIFY] tests/test_rag_accuracy.py` (hoặc tạo script kiểm thử thủ công).

## Implementation Steps
1. Mở `tests/test_legal_utils.py` và bổ sung các test cases:
   - `detect_role_and_rank_from_query("giảng viên ngạch khời đầu") == ("giang_vien", "khoi_dau")`
   - `detect_role_and_rank_from_query("khỏi đầu") == (None, "khoi_dau")`
2. Chạy test và đảm bảo Pass 100%.
3. Thực hiện truy vấn thử 1 câu mơ hồ ("giảng viên chính cần điều kiện gì?") -> kỳ vọng có gạch đầu dòng các trường hợp.
4. Thực hiện truy vấn thử 1 câu rõ ràng ("điểm liệt là bao nhiêu?") -> kỳ vọng câu trả lời ngắn gọn, không bị format dư thừa.

## Todo List
- [ ] Cập nhật Test Cases cho lỗi Typo.
- [ ] Chạy Test Suite và kiểm chứng.
- [ ] Test thủ công E2E & Regression cho Prompt.
