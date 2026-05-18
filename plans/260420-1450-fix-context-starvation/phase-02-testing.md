# Phase 02: Testing & Verification

**Context Links:**
- [Phase 01](./phase-01-implement-budget-fix.md) - Implement Budget Fix.

## Overview
**Priority:** Cao
**Status:** Completed
**Description:** Chạy toàn bộ các quy trình kiểm thử (Unit test và E2E) để đảm bảo sửa lỗi Context Budget không làm ảnh hưởng đến các functionality khác và giải quyết được vấn đề LLM bị thiếu dữ liệu.

## Testing Steps

### 1. Verification bằng Pytest
Thực thi toàn bộ bộ test `tests/test_rag_accuracy_phase3.py` và `tests/test_role_rank.py` để xác minh Pipeline không bị đứt đoạn do thay đổi tham số toán học.

- **Lệnh thực thi:**
  ```bash
  pytest tests/test_rag_accuracy_phase3.py tests/test_role_rank.py -v
  ```

### 2. Manual Test: Khôi phục 3 Passages
Chạy một query cục bộ hoặc thông qua CLI RAG để lấy câu hỏi *"giảng viên chính cần điều kiện gì?"*.
Kiểm tra số lượng đoạn được truyền vào Context.

- Phải thấy LLM trả lời bằng gạch đầu dòng liệt kê đủ 3 đối tượng:
  1. Trường sĩ quan, trường đại học (Điều 23)
  2. Trường cao đẳng (Điều 26)
  3. Học viện chuyên ngành (Điều 20)

## Todo List
- [ ] Chạy lệnh pytest.
- [ ] Viết đoạn script mô phỏng gọi `api_ask_stream` với query *"giảng viên chính cần điều kiện gì?"* và phân tích kết quả đầu ra.
- [ ] Update trạng thái các file `phase-*.md` sang `completed`.

## Success Criteria
- [ ] Pytest chạy thành công 100%.
- [ ] LLM Qwen3 tuân thủ Rule 9 và nhắc đến cả "cao đẳng", "học viện", thay vì chỉ nhắc đến "sĩ quan, đại học".
- [ ] Log debug hiển thị `"context_passages_count": 3` thay vì `1`.
