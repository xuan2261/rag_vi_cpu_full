# Diagnostic Report: Chất lượng câu trả lời "điều kiện giảng viên chính"

**Session:** `debug_1774152537722` | **Date:** 2026-03-22 | **Duration:** 39.4s

---

## 1. Tóm tắt vấn đề

**Câu hỏi:** "điều kiện giảng viên chính là gì?"

| Tiêu chí | Câu trả lời hiện tại (LLM) | Câu trả lời mong đợi |
|-----------|---------------------------|----------------------|
| Bằng cấp | ✅ Có nhưng DÀI (copy nguyên văn) | Ngắn gọn, đủ ý |
| Thời gian giữ ngạch | ✅ Có | ✅ Có |
| Ngoại ngữ | ✅ Có nhưng nói bậc 2 (Điều 26) | Nên nói bậc 3 (Điều 17) |
| **Thành tích chuyên môn** | ❌ **THIẾU HOÀN TOÀN** | ✅ Có đầy đủ |
| **CNTT** | ❌ Thiếu | Tùy loại trường |
| Độ dài | ~1067 ký tự (dài, verbose) | Ngắn gọn, cô đọng |
| Trích dẫn [n] | ❌ Không có trích dẫn [n] | Cần có |

### Kết luận chính
**Câu trả lời DÀI nhưng THIẾU Ý**: Model copy nguyên văn 3 mục (bằng cấp, thời gian, ngoại ngữ) nhưng **BỎ SÓT hoàn toàn mục "Thành tích hoạt động chuyên môn"** (d) — là mục quan trọng nhất.

---

## 2. Phân tích Pipeline từng bước

### 2.1 Query Preprocessing ✅ OK
```
query: "điều kiện giảng viên chính là gì?"
augmented_query: "...điều kiện yêu cầu tối thiểu tiêu chuẩn cần có...giảng viên chính"
effective_pool: 80 / total_chunks: 100
```
- Query augmentation tốt, thêm đúng synonym

### 2.2 Hybrid Search ✅ OK (phần lớn)
```
fusion_alpha: 0.85 (FAISS dominant)
bm25_boost: 0.5
total_candidates: 90
```
- Top candidate: chunk 24 (Điều 26 - GV chính trường CĐ) — score 2.73
- Chunk 21 (Điều 23 - GV chính trường SQ/ĐH) — score 2.18
- **BM25 boost tốt**, keyword match "giảng viên chính" rõ ràng

### 2.3 Reranking ⚠️ CẦN XEM XÉT
```
input: 15 passages → output: 11 passages
reranker: FlagEmbedding (BGE)
time: 7.6s
```

**Top reranked passages (score):**
| # | Điều | Nội dung | Rerank Score | Vấn đề |
|---|------|----------|-------------|--------|
| 1 | **Điều 26** | GV chính trường **cao đẳng** | 0.972 | Đúng "giảng viên chính" nhưng cho CĐ |
| 2 | **Điều 17** | GV chính **Học viện Quốc phòng** | 0.968 | ✅ Đúng nhất cho HVHQ |
| 3 | Điều 32 | GV chính trường **trung cấp** | 0.941 | Nói "giáo viên chính" |
| 4 | ? | ? | 0.920 | ? |
| 5 | Điều 31 | Giáo viên trường **trung cấp** | 0.479 | Không liên quan |
| 6 | Điều 22 | Giảng viên (không phải "chính") trường SQ/ĐH | 0.740 | Sai rank |

**Vấn đề:**
1. **Context chứa NHIỀU điều luật tương tự** (Điều 17, 23, 26, 32) về "giảng viên/giáo viên chính" cho các loại trường khác nhau
2. **Chunk Điều 26 (trường CĐ) xếp #1** nhưng Điều 17 (HVQP) mới phù hợp nhất cho HVHQ
3. Reranker chỉ xét semantic similarity, KHÔNG phân biệt được "loại trường"

### 2.4 Context Filtering ⚠️ LỌC CHƯA ĐỦ TỐT
- `filter_context_by_query_intent()` phát hiện `role=giang_vien`, `rank=chinh`
- **Lọc đúng** role/rank, nhưng **KHÔNG lọc theo loại trường** (HVQP vs CĐ vs trung cấp)
- Kết quả: vẫn đưa 5 chunks lẫn lộn nhiều điều luật vào context

### 2.5 Context Formatting ⚠️ PASSAGE COMPRESSION CẮT MẤT NỘI DUNG
```
context_length: 5893 chars
MAX_PASSAGE_CHARS: 1200
MAX_CONTEXT_TOKENS: 2560
```

