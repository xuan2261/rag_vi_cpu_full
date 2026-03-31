# Debug Report: Câu trả lời "Giảng viên chính" dài nhưng thiếu ý

**Date:** 2026-03-25 | **Session:** debug_1774152537722 | **Query:** "điều kiện giảng viên chính là gì?"

---

## 1. Tóm tắt vấn đề

| Tiêu chí | Câu trả lời hiện tại (LLM) | Câu trả lời mong muốn |
|---|---|---|
| Độ dài | 1067 ký tự (dài) | ~600 ký tự (cô đọng) |
| Mục điều kiện | 3 mục (Bằng cấp, Thời gian, Ngoại ngữ) | 4+ mục (+ Thành tích chuyên môn) |
| Chi tiết thừa | Copy gần nguyên văn nhiều chi tiết phụ | Tóm tắt súc tích mỗi mục |
| Thiếu ý quan trọng | ❌ **Thành tích hoạt động chuyên môn** (đề tài, giáo trình, bài báo...) | ✅ Có đầy đủ |

**Nghịch lý: Dài nhưng thiếu ý** — LLM copy quá nhiều chi tiết nhỏ từ 1-2 mục → hết token budget → không đủ token cho mục còn lại.

---

## 2. Root Cause Analysis

### 2.1. ROOT CAUSE #1: `compress_passage` cắt mất mục "Thành tích chuyên môn" ⚠️ CRITICAL

**Cơ chế:**
- `MAX_PASSAGE_CHARS = 1200` ký tự per passage
- Passage Điều 26 (Giảng viên chính trường cao đẳng) dài **~3200 ký tự** gốc
- `compress_passage()` tìm structured section → giữ header + 1200 ký tự đầu
- Thứ tự trong passage: `a) Bằng cấp → b) Thời gian giữ ngạch → c) Ngoại ngữ → d) Thành tích chuyên môn`
- **Kết quả**: mục `d) Thành tích hoạt động chuyên môn` bị cắt hoàn toàn vì nằm cuối passage

**Evidence từ debug trace:**
```
context_length: 5893 chars
prompt_length: 6145 chars
passages after rerank: 11 items → compressed to ~1200 chars each
```

Khi passage gốc 3200 ký tự bị cắt còn 1200, chỉ giữ được mục a-c, mất mục d.

### 2.2. ROOT CAUSE #2: LLM copy nguyên văn thay vì tóm tắt ⚠️ HIGH

**Prompt hiện tại (template `qa_vi_qwen_rag`):**
```
Trả lời CÔ ĐỌNG, mỗi MỤC trên 1 dòng, có trích dẫn [n] cuối ý.
CẤM mở đầu bằng "Dựa trên...", "Theo thông tin...".
```

**Vấn đề:**
- Instruction "CÔ ĐỌNG" quá chung, model 1.5B không đủ khả năng tự tóm tắt
- Model vi-qwen2-1.5b có xu hướng **copy nguyên văn** từ context → dài dòng ở mục Bằng cấp (chi tiết "chuyên khoa cấp I", "chứng chỉ bồi dưỡng nghiệp vụ sư phạm...") → hết token budget
- `max_tokens: 800` nhưng model dùng ~346 tokens → có thể đã bị repeat/stop sớm

### 2.3. ROOT CAUSE #3: Không có instruction ép LLM liệt kê TẤT CẢ mục trước khi chi tiết ⚠️ MEDIUM

Template hiện tại nói "Liệt kê ĐẦY ĐỦ TẤT CẢ các MỤC điều kiện" nhưng **không có kỹ thuật chain-of-thought** buộc model đếm số mục trước.

Model 1.5B xử lý tuần tự: thấy mục a → viết chi tiết → mục b → viết chi tiết → hết context window hoặc hết info → dừng.

### 2.4. ROOT CAUSE #4: Nhiều passage trùng lặp chủ đề, dilute context ⚠️ LOW

Debug trace cho thấy reranker trả về **11 passages**, nhiều Điều luật khác nhau nói về giảng viên chính ở các loại trường khác nhau (Điều 17, 22, 23, 26, 30...). Mỗi passage chứa nội dung gần giống nhau → context bị "pha loãng" bởi các phiên bản trùng lặp.

---

## 3. Pipeline Trace Summary

```
Query: "điều kiện giảng viên chính là gì?"
  ↓
Query Augmented: "...điều kiện yêu cầu tối thiểu tiêu chuẩn cần có..."
  ↓
Hybrid Search: FAISS + BM25 → 90 candidates
  ↓ fusion_alpha=0.85, bm25_boost=0.5
Role Filter: role=giang_vien, rank=chinh → boost 3.0x | wrong rank → 0.2x penalty
  ↓
Top 5 → 15 candidates sent to reranker
  ↓
Reranker: 15 → 11 passages (scores: 0.97, 0.97, 0.94, 0.92, 0.68...)
  ↓
compress_passage: 1200 chars/passage  ← ⚠️ CẮT MẤT MỤC D
  ↓
format_context: MAX_CONTEXT_TOKENS=2560 → 5893 chars context
  ↓
Template: qa_vi_qwen_rag (system + user)
  ↓
LLM: vi-qwen2-1.5b-rag, temp=0.1, max_tokens=800
  ↓
Output: 346 tokens, 1067 chars, 30.5s generation
  → Chỉ có 3/4+ mục, copy nguyên văn, THIẾU "Thành tích chuyên môn"
```

