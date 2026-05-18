# Kế hoạch Khắc phục Lỗi Độ chính xác RAG (Phase 04)

**Mục tiêu:** Khắc phục triệt để các lỗi độ chính xác của RAG pipeline đã được xác định trong quá trình phân tích log, bao gồm lỗi không nhận diện được rank do sai chính tả (Typo), và lỗi ảo giác / trả lời thiếu ý do bẫy từ khóa và câu hỏi mơ hồ. Bản cập nhật này áp dụng các nguyên tắc KISS & DRY và tối ưu hóa Prompting (Positive Constraints) cho các LLM nhỏ gọn như Qwen3-1.7B.

**Tình trạng:** [x] Đã hoàn thành
**Độ ưu tiên:** Cao

## Danh sách các Phase
- [x] [Phase 01: Cải thiện Logic Role/Rank Detection (Xử lý Typo)](phase-01-role-rank-detection.md)
- [x] [Phase 02: Tinh chỉnh Prompt cho Qwen3 (Anti-Hallucination & Formatting)](phase-02-prompt-refinement.md)
- [x] [Phase 03: Kiểm thử Regression & Nghiệm thu E2E](phase-03-testing.md)

## Các file liên quan
- `utils/legal_utils.py`
- `system_prompt_qwen3.txt`
- `tests/test_legal_utils.py`
- `tests/test_rag_accuracy.py`
