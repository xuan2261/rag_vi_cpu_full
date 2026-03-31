# Phân Tích Chất Lượng Câu Trả Lời & Prompt — HVHQ RAG

**Date:** 2026-03-21 | **Type:** Debug/Quality Analysis | **Branch:** master

---

## 1. Tổng Quan Hệ Thống Prompt

### 1.1 Kiến trúc hiện tại

```
system_prompt_vi_v6.txt (base, tiếng Việt có dấu)
        ↓ concat
templates.yaml → qa_default (system, tiếng Việt KHÔNG dấu)
        ↓
Final system prompt = base_sys + "\n\n" + template_sys
Final user prompt = template user (có {context}, {question}, {tail})
```

### 1.2 Template selection logic (`_build_prompts()`)

| Priority | Điều kiện | Template |
|----------|-----------|----------|
| 1 | Vi-Qwen2-RAG model + no history | `qa_vi_qwen_rag` |
| 2 | Có session history | `qa_with_history` |
| 3 | `force_vietnamese=True` | `qa_force_vietnamese` |
| 4 | `strict_mode=True` | `qa_strict` |
| 5 | Mặc định | `qa_default` |

---

## 2. Đánh Giá Prompt Chất Lượng

### 2.1 ✅ ĐIỂM MẠNH

1. **Anti-hallucination rõ ràng**: Cả `system_prompt_vi_v6.txt` và `qa_default` đều CẤM suy diễn, bịa thông tin. Nguyên tắc "CHỈ dùng [THÔNG TIN THAM KHẢO]" nhất quán.

2. **Chống lặp nội dung**: Rules "KHÔNG copy nguyên văn rồi tóm tắt lại y chang" — giải quyết vấn đề phổ biến của LLM nhỏ (copy-then-summarize).

3. **Citation enforcement**: Yêu cầu `[n]` cuối mỗi ý, trích dẫn số thứ tự nguồn — tạo traceability.

4. **Format chuẩn hóa**: Cấm mở đầu bằng "Dựa trên...", "Theo thông tin..." — giảm boilerplate.

5. **Completeness check**: "Đếm số mục trong nguồn trước khi trả lời, đảm bảo số mục trả lời BẰNG số mục trong nguồn" — rất tốt cho domain pháp luật/điều kiện.

6. **Lọc nguồn (source filtering)**: Logic phân biệt "Giảng viên chính" vs "Giảng viên cao cấp" trong cả prompt VÀ code (`filter_context_by_query_intent`).

7. **Model-specific profiles**: Các generation params (temp, max_tokens, repeat_penalty) được tune per-model thay vì 1 config cho all.

8. **Retry + fallback** (streaming): Khi echo/false not-found → retry với prompt đơn giản → fallback extract key lines.

### 2.2 ⚠️ VẤN ĐỀ NGHIÊM TRỌNG

#### P1: Xung đột ngôn ngữ giữa base prompt và template prompt

- **`system_prompt_vi_v6.txt`**: Tiếng Việt **CÓ DẤU** đầy đủ
- **`templates.yaml` (qa_default system)**: Tiếng Việt **KHÔNG DẤU** (ASCII)

```
Base: "Bạn là trợ lý tra cứu tài liệu nội bộ Học viện Hải quân Việt Nam"
Template: "Ban la chuyen gia tra cuu tai lieu cua Hoc vien Hai quan Viet Nam"
```

**Impact**: LLM nhận 2 system prompt trộn lẫn có dấu + không dấu → gây confusion về encoding expectations. Model nhỏ (2-3B) có thể bị phân tán attention giữa 2 style.

**Mức độ**: 🔴 Cao — đây là vấn đề ảnh hưởng trực tiếp chất lượng output. Nên đồng nhất hoặc chỉ dùng 1.

#### P2: Prompt quá dài → chiếm context window

Khi concat `base_sys + template_sys`:
- `base_sys` ≈ 800 tokens (31 dòng chi tiết)
- `template_sys (qa_default)` ≈ 350 tokens
- `user_prompt` ≈ 200 tokens (chưa kể context)
- **Context budget** = MAX_CONTEXT_TOKENS = 2560

→ **Tổng prompt ≈ 1350 tokens instructions + 2560 tokens context = ~3900 tokens**

