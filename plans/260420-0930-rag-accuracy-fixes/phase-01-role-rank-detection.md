# Phase 01: Cải thiện Logic Role/Rank Detection (Xử lý Typo)

## Overview
Cập nhật `utils/legal_utils.py` để xử lý các lỗi chính tả phổ biến (typo) khi người dùng nhập câu hỏi liên quan đến ngạch khởi đầu (ví dụ: khời đầu, khơi đầu). Thay vì dùng Regex phức tạp, ta sẽ áp dụng danh sách biến thể chính tả (typo mapping) để đảm bảo mã nguồn gọn gàng, tuân thủ nguyên tắc KISS & DRY. Thuật toán penalty trong `core/search.py` sẽ tự động xử phạt các rank sai khi biến `expected_rank` được nhận diện đúng.

## Requirements
- Bổ sung các biến thể "khời đầu", "khơi đầu", "khỏi đầu" vào cơ chế chuẩn hóa từ khóa.
- Đảm bảo hàm `detect_role_and_rank_from_query` trả về `("giang_vien", "khoi_dau")` khi có typo.

## Related Code Files
- `[MODIFY] utils/legal_utils.py`

## Implementation Steps
1. Mở `utils/legal_utils.py`.
2. Định vị `TERM_NORMALIZATION` hoặc khối lệnh chuẩn hóa từ khóa.
3. Bổ sung danh sách các từ khóa gõ sai phổ biến: `"khời đầu"`, `"khơi đầu"`, `"khỏi đầu"` và map chúng về `"khởi đầu"`.
4. (Hoặc) Cập nhật trực tiếp chuỗi kiểm tra `elif any(keyword in q_lower for keyword in ["khởi đầu", "khời đầu", "khơi đầu", "khỏi đầu"]):` trong hàm `detect_role_and_rank_from_query`.
5. Không cần can thiệp vào `core/search.py` vì logic penalty (`0.2x` multiplier) đã có sẵn.

## Todo List
- [ ] Bổ sung từ điển/danh sách Typo vào `legal_utils.py`.
- [ ] Xác nhận `expected_rank` được gán đúng là `"khoi_dau"`.
