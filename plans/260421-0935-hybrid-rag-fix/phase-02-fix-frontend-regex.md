---
phase: 2
title: "Khắc phục lỗi Regex Frontend"
status: pending
priority: P1
effort: "1h"
dependencies: [1]
---

# Phase 2: Khắc phục lỗi Regex Frontend

## Overview
Làm sạch và tối ưu hóa hàm `formatAssistantAnswer` trong tệp `static/index.html` để không còn bẻ gãy các câu văn có dấu gạch ngang hợp lệ (như "Học viện - Đại học") hoặc các số đếm pháp lý (như "Khoản 1. Điều 2").

## Requirements
- Functional: Giao diện web hiển thị markdown đúng chuẩn mà không bị chia cắt câu vô lý.
- Non-functional: Code Javascript sạch, regex tối ưu.

## Related Code Files
- Modify: `d:\NCKH_2025\rag_vi_cpu_full\static\index.html`

## Implementation Steps
1. Tìm đến hàm `formatAssistantAnswer(content, citations = null)` trong `static/index.html`.
2. Xóa bỏ dòng regex phá hoại: `processedContent = processedContent.replace(/(\d+\.)\s/g, "\n$1 ");`
3. Cập nhật regex gạch ngang. Thay vì `/([^\n])\s+-\s/g`, đổi thành `/([:;])\s+-\s/g` (chỉ bẻ dòng thành danh sách nếu trước dấu gạch ngang là dấu hai chấm hoặc chấm phẩy).
4. Kiểm tra các regex liên quan đến fix bullet list (như `;\s*-\s` -> `.\n- `) và đảm bảo chúng an toàn.
5. Giữ nguyên cấu hình `marked.js` và DOMPurify.

## Success Criteria
- [ ] Regex được cập nhật thành công.
- [ ] File HTML được tải lại không còn lỗi bẻ câu "Khoản 1. Điều 2" thành dòng mới.
- [ ] Các gạch đầu dòng từ LLM vẫn được hiển thị thành thẻ `<li>` thông qua `marked.js`.

## Risk Assessment
Rủi ro: Nếu LLM tiếp tục trả về text không có newline trước gạch đầu dòng, nó sẽ bị render thành paragraph dài.
Mitigation: Đã thêm chỉ thị "TUYỆT ĐỐI XUỐNG DÒNG" ở Phase 1. Kết hợp cả 2 sẽ bù trừ cho nhau.
