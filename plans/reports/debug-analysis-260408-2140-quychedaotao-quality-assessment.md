# Phân tích chất lượng RAG — KB quychedaotao

**Date:** 2026-04-08 | **Sessions:** 10 (4 chucdanh + 6 quychedaotao) | **Model:** vi-qwen2-1.5b-rag-q4_k_m

---

## 1. Tổng quan Pipeline

```
Query → Normalize → Augment synonyms → Hybrid Search (FAISS+BM25, pool=79 chunks)
  → Rerank (BGE, 15→3-6 passages) → Context Format → LLM Generate → Response
```

**Metrics trung bình (6 query quychedaotao):**

| Metric | Min | Max | Avg |
|--------|-----|-----|-----|
| Total time | 14.4s | 37.6s | 22.9s |
| Rerank time | 4.8s | 7.0s | 6.1s |
| LLM gen time | 6.2s | 30.5s | 15.8s |
| Answer length | 104 | 1999 chars | 767 chars |
| Passages kept | 3 | 6 | 3.7 |
| Tok/s | 5.8 | 19.6 | 12.5 |
| TTFT | 3.4s | 7.8s | 5.2s |

---

## 2. Đánh giá từng câu hỏi

### Q1: "khi nào phải học lại?" ⭐ 7/10
- **Retrieval:** Điều 15, 9, 7 — đúng trọng tâm
- **Answer:** Đúng nội dung nhưng mở đầu bằng thông tin phụ (thi bù) trước khi vào trọng tâm (học lại)
- **Issue:** LLM nên trả lời trực tiếp "khi nào phải học lại" trước, thay vì bắt đầu bằng quy định thi bù

### Q2: "khi nào thì phải thi lại?" ⭐ 8/10
- **Retrieval:** Điều 9 (score 0.612) — đúng trọng tâm
- **Answer:** Ngắn gọn, 2 điều kiện rõ ràng. Trích dẫn "Điều 9.1, 9.2" — format trích dẫn không chuẩn [n]
- **Issue nhỏ:** Format citation "Điều 9.1" thay vì dùng [1] theo prompt instruction

### Q3: "kết quả thế nào thì được xếp loại khá?" ⭐ 9/10
- **Retrieval:** Passage chứa đúng "Loại khá: Từ 7,00 đến 7,99 điểm" (score 0.428)
- **Answer:** "7,00 đến 7,99 điểm" — CHÍNH XÁC, cô đọng
- **Issue:** Citation [1] trỏ "Điều 10. Ngân hàng đề thi" — title gây nhầm lẫn vì nội dung thực ra nằm trong sub-section "Xếp loại kết quả học tập" nhưng chunking kế thừa title cha
- **Root cause:** PDF structure — mục "Xếp loại kết quả học tập" nằm GIỮA Điều 10 và Điều 14, không có heading Điều riêng

### Q4: "khi nào được công nhận tốt nghiệp?" ⭐ 6/10
- **Retrieval:** Điều 29 (score 0.91) — XUẤT SẮC
- **Answer:** 1999 chars — QUÁ DÀI, liệt kê toàn bộ quy trình + điều kiện + ngoại lệ
- **Issue chính:** LLM không tuân thủ "trả lời ngắn gọn, trọng tâm". Câu hỏi "khi nào" chỉ cần điều kiện, không cần quy trình xét tốt nghiệp
- **Đề xuất:** Prompt cần ràng buộc max length hoặc force concise hơn

### Q5: "chức trách, nhiệm vụ trưởng phòng đào tạo?" ⭐ 5/10
- **Retrieval:** Điều 44 (score 0.994), Điều 48 (score 0.965) — cả hai đều CỰC KỲ relevant
- **Answer:** CHỈ trả lời về Điều 44 (kiểm tra GD&ĐT), THIẾU HOÀN TOÀN Điều 48 (nhiệm vụ tổ chức đào tạo)
- **Issue chính:** LLM chỉ tham khảo passage [2] (Điều 44) mà bỏ qua passage [1] (Điều 48) dù passage [1] có score CAO HƠN (0.965 vs 0.994)
- **Root cause phỏng đoán:** Context formatting đặt Điều 44 ở vị trí [2] nên LLM chú ý hơn? Hoặc Điều 48 quá dài (784 chars) bị compress mất thông tin?

### Q6: "nhiệm vụ của giảng viên?" ⭐ 9/10
- **Retrieval:** Điều 49 (score 0.999) — PERFECT
- **Answer:** 8 nhiệm vụ cụ thể, có cấu trúc rõ ràng
- **Issue nhỏ:** Hơi dài (1359 chars) nhưng nội dung đầy đủ và chính xác

---

## 3. Vấn đề phát hiện

