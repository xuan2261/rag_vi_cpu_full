---
status: completed
---

# Kế hoạch Khắc phục Context Starvation (RAG)

**Thời gian tạo:** 2026-04-20
**Mục tiêu:** Khắc phục lỗi "Context Starvation" trong quá trình chuẩn bị Context cho LLM, khiến Qwen3 bị cắt giảm số lượng passage đầu vào do tính toán ngân sách token bị sai lệch.
**Người lập kế hoạch:** /ck:plan (--hard)

## Tóm tắt Vấn đề
Hiện tại, khi Reranker tìm được 3 passage, hàm `format_context_with_token_limit` cấp phát ngân sách theo tỷ lệ `4 chars/token`, kết hợp với một mức sàn (floor) cứng `2000 chars`. Khi hàm nén passage hoạt động, nó nén đoạn đầu tiên tới 2000 chars. Tuy nhiên, hàm kiểm tra lại tính token theo tỷ lệ `3 chars/token` -> 2000 chars tương đương 666 tokens. Kết quả, chỉ với 2 passages, tổng số tokens (1332) đã vượt quá `max_tokens` (1200), khiến đoạn thứ 3 bị vứt bỏ hoàn toàn. Hậu quả: LLM không có đủ thông tin các đối tượng liên quan (VD: thiếu Cao đẳng, Học viện khi hỏi về Giảng viên chính).

## Các Giai đoạn Thực thi (Phases)

- [x] **[Phase 1: Implement Budget Fix](./phase-01-implement-budget-fix.md)**
  Đồng bộ hóa hệ số tính toán Token (1 token = 3 chars) và điều chỉnh ngưỡng sàn (floor) xuống 1000 để duy trì không gian linh hoạt cho `max_passages`.
- [x] **[Phase 2: TDD & Verification](./phase-02-testing.md)**
  Mô phỏng truy vấn *"giảng viên chính cần điều kiện gì?"* và chạy bộ Unit/Regression Test để đảm bảo 3 đoạn được giữ nguyên vẹn trong Prompt Context.