**Đây là ROOT CAUSE chính:**
- Điều 26 có **~3500 ký tự** (rất dài, gồm 4 mục: a) bằng cấp, b) thời gian, c) ngoại ngữ, d) thành tích)
- `compress_passage(text, max_chars=1200)` cắt xuống **1200 ký tự**
- Hàm `_find_structured_section()` tìm được phần structured (a/b/c/d) và giữ lại
- Nhưng **budget chỉ 1200 chars → MỤC d) THÀNH TÍCH BỊ CẮT BỎ** vì nằm cuối passage
- LLM chỉ thấy a) bằng cấp, b) thời gian, c) ngoại ngữ → trả lời thiếu d)

### 2.6 LLM Generation ⚠️ MODEL LIMITATIONS
```
model: vi-qwen2-1.5b-rag-q4_k_m.gguf (1.5B params, Q4)
temperature: 0.1
max_tokens: 800
generation_time: 30.6s
tokens_used: 346
answer_length: 1067 chars
```

**Vấn đề:**
1. Model 1.5B **copy nguyên văn** thay vì tóm tắt cô đọng (dù prompt yêu cầu "CÔ ĐỌNG")
2. **Không có trích dẫn [n]** dù prompt yêu cầu
3. **Không phân biệt** được điều luật nào phù hợp nhất (trộn lẫn Điều 17 và 26)
4. Mục "Nếu chưa đủ 06 năm..." lấy từ Điều 26 (tiểu đoàn) thay vì Điều 17 (sư đoàn) → **sai thông tin**

---

## 3. Root Cause Analysis

### RC1: 🔴 Context Compression cắt mất mục "Thành tích" (CRITICAL)
- **File:** `core/context.py` → `compress_passage()`
- **Nguyên nhân:** `MAX_PASSAGE_CHARS=1200` quá thấp cho điều luật dài (~3500 chars) có 4+ mục structured
- Hàm giữ header + structured section nhưng budget không đủ cho toàn bộ 4 mục a/b/c/d
- **Mục d) "Thành tích hoạt động chuyên môn"** luôn bị cắt vì nằm cuối

### RC2: 🟡 Thiếu lọc theo "loại trường" (HIGH)
- **File:** `core/context.py` → `filter_context_by_query_intent()`
- Lọc đúng role (giang_vien) + rank (chinh) nhưng **không disambiguate** giữa các loại trường
- 5 chunks từ 5 điều luật khác nhau (Điều 17, 22, 23, 26, 31/32) → model bị confuse

### RC3: 🟡 Prompt chưa đủ mạnh cho model 1.5B (HIGH)
- **File:** `prompts/templates.yaml` → `qa_vi_qwen_rag`
- Prompt nói "liệt kê ĐẦY ĐỦ TẤT CẢ các MỤC" nhưng model 1.5B:
  - Không follow instruction đủ mạnh
  - Copy nguyên văn thay vì tóm tắt
  - Không thêm trích dẫn [n]
- **Model 1.5B cần prompt CỤ THỂ hơn**, ví dụ liệt kê tên các mục cần có

### RC4: 🟢 max_tokens=800 hợp lý nhưng model sử dụng không hiệu quả (LOW)
- 346/800 tokens → model dừng sớm (bỏ mục thành tích) không phải vì hết quota
- Nguyên nhân chính là context bị cắt → model không thấy mục d)

---

## 4. Đề xuất sửa chữa (theo thứ tự ưu tiên)

### Fix 1: 🔴 Tăng MAX_PASSAGE_CHARS cho legal articles (CRITICAL)
**File:** `core/config_values.py` + `core/context.py`

**Vấn đề:** Điều luật pháp lý có cấu trúc a/b/c/d dài 3000-4000 chars, compress xuống 1200 mất mục cuối.

**Giải pháp:**
```python
# Option A: Tăng MAX_PASSAGE_CHARS lên 2000-2500
MAX_PASSAGE_CHARS = 2000  # Thay vì 1200

# Option B (tốt hơn): Dynamic max_chars theo chunk_type
def compress_passage(text, max_chars=1200, chunk_type=None):
    # Legal articles with structured sections need more space
    if chunk_type == "article" and _find_structured_section(text) > 0:
        max_chars = max(max_chars, 2500)  # Ensure enough for all sections
    ...
```

**Đồng thời tăng MAX_CONTEXT_TOKENS:**
```python
MAX_CONTEXT_TOKENS = 3500  # Thay vì 2560, model 1.5B context window=4096
```

### Fix 2: 🟡 Cải thiện Context Filtering — chọn điều luật phù hợp nhất
**File:** `core/context.py` → `filter_context_by_query_intent()`

**Giải pháp:** Khi detect nhiều điều luật cùng role+rank, ưu tiên:
1. Điều luật cho **Học viện** (HVHQ context) nếu có
2. Điều luật **tổng quát nhất** (số Điều nhỏ nhất)
3. Giảm từ 5 chunks → 2-3 chunks FOCUSED thay vì 5 chunks DIVERSE