### P1: Article metadata rỗng (CRITICAL)
- **Hiện trạng:** Tất cả passages có `article=""` trong debug
- **Impact:** Citation hiện title gốc từ text thay vì metadata → gây nhầm lẫn khi sub-section có topic khác article cha
- **Fix đã áp dụng:** chunking.py extract `article` field, NHƯNG INDEX CHƯA REBUILD
- **Action:** Rebuild index quychedaotao

### P2: Chunking "Điều 10" chứa multiple topics (MEDIUM)
- **Hiện trạng:** "Điều 10. Ngân hàng đề thi" chứa sub-sections:
  - Ngân hàng đề thi (gốc)
  - Xếp loại kết quả học tập (mục 2)
  - Khuyến khích trong học tập (Điều 13)
  - Các danh hiệu (Điều 14)
- **Root cause:** PDF extract merge nhiều Điều liền nhau vì thiếu page break / heading rõ ràng
- **Impact:** Citation sai title, retrieval pha tạp

### P3: LLM đôi khi bỏ qua passages quan trọng (MEDIUM)
- **Biểu hiện:** Q5 - bỏ passage Điều 48 dù score 0.965
- **Phỏng đoán:** Context order hoặc passage length ảnh hưởng attention
- **Đề xuất:** Sắp xếp passages theo relevance score giảm dần trong context

### P4: Câu trả lời dài/ngắn thiếu nhất quán (LOW)
- **Biểu hiện:** Q4 = 1999 chars (quá dài), Q3 = 104 chars (vừa đủ)
- **Nguyên nhân:** Model 1.5B khó control output length
- **Đề xuất:** Thêm token limit mềm trong prompt: "Trả lời trong 3-5 câu"

### P5: Augmented query thêm synonym không cần thiết (LOW)
- **Biểu hiện:** "khi nào được công nhận tốt nghiệp?" → augmented thêm "bằng cấp thạc sĩ tiến sĩ" — hoàn toàn sai ngữ cảnh
- **Impact:** Có thể kéo passages không liên quan vào retrieval pool

---

## 4. So sánh trước/sau fix chunking

| Aspect | Trước fix | Sau fix (pending rebuild) |
|--------|-----------|--------------------------|
| article metadata | Trống | Filled từ heading |
| article_full | Có | Có |
| Large chunks | Tới 18K chars | Max ~3600 chars |
| Citation accuracy | Tên file gốc | Điều + title cụ thể |
| quychedaotao chunks | 36 | ~56 (ước tính) |

---

## 5. Đề xuất cải tiến (Priority order)

### Immediate (cần làm ngay)
1. **Rebuild index quychedaotao** — apply fix chunking đã commit
2. **Verify article metadata** sau rebuild — chạy query kiểm tra citation

### Short-term
3. ~~**Fix context ordering**~~ ✅ DONE — Chuyển từ "Lost in the Middle" sang simple descending order. Model 1.5B có attention span hạn chế, best passage đầu tiên giúp LLM tập trung.
4. ~~**Fix query augmentation**~~ ✅ DONE — Xóa "tốt nghiệp" khỏi `bang_cap` intent (graduation ≠ degree). Query "công nhận tốt nghiệp" không còn bị thêm "bằng cấp thạc sĩ tiến sĩ".
5. ~~**Thêm soft length hint**~~ ✅ DONE — Thêm "Trả lời trong 2-5 câu. Nếu liệt kê thì tối đa 6 ý ngắn." vào cả system prompt base và Vi-Qwen2-RAG template.

### Medium-term
6. **Cải thiện PDF chunking** cho multi-topic articles — detect sub-headings trong body text
7. **Citation format enforcement** — post-process LLM output để đảm bảo format [n] nhất quán

---

## 6. Fixes Applied (Session 260408-2140)

| File | Change | Issue Fixed |
|------|--------|-------------|
| `utils/legal_utils.py:118` | Remove "tốt nghiệp" from `bang_cap` intent | P5: False augmentation "bằng cấp thạc sĩ tiến sĩ" on graduation queries |
| `core/search.py:118-139` | Replace "Lost in the Middle" with simple desc sort | P3: LLM ignoring high-score passages placed at end |
| `prompts/templates.yaml:248` | Add "Trả lời trong 2-5 câu" to qa_vi_qwen_rag | P4: Verbose answers (1999 chars) |
| `system_prompt_vi_v6.txt:9` | Add "Trả lời trong 2-5 câu" to base prompt | P4: Verbose answers |
| `tests/test_search.py:129-146` | Update reorder test for new sorting | Test alignment |

**Tests:** 364 passed, 0 failed

---

## 7. Câu hỏi chưa giải quyết

1. ~~Tại sao LLM bỏ qua passage score cao nhất (Q5)?~~ → Đã fix: "Lost in the Middle" đặt passage thứ 2 ở cuối, model nhỏ không đọc tới
2. Augmented query logic có nên disable cho quychedaotao (KB quy chế) vì synonym expansion có thể gây nhiễu?