Với model 3B (CTX_LEN=16384): OK, nhưng instructions chiếm ~35% tổng input. Với model nhỏ hơn, prompt instructions quá dài sẽ bị "quên" phần giữa (Lost in the Middle áp dụng cho cả instructions).

**Mức độ**: 🟡 Trung bình — cần xem xét tối ưu, đặc biệt khi dùng model nhỏ.

#### P3: Trùng lặp rules giữa base prompt và template prompt

Cả `system_prompt_vi_v6.txt` và `qa_default` đều nói:

| Rule | base_sys | template_sys |
|------|----------|-------------|
| Chỉ dùng context | ✅ "CHỈ dùng thông tin trong [THÔNG TIN THAM KHẢO]" | ✅ "CHI tra loi dua tren [THONG TIN THAM KHAO]" |
| Không bịa | ✅ "KHÔNG bịa, KHÔNG suy diễn" | ✅ "KHONG duoc suy luan hoac doan thong tin" |
| Citation [n] | ✅ "Trích dẫn [n] cuối mỗi ý" | ✅ "Moi thong tin PHAI co trich dan [n]" |
| Not-found | ✅ implicit | ✅ explicit |
| Cấm preamble | ✅ explicit | ✅ explicit |

→ **~60% rules bị duplicate**, lãng phí tokens mà không tăng compliance.

**Mức độ**: 🟡 Trung bình — gây redundancy, tốn tokens.

#### P4: Non-streaming `/ask` KHÔNG có response validation/retry

- **Streaming** (`/ask/stream`): Có `ResponseValidator.validate()` → retry → fallback
- **Non-streaming** (`/ask`): Chỉ `clean_response_text()` rồi return

→ Non-streaming có thể trả về echo response, hallucination, hoặc missing citations mà không bị phát hiện.

**Mức độ**: 🔴 Cao — 2 endpoints cho chất lượng khác nhau.

#### P5: Intent classifier KHÔNG wired vào template selection

`IntentClassifier.classify()` trả về `prompt_template` per intent (vd: legal → `qa_legal`, technical → `qa_technical`), nhưng `_build_prompts()` **KHÔNG sử dụng** kết quả này.

Templates `qa_legal`, `qa_technical`, `qa_comparison` tồn tại trong `templates.yaml` nhưng **không bao giờ được auto-select**.

**Mức độ**: 🟡 Trung bình — feature sẵn có nhưng chưa kết nối, ảnh hưởng chất lượng cho câu hỏi legal/technical.

### 2.3 ⚠️ VẤN ĐỀ PHỤ

#### P6: Vi-Qwen-RAG template user prompt quá cụ thể

```yaml
Yêu cầu: Liệt kê ĐẦY ĐỦ TẤT CẢ mục có trong ngữ cảnh
(bằng cấp, thời gian giữ ngạch, ngoại ngữ, thành tích chuyên môn)
```

→ Hardcode domain "bằng cấp, ngạch, ngoại ngữ" trong USER prompt template. Khi hỏi về kỹ thuật tàu biển hoặc nội quy → instructions này gây nhầm lẫn cho model.

**Mức độ**: 🟡 — Nên generic hóa hoặc điều kiện hóa.

#### P7: `tail` variable inject lặp lại rules đã có

```python
tail = "- Nếu không tìm thấy thông tin: trả lời \"Không tìm thấy...\"\n- KHÔNG thêm câu kết thừa..."
```

Đã có trong cả `base_sys` VÀ `template_sys`. Tail thêm lần thứ 3.

#### P8: Hallucination detection quá đơn giản

`ResponseValidator._assess_hallucination_risk()` chỉ đếm cụm từ hedging ("có thể là", "có lẽ"...). Không check:
- Thông tin trong answer có match context không (factual grounding)
- Số liệu trong answer vs context
- Entity mismatch

**Mức độ**: 🟡 — Cải thiện được nhưng cần tradeoff performance (CPU-only system).

---

## 3. Đánh Giá Pipeline Retrieval → Context

### 3.1 ✅ Mạnh