```python
# Trong filter_context_by_query_intent, thêm logic:
if len(filtered_items) > 3 and all same role+rank:
    # Ưu tiên: "học viện" > "đại học/sĩ quan" > "cao đẳng" > "trung cấp"
    # Hoặc: ưu tiên article_number nhỏ nhất (tổng quát)
    filtered_items = _select_best_matching_articles(filtered_items, query)
```

### Fix 3: 🟡 Cải thiện Prompt Template cho Vi-Qwen2 1.5B
**File:** `prompts/templates.yaml` → `qa_vi_qwen_rag`

**Vấn đề:** Prompt quá trừu tượng cho model 1.5B. Cần explicit hơn.

**Đề xuất sửa `system` prompt:**
```yaml
qa_vi_qwen_rag:
  system: |
    Bạn là trợ lí tra cứu tài liệu Học viện Hải quân.
    CHỈ dùng thông tin trong ngữ cảnh. KHÔNG bịa, KHÔNG suy diễn.

    QUY TẮC TRẢ LỜI:
    1. TÓM TẮT cô đọng, KHÔNG copy nguyên văn dài dòng
    2. Mỗi MỤC trên 1 dòng, có [n] trích dẫn nguồn cuối ý
    3. Khi hỏi về điều kiện → PHẢI liệt kê ĐỦ: bằng cấp, thời gian, ngoại ngữ, thành tích, CNTT
    4. Nếu có NHIỀU điều luật → chọn điều PHÙ HỢP NHẤT, ghi rõ áp dụng cho đơn vị nào
    5. CẤM: mở đầu "Dựa trên...", câu kết thừa, copy nguyên văn
```

**Đề xuất sửa `user` prompt:**
```yaml
  user: |
    Tóm tắt CÔ ĐỌNG. PHẢI liệt kê ĐẦY ĐỦ TẤT CẢ mục: bằng cấp, thời gian giữ ngạch, ngoại ngữ, thành tích chuyên môn, CNTT (nếu có).
    Mỗi mục 1-2 dòng, có [n] trích dẫn. KHÔNG copy nguyên văn.
    Nếu nhiều điều luật → chọn điều phù hợp nhất, ghi áp dụng cho ai.

    ### Ngữ cảnh :
    {context}

    ### Câu hỏi :
    {question}

    ### Trả lời :
```

### Fix 4: 🟢 Giảm top_k hoặc thêm diversity penalty
**File:** `routes/ask.py` → `_do_retrieval()`

**Hiện tại:** `top_k=5` nhưng 5 chunks đều là "giảng viên chính" từ các điều khác nhau → dư thừa
**Đề xuất:** Khi detect cùng chủ đề → giảm xuống 2-3 chunks, dành budget cho chi tiết hơn

---

## 5. Impact Analysis

| Fix | Effort | Impact | Risk |
|-----|--------|--------|------|
| Fix 1: Tăng MAX_PASSAGE_CHARS | Thấp (config change) | **Cao** — giữ đủ structured content | Thấp — chỉ tăng context length |
| Fix 2: Smart article selection | Trung bình | **Cao** — giảm noise cho LLM | Trung bình — cần test nhiều query |
| Fix 3: Cải thiện prompt | Thấp (YAML edit) | **Cao** — model follow instructions tốt hơn | Thấp — hot-reload |
| Fix 4: Giảm top_k adaptive | Trung bình | Trung bình | Trung bình |

---

## 6. Khuyến nghị thực hiện

### Giai đoạn 1 (Quick wins):
1. **Tăng `MAX_PASSAGE_CHARS` → 2000** trong `config_values.py`
2. **Tăng `MAX_CONTEXT_TOKENS` → 3500** (model 1.5B context window cho phép)
3. **Sửa prompt `qa_vi_qwen_rag`** trong `templates.yaml` (explicit hơn về liệt kê đầy đủ mục)

### Giai đoạn 2 (Structural):
4. **Dynamic compression** theo `chunk_type` — legal articles cần nhiều space hơn
5. **Smart article dedup** — khi nhiều điều luật cùng chủ đề, chọn phù hợp nhất

### Giai đoạn 3 (Advanced):
6. **Context selection by institution type** — filter theo loại trường nếu query/KB cho biết
7. **Answer validation** — post-check xem câu trả lời có thiếu mục nào không

---

## Unresolved Questions
1. KB "chucdanh" phục vụ chủ yếu cho HVHQ hay tất cả loại trường? (ảnh hưởng Fix 2)
2. Model Vi-Qwen2 1.5B có context window bao nhiêu? (mặc định Qwen2 = 4096, cần confirm để set MAX_CONTEXT_TOKENS an toàn)
3. Câu trả lời "mong đợi" user cung cấp cũng có vấn đề (nói "bậc 3" từ Điều 17 HVQP, nhưng Điều 26 CĐ chỉ cần "bậc 2") — cần xác định scope cho đúng
