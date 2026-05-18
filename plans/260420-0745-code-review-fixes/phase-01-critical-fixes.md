# Phase 01: Critical TTFT & Streaming Fixes

## Context Links
- Code Review Report

## Overview
- **Priority**: Critical
- **Status**: Pending
- **Description**: Giải quyết các nút thắt hiệu năng nghiêm trọng nhất ảnh hưởng trực tiếp tới UX (streaming) và CPU (retry TTFT).

## Requirements
- Streaming endpoint KHÔNG được rò rỉ `<think>...</think>` ra UI.
- Retry logic chỉ dùng tối đa 512 tokens.
- Token estimator dùng công thức // 3 cho sát tiếng Việt.

## Related Code Files
- [MODIFY] `core/response_validator.py`
- [MODIFY] `routes/ask_streaming_handler.py`
- [MODIFY] `core/text_processing.py`

## Implementation Steps
1. Mở `core/response_validator.py` dòng ~365, sửa `max_tokens=config.MAX_TOKENS` thành `max_tokens=min(512, config.MAX_TOKENS)`.
2. Mở `routes/ask_streaming_handler.py` dòng ~110, thiết kế **State Machine** (biến `is_thinking=True/False`). Khi ở trong mode thinking, dồn token vào buffer, chỉ `yield` khi chắc chắn đã gặp `</think>` thay vì dùng regex đơn giản để chống rò rỉ chunk.
3. Trong `routes/ask_streaming_handler.py` dòng ~137, loại bỏ hoặc thay đổi cách gọi `validate_and_retry_response` để không gọi LLM blocking sau khi stream xong.
4. Mở `core/text_processing.py` dòng ~189, đổi `len(text) // 4` thành `len(text) // 3`.
5. Đánh giá và nâng cấu hình `MAX_TOKENS` hoặc `CTX_LEN` thêm khoảng 20-30% để bù đắp lượng context bị hụt do công thức `// 3` ước lượng khắt khe hơn.

## Verification / Testing
- Viết/chạy test script (Python/Postman) gọi trực tiếp endpoint `/ask/stream` để đảm bảo luồng stream trả về sạch sẽ, không chứa tag `<think>`.
- Kích hoạt cơ chế retry bằng một câu hỏi khó (hoặc can thiệp mock), kiểm tra log LLM để xác nhận tham số `max_tokens` được giới hạn ở mức <= 512.
- Gọi log output của hàm `estimate_tokens` để xác nhận tỉ lệ tính toán token đã được cập nhật chính xác thành `len(text) // 3`.

## Todo List
- [ ] Fix C1: max_tokens in retry
- [ ] Fix C2: filter <think> in stream
- [ ] Fix I6: remove LLM retry on stream
- [ ] Fix I7: fix estimate_tokens ratio

## Success Criteria
- Request retry được LLM xử lý cực nhanh (do max_tokens nhỏ).
- Giao diện UI stream hiển thị thẳng câu trả lời, không thấy `<think>`.
- Token budget được cấp vừa đủ, không bị thiếu hụt.
