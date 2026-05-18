# Plan: Khắc phục Code Review Report

**Mục tiêu:** Khắc phục triệt để các lỗi và đề xuất từ Code Review Report để tối ưu TTFT, chất lượng câu trả lời và dọn dẹp codebase.
**Trạng thái:** Pending

## Phases

- [ ] [Phase 01: Critical TTFT & Streaming Fixes](phase-01-critical-fixes.md)
  - Sửa lỗi max_tokens khi retry
  - Lọc `<think>` blocks trên stream
  - Tối ưu token estimation cho tiếng Việt

- [ ] [Phase 02: Context & Search Logic Refactoring](phase-02-search-refactor.md)
  - Tối ưu query expansion
  - Chuẩn hóa role detection
  - Xóa duplicate dedup
  - Cập nhật max_chars cho compress

- [ ] [Phase 03: Code Cleanup & Dead Code Removal](phase-03-code-cleanup.md)
  - Gộp get_config() trong _do_retrieval
  - Tách hàm normalize() chung
  - Xóa reorder_context_by_relevance
  - Xóa format_context_with_token_limit trùng lặp
  - Sửa warmup prompt

## Dependencies
- Backend RAG system (`core/*`, `routes/*`)
- LLM Inference (llama.cpp / Qwen3)

## Lịch sử
- 2026-04-20: Khởi tạo kế hoạch sửa 14 điểm từ báo cáo Audit.
