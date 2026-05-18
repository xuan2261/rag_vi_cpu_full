# Phase 02: Context & Search Logic Refactoring

## Context Links
- Code Review Report

## Overview
- **Priority**: High
- **Status**: Pending
- **Description**: Tinh chỉnh các tham số retrieval, dọn dẹp hàm trùng lặp về role detection và deduplicate.

## Requirements
- Không add quá 5 terms trong query expansion.
- Chỉ 1 nơi duy nhất xử lý role/rank.
- Dedup logic chỉ thực hiện 1 lần.

## Related Code Files
- [MODIFY] `core/query.py`
- [MODIFY] `core/pipeline_executor.py`
- [MODIFY] `core/context.py`

## Implementation Steps
1. Mở `core/query.py`, sửa `expand_query` để chỉ lấy top 3 EDU expansions và top 2 ROLE expansions, không lấy toàn bộ.
2. Xây dựng/sử dụng hàm parser tập trung `detect_role_and_rank_from_query` trong `utils/legal_utils.py` trả về Tuple `(Role, Rank)`. Thay thế đoạn hardcode check rank trong `core/pipeline_executor.py` bằng hàm này để không làm liệt tính năng ưu tiên điểm số.
3. Cùng trong `core/pipeline_executor.py`, xóa bỏ đoạn code content-aware dedup trùng `article_number`.
4. Mở `core/context.py`, refactor các dòng check `giảng viên`, `cao cấp` chuyển sang dùng `detect_role_rank` tập trung.
5. Mở `core/context.py`, sửa `max_chars=3000` thành `800` cho hàm `compress_passage` để đồng bộ cấu hình.

## Verification / Testing
- Chạy thử query *"Giảng viên chính cần điều kiện gì?"*, kiểm tra terminal log để xác nhận mảng `expand_query` chỉ chèn thêm tối đa 3-5 terms thay vì một danh sách quá dài gây loãng vector.
- Gọi API với các query có chức danh khác nhau (*"giảng viên cao cấp"*, *"nghiên cứu viên"*), kiểm tra log retrieval để đảm bảo logic detect role hoạt động đúng từ một nguồn hàm tập trung.
- So sánh số lượng passages trả về trước và sau khi truy vấn để đảm bảo chức năng deduplicate (chống trùng lặp theo `article_number`) vẫn hoạt động hoàn hảo dù đã gỡ bỏ logic thừa ở pipeline_executor.

## Todo List
- [ ] Fix I2: limit expand_query noise
- [ ] Fix I3: centralize role detection
- [ ] Fix I5: remove duplicate dedup
- [ ] Fix S2: fix max_chars default

## Success Criteria
- Query expansion log ngắn lại.
- Dễ dàng maintain logic chức vụ "giảng viên", "nghiên cứu viên".
