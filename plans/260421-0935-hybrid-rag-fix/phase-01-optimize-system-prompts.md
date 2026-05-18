---
phase: 1
title: "Tối ưu hóa System Prompts"
status: pending
priority: P1
effort: "1h"
dependencies: []
---

# Phase 1: Tối ưu hóa System Prompts

## Overview
Sửa đổi các system prompts để làm mềm yêu cầu liệt kê đối tượng. Cho phép gộp chung các quy định giống nhau để giảm thiểu redundancy, nhưng vẫn giữ nguyên tính nghiêm ngặt về phân biệt luật lệ khi có khác biệt.

## Requirements
- Functional: LLM 1.7B phải gộp chung được các đối tượng có tiêu chuẩn giống nhau. LLM phải sử dụng dấu xuống dòng trước mỗi mục liệt kê.
- Non-functional: Giữ nguyên độ dài < 250 từ cho tóm tắt.

## Related Code Files
- Modify: `d:\NCKH_2025\rag_vi_cpu_full\system_prompt_qwen3.txt`
- Modify: `d:\NCKH_2025\rag_vi_cpu_full\system_prompt_vi_v6.txt`

## Implementation Steps
1. Mở file `system_prompt_qwen3.txt`. Tìm chỉ thị bắt buộc tách riêng đối tượng.
2. Sửa lại thành: "Nếu các đối tượng có tiêu chuẩn GIỐNG HỆT NHAU, HÃY GỘP CHUNG (VD: Đối với Trường ĐH và CĐ:...). Nếu khác nhau, BẮT BUỘC tách riêng."
3. Thêm chỉ thị về định dạng Markdown: "TUYỆT ĐỐI XUỐNG DÒNG trước mỗi dấu gạch ngang (-). Không viết liền các mục liệt kê trên cùng một dòng."
4. Áp dụng các thay đổi tương tự cho `system_prompt_vi_v6.txt`.

## Success Criteria
- [ ] Prompt được cập nhật đầy đủ các quy tắc gộp chung và xuống dòng.
- [ ] Truy vấn thử nghiệm qua API trả về câu trả lời ngắn gọn, không lặp lại "a) Bằng cấp, b) Thời gian..." cho 3 đối tượng giống nhau.

## Risk Assessment
Rủi ro: LLM Qwen3 1.7B có thể lờ đi prompt do giới hạn tham số.
Mitigation: Thử nghiệm kỹ lưỡng trong Phase 3, nếu LLM lờ đi thì dùng quy tắc định dạng nhấn mạnh (viết hoa toàn bộ).