---

## 4. Đề xuất giải pháp

### 4.1. 🔴 FIX 1: Tăng `MAX_PASSAGE_CHARS` hoặc cải thiện `compress_passage` (CRITICAL)

**Option A — Tăng budget:**
```python
# config_values.py
MAX_PASSAGE_CHARS = 1800  # từ 1200 → 1800 cho passage pháp luật dài
```
Pro: Đơn giản, giữ được mục d.
Con: Token context tăng → ít passage hơn trong budget 2560 tokens.

**Option B — Smart section extraction (Recommended):**
```python
# compress_passage() cải tiến:
# 1. Phát hiện các mục a/b/c/d → chỉ giữ tiêu đề mỗi mục + 1-2 dòng key
# 2. Bỏ phần "Yêu cầu về phẩm chất và năng lực" (mục 1) vì không phải "điều kiện"
# 3. Chỉ giữ phần "2. Điều kiện cần có" và extract tất cả sub-sections
```

Ví dụ output sau compress:
```
Điều 26. Giảng viên chính trường cao đẳng
[...]
a) Bằng cấp: Có bằng tốt nghiệp đại học trở lên; có chứng chỉ bồi dưỡng NVSP...
b) Thời gian giữ ngạch: Tối thiểu 06 năm, 01 năm cuối đang là GV...
c) Ngoại ngữ: Bậc 2 trở lên...
d) Thành tích chuyên môn: Chủ trì 01 đề tài NCKH; 01 giáo trình; 01 bài báo; HD 02 HV...
```

### 4.2. 🟠 FIX 2: Cải thiện prompt template — ép liệt kê trước, chi tiết sau (HIGH)

Cập nhật `qa_vi_qwen_rag` user prompt:
```yaml
user: |
  BƯỚC 1: Đếm và liệt kê TẤT CẢ các MỤC điều kiện (a, b, c, d...) có trong ngữ cảnh.
  BƯỚC 2: Với MỖI mục, viết TÓM TẮT 1-2 câu (KHÔNG copy nguyên văn).
  QUAN TRỌNG: Mỗi mục CHỈ 1-2 dòng. Tổng không quá 10 dòng.

  ### Ngữ cảnh :
  {context}

  ### Câu hỏi :
  {question}

  ### Trả lời :
```

### 4.3. 🟠 FIX 3: Giảm passage trùng lặp — dedup trước khi gửi LLM (HIGH)

Hiện tại 11 passages chứa nhiều Điều luật gần giống (GV chính ở các loại trường khác nhau). Thêm bước dedup:

```python
# Trong pipeline, sau rerank:
# 1. Group passages by article_title keyword similarity
# 2. Giữ passage có score cao nhất trong mỗi group
# 3. Giảm từ 11 → 3-5 passages đa dạng hơn
```

Hoặc đơn giản hơn: **giảm `top_k` sau rerank từ 11 → 5**, chỉ giữ top-5 passage score cao nhất.

### 4.4. 🟡 FIX 4: Thêm instruction cụ thể trong system prompt về "completeness check" (MEDIUM)

Thêm vào `qa_vi_qwen_rag` system:
```
SAU KHI TRẢ LỜI, kiểm tra: đã liệt kê ĐỦ các mục a), b), c), d) chưa?
Nếu còn thiếu → bổ sung ngay.
```

### 4.5. 🟢 FIX 5: Tăng `max_tokens` cho model (LOW)

```python
# config_values.py - LLM defaults cho vi-qwen2:
"max_tokens": 1024  # từ 800 → 1024, cho phép trả lời đầy đủ hơn
```

---

## 5. Thứ tự ưu tiên triển khai

| # | Fix | Impact | Effort | Priority |
|---|-----|--------|--------|----------|
| 1 | compress_passage smart extraction | 🔴 Giải quyết gốc rễ thiếu mục | Medium | P0 |
| 2 | Prompt template ép liệt kê trước | 🟠 LLM output cô đọng hơn | Low | P1 |
| 3 | Dedup passages trùng lặp | 🟠 Context quality tốt hơn | Medium | P1 |
| 4 | Completeness check instruction | 🟡 Safety net | Low | P2 |
| 5 | Tăng max_tokens | 🟢 Quick win | Trivial | P2 |

---

## 6. Unresolved Questions

1. Passage Điều 26 hiện bị compress cụ thể ở điểm nào? Cần test `compress_passage()` trực tiếp với text gốc Điều 26 để xác nhận chính xác phần bị cắt.
2. Có nên thêm "canonical answer" cho các câu hỏi phổ biến như "điều kiện giảng viên chính" vào `CANON_QA` không?
3. Model vi-qwen2-1.5b có giới hạn context window bao nhiêu? Nếu < 4096, việc tăng context có thể gây degradation.