- **Hybrid search** FAISS (α=0.85) + BM25 (0.5) — cân bằng semantic + keyword tốt
- **BGE reranker v2** cross-encoder — state-of-art cho reranking
- **Role/rank score multipliers** (3.0× perfect match, 0.2× wrong rank) — domain-specific boost mạnh
- **Lost in the Middle fix**: `reorder_context()` đặt best đầu + cuối
- **Smart compression**: Giữ structured sections (a/b/c, Điều X) ưu tiên hơn narrative

### 3.2 ⚠️ Cần cải thiện

- **MAX_CONTEXT_TOKENS = 2560** — khá thấp. Với CTX_LEN=16384 và prompt ~1350 tokens, có thể nâng lên 4000-5000 tokens mà vẫn an toàn.
- **MAX_PASSAGE_CHARS = 1200** — hợp lý cho compress, nhưng cần verify không cắt mất thông tin quan trọng với documents dài.
- **RERANKER_MIN_SCORE = 0.2** — khá thấp, có thể để lọt passages irrelevant.

---

## 4. Đánh Giá Response Validation

### 4.1 Điểm mạnh
- Echo detection logic hợp lý
- Retry mechanism (streaming) thông minh — dùng prompt ASCII đơn giản khi retry
- Fallback extract key lines — safety net tốt

### 4.2 Điểm yếu
- **Chỉ có trong streaming** — non-streaming thiếu hoàn toàn
- Hallucination detection quá heuristic (phrase counting)
- Không validate citation numbers vs actual context items (vd: answer cite [7] nhưng chỉ có 5 sources)
  - Có `validate_citations_against_query()` trong `core/context.py` nhưng **không thấy được gọi** trong pipeline chính!

---

## 5. Khuyến Nghị Ưu Tiên

| # | Vấn đề | Ưu tiên | Giải pháp đề xuất |
|---|--------|---------|-------------------|
| 1 | P1: Xung đột encoding base/template | 🔴 Cao | Chuyển tất cả templates sang tiếng Việt CÓ DẤU, hoặc loại bỏ base_sys và tích hợp rules vào templates |
| 2 | P4: Non-streaming thiếu validation | 🔴 Cao | Copy validation/retry logic từ streaming sang `/ask` endpoint |
| 3 | P3: Duplicate rules | 🟡 TB | Loại bỏ duplicate — giữ rules trong 1 nơi duy nhất (nên là templates) |
| 4 | P5: Intent → template wiring | 🟡 TB | Wire `intent_classifier.classify().prompt_template` vào `_build_prompts()` |
| 5 | P2: Prompt quá dài | 🟡 TB | Consolidate base_sys + template_sys thành 1 prompt ngắn gọn hơn |
| 6 | P6: Vi-Qwen template quá specific | 🟢 Thấp | Generic hóa instructions trong user prompt |
| 7 | P8: Hallucination detection | 🟢 Thấp | Thêm factual grounding check (tradeoff perf) |
| 8 | Nâng MAX_CONTEXT_TOKENS | 🟢 Thấp | Tăng từ 2560 → 4096 nếu dùng model ≥3B |

---

## 6. Kết Luận

**Tổng thể: Prompt system được thiết kế tốt cho domain pháp luật/quy chế HVHQ**, đặc biệt:
- Anti-hallucination rules chặt chẽ
- Citation enforcement nhất quán
- Source filtering theo role/rank thông minh
- Retry/fallback mechanism cho streaming

**Vấn đề chính cần giải quyết:**
1. **Đồng nhất ngôn ngữ** prompt (có dấu vs không dấu) — ảnh hưởng trực tiếp quality
2. **Parity giữa streaming/non-streaming** — 2 endpoints cho chất lượng khác nhau
3. **Giảm redundancy** — prompt dài và trùng lặp, lãng phí context window

---

## Unresolved Questions

1. **Vi-Qwen2-RAG**: Template được fine-tune theo format AITeamVN — khi chuyển sang model khác (Qwen2.5), format này có còn optimal?
2. **CRAG + RAG Fusion**: Cả 2 đều `False` by default — đã test chưa? Có cải thiện quality đáng kể?
3. **Conversation memory** (max 5 turns): History format hiện tại có optimal cho model nhỏ không? Nhiều turn có overwhelm context?
4. `validate_citations_against_query()` tồn tại nhưng không thấy gọi — intentional hay miss?
