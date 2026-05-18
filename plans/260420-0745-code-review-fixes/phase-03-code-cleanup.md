# Phase 03: Code Cleanup & Dead Code Removal

## Context Links
- Code Review Report

## Overview
- **Priority**: Medium
- **Status**: Pending
- **Description**: Dọn dẹp codebase theo nguyên tắc DRY (Don't Repeat Yourself), xóa dead code và tối ưu cấu hình.

## Requirements
- Code gọn gàng, hết duplicate logic.
- Không còn hàm nào không được sử dụng.

## Related Code Files
- [MODIFY] `routes/ask.py`
- [MODIFY] `core/pipeline_executor.py`
- [MODIFY] `core/search.py`
- [MODIFY] `core/context.py`
- [MODIFY] `core/text_processing.py`
- [MODIFY] `core/model_initializer.py`

## Implementation Steps
1. Mở `routes/ask.py`, gom 3 biến `config = get_config()` thành 1.
2. Tại `routes/ask.py`, tích hợp hàm `get_pipeline_config` từ `core/query.py` để ghi đè `top_k`, `max_tokens` với câu hỏi đơn giản.
3. Chuyển hàm `norm(d)` trong `pipeline_executor.py` và `search.py` thành `normalize_scores` nằm chung 1 file. **Đảm bảo thêm điều kiện chống Division by Zero: `if max_val == min_val: return {k: 1.0}`**.
4. Mở `core/context.py`, xóa hẳn hàm `reorder_context_by_relevance`.
5. Mở `core/text_processing.py`, xóa hẳn hàm `format_context_with_token_limit`.
6. Mở `core/model_initializer.py`, sửa `warmup_sys` và `warmup_user` thành chuỗi tiếng Việt chuẩn UTF-8 có dấu để mô phỏng chính xác.

## Verification / Testing
- Benchmark tốc độ endpoint `/ask` với câu hỏi ngắn (VD: *"Xin chào"*). Xác nhận hệ thống load config ưu tiên cho câu hỏi "Simple" (`top_k` thấp, `max_tokens` thấp), giúp giảm TTFT rõ rệt.
- Chạy manual test/unit test cho logic `calculate_hybrid_score` để đảm bảo hàm dùng chung `normalize_scores` tính đúng thuật toán min-max normalization.
- Khởi động lại FastAPI server, quan sát console log phần `Model_Loading` để kiểm chứng tiến trình warmup LLM đã sử dụng đúng chuỗi template Tiếng Việt chuẩn.
- Đảm bảo server khởi động thành công và không bị NameError sau khi xóa bỏ hàng loạt dead code trong `context.py` và `text_processing.py`.

## Todo List
- [x] Fix C3: remove triple get_config()
- [x] Fix S1: integrate get_pipeline_config()
- [x] Fix I1: dedup normalize() function
- [x] Fix I4: remove dead reorder_context_by_relevance
- [x] Fix S4: remove dead format_context_with_token_limit
- [x] Fix S3: update warmup prompt

## Success Criteria
- Code sạch sẽ, dễ đọc, không rác.
- Tốc độ startup không đổi, warmup query có ích hơn.
- Endpoint hoạt động nhanh hơn với simple query.
