# Phase 02: Tinh chỉnh Prompt cho Qwen3 (Anti-Hallucination & Formatting)

## Overview
Cập nhật `system_prompt_qwen3.txt` (và `system_prompt_vi_v6.txt` nếu cần) để bổ sung các quy tắc bắt buộc nhằm ngăn chặn LLM khỏi hai lỗi lớn. Do Qwen3-1.7B là mô hình nhỏ, ta sẽ sử dụng Positive Constraints (yêu cầu định dạng rõ ràng) thay vì Negative Constraints (cấm đoán) để đạt hiệu quả tốt nhất.

## Requirements
- Bổ sung lệnh Định dạng Đầu ra (Output Formatting): Nếu có nhiều đối tượng, dùng gạch đầu dòng liệt kê từng đối tượng.
- Bổ sung lệnh Chống Ảo giác tích cực: Yêu cầu trích xuất đúng phần "định nghĩa điều kiện", phân biệt rõ với phần xử lý vi phạm.

## Related Code Files
- `[MODIFY] system_prompt_qwen3.txt`
- `[MODIFY] system_prompt_vi_v6.txt` (nếu cần đồng bộ)

## Implementation Steps
1. Mở `system_prompt_qwen3.txt`.
2. Định vị khối NGUYÊN TẮC.
3. Bổ sung các quy tắc (ví dụ rule 9, 10):
   - "9. Nếu tài liệu cung cấp quy định khác nhau cho nhiều đối tượng (ví dụ: cao đẳng, học viện...), HÃY DÙNG gạch đầu dòng liệt kê ĐẦY ĐỦ từng đối tượng."
   - "10. Khi được hỏi về điều kiện, CHỈ trích xuất các câu văn định nghĩa điều kiện (ví dụ: 'phải có', 'đạt từ'). PHÂN BIỆT RÕ và KHÔNG nhầm lẫn với phần hình thức xử lý/hậu quả (ví dụ: 'phải học lại', 'nhận điểm 0')."
4. Kiểm tra lại độ dài của prompt để đảm bảo không làm quá tải Context.

## Todo List
- [ ] Cập nhật `system_prompt_qwen3.txt`.
- [ ] Đồng bộ logic sang prompt mặc định nếu cần.
