# Phase 01: Implement Budget Fix

**Context Links:**
- Lỗi tìm thấy trong debug (`debug_session_debug_1776667398894.json`) khi `max_tokens` = 1200 và LLM bị vứt bỏ mất 2 passages.
- Liên quan trực tiếp tới `core/search.py` và `core/context.py`.

## Overview
**Priority:** Cao nhất (Critical Bug)
**Status:** Completed
**Description:** Sửa đổi logic cấp phát ngân sách (Token Allocation Budget) trong thuật toán chuẩn bị Context để đồng bộ hóa với hàm ước lượng token.

## Key Insights
- Cấu hình Qwen3 dùng `max_context_tokens = 1200`.
- Hàm cấp ngân sách nhân 4 (4800 chars), chia 3 (1600 chars), floor (2000 chars).
- Hàm đếm token đếm bằng cách chia 3 (2000 // 3 = 666 tokens).
- 666 x 2 = 1332 > 1200 → Lỗi "Starvation" do vượt Budget ngay từ passage thứ 2.

## Requirements
1. Phải đồng bộ `total_char_budget` thành cấp phát 3 chars/token, vì `estimate_tokens` tính phí theo mức 3 chars/token.
2. Phải hạ floor xuống `1000` chars để mỗi chunk trong 3 chunks không bị chiếm quá nhiều diện tích.
3. Không can thiệp vào các kiến trúc Reranker, Hybrid Search hay Pipeline bên ngoài.

## Implementation Steps

### 1. Cập nhật `core/search.py`
Sửa đổi logic cấp phát budget trong `format_context_with_token_limit`.

- **Mở file:** `core/search.py`
- **Tìm:**
  ```python
  total_char_budget = max_tokens * 4  # approximate
  dynamic_budget = max(2000, total_char_budget // n_items)
  ```
- **Sửa thành:**
  ```python
  total_char_budget = max_tokens * 3  # Đồng bộ với thuật toán đếm token (len // 3)
  dynamic_budget = max(1000, total_char_budget // n_items)  # Hạ floor xuống 1000
  ```

## Todo List
- [ ] Mở file `core/search.py`.
- [ ] Thực hiện multi-replace hoặc sed/replace để sửa 2 dòng trên.

## Success Criteria
- [ ] Code không gây ra lỗi cú pháp (Syntax Error).
- [ ] Khi chạy thử nghiệm, ngân sách `dynamic_budget` cho `max_tokens=1200` và `n_items=3` sẽ trả ra `max(1000, 3600 // 3) = 1200`. Với 1200 chars/passage, 3 passages sẽ được bảo tồn thành công (3 * 400 tokens = 1200 tokens).

## Next Steps
Chuyển sang Phase 02 (Testing) để chạy Unit/Regression Tests, xác minh các passages sẽ không còn bị LLM bỏ sót.
