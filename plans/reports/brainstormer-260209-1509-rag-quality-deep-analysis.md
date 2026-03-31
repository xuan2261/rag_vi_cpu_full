# Deep Analysis: RAG Response Quality Issues

**Date:** 2026-02-09 | **Type:** Brainstorm Analysis | **Branch:** master

---

## Problem Statement

Hệ thống RAG tiếng Việt (HVHQ) cho chất lượng câu trả lời kém:
- Trả lời thiếu thông tin (thiếu mục so với nguồn)
- Nội dung lặp lại trong cùng 1 câu trả lời
- Thêm câu kết thừa dù prompt cấm
- Retrieval trả về chunks không liên quan
- Context quá ít khi reranker lọc mạnh

---

## Phân Tích Chi Tiết: 9 Vấn Đề

### VĐ1: BM25 gần như vô nghĩa trong Hybrid Search [CRITICAL]

**Hiện trạng:** `HYBRID_ALPHA=0.85`, `BM25_BOOST=0.5`
- Công thức: `score = 0.85 * faiss + (1-0.85) * 0.5 * bm25 = 0.85*faiss + 0.075*bm25`
- BM25 chỉ đóng góp **7.5%** tổng score → gần như vô nghĩa
- Debug session 1: FAISS tìm chunks {30,24,19,23,21}, BM25 tìm {10,93,86,42,84} → **KHÔNG overlap** → BM25 candidates bị loại hoàn toàn

**Hệ quả:** Keyword matching (quan trọng cho tiếng Việt pháp lý) bị bỏ qua. Câu hỏi "giảng viên chính" nên match chính xác qua BM25 nhưng bị FAISS semantic ghi đè.

**Đề xuất:** Giảm `HYBRID_ALPHA` xuống 0.6-0.7, tăng `BM25_BOOST` lên 1.0-1.5. Hoặc dùng Reciprocal Rank Fusion thay vì weighted sum.

---

### VĐ2: System Prompt bị ghi đè, Template System Prompt không được dùng [CRITICAL]

**File:** `routes/ask.py:580-581`
```python
base_sys = state.system_prompt if hasattr(state, "system_prompt") and state.system_prompt else ""
sys = base_sys if base_sys else rendered["system"]
```

- Khi `system_prompt_vi_v6.txt` tồn tại (30 dòng) → **template system prompt bị bỏ qua hoàn toàn**
- Template `qa_default` có instructions chi tiết ("VAI TRO", "NGUYEN TAC BAT BUOC", "DINH DANG TRA LOI") nhưng KHÔNG BAO GIỜ được dùng
- 8 templates trong `templates.yaml` chỉ dùng phần `user` prompt, phần `system` bị lãng phí

**Đề xuất:** Kết hợp cả 2: `sys = base_sys + "\n\n" + rendered["system"]`, hoặc bỏ `system_prompt_vi_v6.txt` và dùng hoàn toàn template system.

---

### VĐ3: DRY Violation - Logic trùng lặp 3 nơi [CRITICAL]

| Logic | index_and_run.py | core/search.py | core/context.py |
|-------|-----------------|----------------|-----------------|
| `norm()` score normalization | Dòng 922-931 | Dòng 117-126 | - |
| Role-rank boost | Dòng 958-1001 | Dòng 140-210 | - |
| Role detection từ query | Dòng ~960 | - | Dòng 39-50 |

- `core/search.py` và `core/context.py` có các hàm utility nhưng **KHÔNG được gọi** từ `index_and_run.py`
- `index_and_run.py` tự implement inline → code dài, khó maintain

**Đề xuất:** Refactor `index_and_run.py` để gọi utility functions từ `core/` modules.

---

### VĐ4: ResponseValidator tồn tại nhưng CHƯA được tích hợp [CRITICAL]

**File:** `core/response_validator.py` (untracked in git)

- Có `ValidationResult` kiểm tra: citations, format, hallucination risk
- Hallucination detection: đếm cụm "có thể là", "có lẽ", "theo tôi biết"
- **KHÔNG được import/gọi** từ `routes/ask.py` hay `index_and_run.py`
- Test file `tests/test_response_validator.py` cũng untracked

**Đề xuất:** Integrate validator vào pipeline sau LLM generation, trước khi trả response.

---

### VĐ5: Retrieval trả chunks không liên quan [HIGH]

**Debug Session 2** ("khi nào được miễn ngoại ngữ?"):
- Hybrid search: 4 chunks, chỉ 1 đúng (Điều 7, score=0.97)
- 3 sai: Điều 76 (Phương pháp viên), Điều 60 (Chủ nhiệm phim), Điều 79 (Phóng viên) - scores 0.001-0.002
- Reranker lọc xuống 1 passage → context chỉ **691 ký tự** → quá ít

**Debug Session 1** ("giảng viên chính cần điều kiện gì?"):
- 4 chunks, lẫn: Điều 23 (GV chính ĐH ✓), Điều 26 (GV chính CĐ ✓), Điều 32 (**Giáo viên** chính TC ✗), Điều 25 (GV khởi đầu CĐ ✗)
- `filter_context_by_query_intent()` không lọc được "Giáo viên" vs "Giảng viên"

**Nguyên nhân gốc:**
1. BM25 quá yếu (VĐ1) nên keyword "ngoại ngữ" không giúp tìm Điều 7
2. FAISS semantic quá rộng - "điều kiện ngoại ngữ" ≈ bất kỳ article nào có "ngoại ngữ"
3. `filter_context_by_query_intent()` dùng regex đơn giản, không dùng metadata `role`/`rank`

