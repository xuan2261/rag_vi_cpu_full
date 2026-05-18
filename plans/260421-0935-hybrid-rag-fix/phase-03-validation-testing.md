---
phase: 3
title: "Kiểm thử và Nghiệm thu"
status: pending
priority: P1
effort: "1h"
dependencies: [1, 2]
---

# Phase 3: Kiểm thử và Nghiệm thu

## Overview
Xác thực lại toàn bộ đường ống RAG từ truy xuất (Retrieval) đến sinh văn bản (Generation) và hiển thị (Rendering) sau khi đã áp dụng Phương án Lai.

## Requirements
- Functional: Chạy lại các câu hỏi gây lỗi trước đó (VD: "giảng viên ngạch khởi đầu cần điều kiện gì?", "trưởng khoa có nhiệm vụ gì?").
- Non-functional: Độ trễ phản hồi không được tăng.

## Implementation Steps
1. Chạy lại script RAG backend (nếu cần restart).
2. Gửi truy vấn thử nghiệm: "giảng viên ngạch khởi đầu cần điều kiện gì?".
3. Đọc log debug (`debug_session_debug_*.json`) để kiểm tra đầu ra thô của LLM, xác nhận LLM đã gộp đối tượng thành công và không còn redundancy.
4. Mở trình duyệt web và xác minh câu trả lời hiển thị chuẩn format list (không bị lắt nhắt từng mục a, b, c thành các dòng rời rạc phi logic).

## Success Criteria
- [ ] Kết quả sinh văn bản ngắn hơn ít nhất 20-30% so với trước đó (giảm redundancy).
- [ ] UI hiển thị mượt mà, cấu trúc Markdown `<ul>`, `<ol>` chuẩn.

## Risk Assessment
Rủi ro: Cache trình duyệt khiến frontend không nhận code mới.
Mitigation: Clean cache/Hard reload trên trình duyệt khi kiểm thử.