**Đề xuất:**
- Cải thiện filter dùng metadata chunk (`role`, `rank`, `article_title`)
- Tăng trọng số BM25 cho exact keyword match
- Tăng `HYBRID_POOL` để có nhiều candidates hơn cho reranker

---

### VĐ6: LLM thêm câu kết thừa + lặp nội dung [HIGH]

**Câu trả lời 1:** Thêm "Lưu ý: Nếu thông tin còn thiếu, cần kiểm chứng thêm..."
- `clean_response_text()` có regex loại meta-text nhưng **KHÔNG match pattern** "Nếu thông tin còn thiếu..."
- Patterns hiện tại chỉ bắt: "Nếu có thêm thông tin...", "Nếu cần thêm..."

**Câu trả lời 2:** Liệt kê 3 điều kiện rồi lặp lại y hệt, thiếu 2 mục (GS/PGS và tuổi 52/47)
- LLM nhỏ (Arcee-VyLinh Q4_K_M, ~10.7 tok/s) dễ lặp
- `REPEAT_PENALTY` có thể chưa đủ mạnh

**Đề xuất:**
- Thêm pattern `r"Nếu thông tin còn thiếu.*?$"` và `r"Lưu ý:?\s*\n.*$"` vào `clean_response_text()`
- Tăng `REPEAT_PENALTY` (hiện tại value cần check)
- Integrate `ResponseValidator` để detect và xử lý duplicate content

---

### VĐ7: Config defaults không nhất quán [MEDIUM]

| Config | .env.example | RAGConfig default | Thực tế (app_config.json) |
|--------|-------------|-------------------|--------------------------|
| HYBRID_ALPHA | 0.75 | 0.85 | ? |
| MAX_TOKENS | 600 | 1500 | ? |
| CTX_LEN | 8192 | 16384 | ? |
| LLM model | - | qwen2.5-3b | Arcee-VyLinh |

- Người dùng copy `.env.example` sẽ có hành vi khác default
- `app_config.json` override `.env` override `RAGConfig` defaults → 3 tầng config gây nhầm lẫn

**Đề xuất:** Đồng bộ `.env.example` với `RAGConfig` defaults, document rõ thứ tự ưu tiên.

---

### VĐ8: Templates viết tiếng Việt KHÔNG DẤU [MEDIUM]

**File:** `prompts/templates.yaml`

Tất cả system/user prompts viết không dấu: "Ban la chuyen gia tra cuu tai lieu..."
- Có thể giảm instruction-following của LLM
- LLM khó phân biệt tiếng Việt không dấu → hiểu sai context

**Đề xuất:** Chuyển templates sang tiếng Việt có dấu. `system_prompt_vi_v6.txt` đã viết có dấu - nên đồng bộ.

---

### VĐ9: Intent routing chưa được apply trong pipeline [LOW]

**File:** `config/intents.yaml`
- 5 intents với riêng `search_config` (alpha, top_k) cho mỗi intent
- `confidence_threshold=0.2` khá thấp
- `use_embedding_fallback: false` → chỉ keyword matching

**Nhưng:** `routes/ask.py` KHÔNG apply `search_config` từ intent classification vào hybrid search. Intent chỉ được thêm vào response metadata (`response["intent"]`), không ảnh hưởng retrieval.

**Đề xuất:** Apply intent-specific search config (alpha, top_k) vào pipeline.

---

## Priority Matrix

| Priority | Vấn đề | Impact | Effort | ROI |
|----------|--------|--------|--------|-----|
| P0 | VĐ1: BM25 quá yếu | Cao | Thấp (thay config) | ★★★★★ |
| P0 | VĐ2: System prompt bị ghi đè | Cao | Thấp (1 dòng code) | ★★★★★ |
| P1 | VĐ5: Retrieval chunks sai | Cao | Trung bình | ★★★★ |
| P1 | VĐ6: LLM lặp + thêm kết thừa | Cao | Thấp | ★★★★ |
| P1 | VĐ4: Integrate ResponseValidator | Cao | Trung bình | ★★★★ |
| P2 | VĐ3: DRY violation refactor | Trung bình | Cao | ★★★ |
| P2 | VĐ8: Templates không dấu | Trung bình | Trung bình | ★★★ |
| P3 | VĐ7: Config inconsistency | Thấp | Thấp | ★★ |
| P3 | VĐ9: Intent routing unused | Thấp | Trung bình | ★★ |

---

## Recommended Action Plan

### Phase 1: Quick Wins (1-2 giờ)
1. **Điều chỉnh HYBRID_ALPHA** → 0.65, BM25_BOOST → 1.2
2. **Fix system prompt override** → kết hợp base + template
3. **Thêm meta-text patterns** vào `clean_response_text()`
4. **Tăng REPEAT_PENALTY** nếu cần

### Phase 2: Core Improvements (3-5 giờ)
5. **Cải thiện `filter_context_by_query_intent()`** → dùng metadata role/rank
6. **Integrate ResponseValidator** vào pipeline
7. **Chuyển templates sang tiếng Việt có dấu**

### Phase 3: Refactoring (5-8 giờ)
8. **Refactor DRY violations** → dùng `core/` utility functions
9. **Đồng bộ config defaults**
10. **Apply intent routing** vào search pipeline

---

## Unresolved Questions

1. `REPEAT_PENALTY` hiện tại bao nhiêu? Cần check trong `RAGConfig`
2. `filter_context_by_query_intent()` filter logic hiện tại chi tiết thế nào? Cần đọc `core/context.py` kỹ hơn
3. LLM model Arcee-VyLinh vs Qwen2.5-3B - đã benchmark chưa? Model nào cho response quality tốt hơn?
4. Có kế hoạch upgrade lên model lớn hơn (7B) không? Sẽ giải quyết VĐ6 tốt hơn
