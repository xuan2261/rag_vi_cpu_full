# Phân tích Dự án RAG Học viện Hải quân (rag_vi_cpu_full)

# các lệnh để chạy là:
# .\.venv\Scripts\Activate.ps1
# python index_and_run.py

## 1. Tổng quan

Đây là hệ thống **RAG (Retrieval-Augmented Generation)** cho Học viện Hải quân Việt Nam, cho phép hỏi đáp dựa trên tài liệu nội bộ (quy chế, quy định, tiêu chuẩn chức danh...).

**Đặc điểm chính:**
- Chạy offline trên CPU (không cần GPU)
- Hỗ trợ tiếng Việt với các mô hình embedding và LLM tối ưu
- Web interface đơn giản, dễ sử dụng

---

## 2. Cấu trúc thư mục

```
rag_vi_cpu_full/
├── index_and_run.py          # File chính (~4000 dòng) - chứa toàn bộ logic
├── server_integration.py     # Mở rộng routes (streaming)
├── streaming_llama.py        # Logic streaming response
├── system_prompt_vi_v5.txt   # System prompt cho LLM
├── static/
│   ├── index.html            # Giao diện chat chính
│   ├── analytics.html        # Dashboard thống kê
│   └── rag_debug_dashboard.html  # Debug dashboard
├── models/
│   ├── embedding/            # Mô hình embedding (vietnamese-bi-encoder, e5-small)
│   ├── reranker/             # Mô hình reranker (bge-reranker-v2-m3)
│   └── llm/                  # Mô hình LLM GGUF (Qwen, Arcee-VyLinh)
├── index/
│   └── <kb_name>/            # Mỗi knowledge base
│       ├── regulations.faiss # FAISS index
│       ├── metadata.json     # Metadata chunks
│       └── documents/        # Tài liệu gốc
└── logs/                     # Log files
```

---

## 3. Luồng xử lý chính

```
[User Question]
       ↓
[1. Query Preprocessing]
   - Normalize text
   - Detect role (giảng viên, nghiên cứu viên, kỹ sư...)
   - Expand query (thêm từ đồng nghĩa, từ liên quan)
       ↓
[2. Hybrid Retrieval]
   - FAISS (dense search) - 85% weight
   - BM25 (sparse search) - 15% weight
   - Role-based filtering
       ↓
[3. Reranking]
   - Cross-encoder reranker (bge-reranker-v2-m3)
   - Score threshold filtering (min 0.15)
       ↓
[4. Context Reordering]
   - "Lost in the Middle" mitigation
   - Quan trọng nhất ở đầu và cuối
       ↓
[5. LLM Generation]
   - System prompt + Context + Question
   - Temperature: 0.1 (factual)
   - Max tokens: 1200
       ↓
[6. Post-processing]
   - Clean response text
   - Extract citations
       ↓
[Answer + Citations]
```

---

## 4. Các thành phần quan trọng

### 4.1 Document Indexing
- **Chunking:** `legal_chunk()` - chunk theo cấu trúc văn bản pháp quy (Điều, Khoản, Điểm)
- **Embedding:** SentenceTransformer (vietnamese-bi-encoder hoặc e5-small)
- **Storage:** FAISS index + metadata.json

### 4.2 Retrieval Pipeline
| Component | Function | Line |
|-----------|----------|------|
| `hybrid_search()` | FAISS + BM25 fusion | ~1216 |
| `rerank_passages()` | Cross-encoder reranking | ~1389 |
| `reorder_context()` | Context reordering | ~1187 |
| `multi_hop_context()` | Multi-hop cho câu hỏi phức tạp | ~1662 |

### 4.3 Query Enhancement
| Component | Function | Line |
|-----------|----------|------|
| `detect_role_from_query()` | Nhận diện vai trò (GV, NCV, KS) | ~1029 |
| `expand_query()` | Mở rộng query với từ đồng nghĩa | ~1050 |
| `decompose_query()` | Tách câu hỏi phức tạp | ~1662 |

### 4.4 API Endpoints
| Endpoint | Method | Mô tả |
|----------|--------|-------|
| `/` | GET | Giao diện chat |
| `/ask` | POST | Hỏi đáp (non-streaming) |
| `/ask/stream` | POST | Hỏi đáp (streaming SSE) |
| `/kbs` | GET/POST | Quản lý knowledge bases |
| `/upload` | POST | Upload tài liệu |
| `/build-index` | POST | Build lại index |

---

## 5. Cấu hình quan trọng

```python
# Retrieval
CHUNK_SIZE = 1000-2000 chars
TOP_K = 5 (default)
ALPHA = 0.85  # FAISS weight in hybrid search
MIN_RERANK_SCORE = 0.15

# LLM
TEMPERATURE = 0.1
MAX_TOKENS = 1200
MODEL = "Qwen2.5-1.5B" hoặc "Arcee-VyLinh"
```

---

## 6. Điểm mạnh

1. **Hybrid Search:** Kết hợp semantic (FAISS) + keyword (BM25)
2. **Role Detection:** Tự động nhận diện loại câu hỏi về chức danh
3. **Legal-aware Chunking:** Chunk theo cấu trúc văn bản pháp quy
4. **Reranking:** Cross-encoder để cải thiện độ chính xác
5. **Citation Tracking:** Trích dẫn nguồn rõ ràng

---

## 7. Điểm cần cải thiện

1. **Retrieval filtering:** Đôi khi lấy nguồn sai chủ đề (VD: "cao cấp" thay vì "chính")
2. **Code organization:** File index_and_run.py quá lớn (~4000 dòng), cần tách module
3. **Table rendering:** Bảng markdown không render đúng trên web
4. **Prompt compliance:** LLM đôi khi không tuân thủ format trong prompt

---

## 8. CHI TIẾT RETRIEVAL PIPELINE

### 8.1 Query Enhancement (line 1029-1101)

```python
# Luồng xử lý query
query → detect_role_from_query() → expand_query() → hybrid_search()
```

**Role Detection** (`detect_role_from_query`, line 1029):
```python
ROLE_KEYWORDS = {
    "giang_vien": ["giảng viên", "giảng dạy", "giáo viên", "giáo sư"...],
    "nghien_cuu": ["nghiên cứu viên", "ncv", "nghiên cứu"...],
    "ky_su": ["kỹ sư", "kỹ thuật", "công nghệ"...]
}
```

**Query Expansion** (`expand_query`, line 1050):
1. Intent detection → thêm từ khóa theo ý định (điều kiện, quy trình...)
2. EDU_EXPANSIONS → mở rộng thuật ngữ giáo dục
3. ROLE_EXPANSIONS → thêm từ đồng nghĩa theo role

### 8.2 Hybrid Search (line 1216-1382)

```python
def hybrid_search(query, index, bm25, chunks, emb_model, top_k=5,
                  pool=60, alpha=0.9, bm25_boost=0.7):
```

**Các bước:**
1. **FAISS Search**: `index.search(q_emb, pool)` → top candidates
2. **BM25 Search**: `bm25.get_scores(tokenize_vi(query))` → keyword matches
3. **Score Normalization**: Min-max normalize cả 2
4. **Hybrid Fusion**: `score = alpha * faiss + (1-alpha) * bm25_boost * bm25`
5. **Role Filtering**: Ưu tiên chunks khớp role + rank

**Role Filtering Logic (line 1315-1356):**
```python
if expected_role:
    # perfect_matches: khớp cả role + rank (VD: giảng viên + chính)
    # role_matches: chỉ khớp role
    # other_candidates: không khớp
    final = perfect_matches + role_matches + other_candidates
```

### 8.3 Reranking (line 1389-1449)

```python
def rerank_passages(query, passages, top_k=5, min_score=0.15):
```

- **Model**: `FlagReranker` (bge-reranker-v2-m3)
- **Threshold**: passages có score < 0.15 bị loại bỏ
- **Output**: Top-K passages với `rerank_score`

### 8.4 Context Reordering (line 1187-1210)

```python
def reorder_context(items):
    # Chống hiệu ứng "Lost in the Middle"
    # [best] + [rest...] + [second_best]
```

---

## 9. CHI TIẾT LLM GENERATION

### 9.1 Legal Chunking (line 715-814)

**2 phương pháp:**

1. `legal_chunk_article_based()` (line 715):
   - Chia theo "Điều X."
   - Mỗi Điều = 1 chunk

2. `legal_chunk()` (line 778):
   - Section-aware chunking
   - Thêm role/rank metadata
   - `detect_role_rank_from_chunk()` để gán metadata

**Metadata của mỗi chunk:**
```python
meta = {
    "source": path,           # Đường dẫn file
    "order": order,           # Thứ tự chunk
    "role": chunk_role,       # giang_vien, nghien_cuu, ky_su, khac
    "rank": chunk_rank,       # chinh, cao_cap, None
    "article": "Điều 20...",  # Tiêu đề điều
    "text": normalized_text
}
```

### 9.2 API Ask (line 3396-3600)

**Luồng xử lý:**
```
1. Load models (LLM + Embedding)
2. Check canonical QA (câu trả lời có sẵn)
3. Retrieval:
   - Standard: hybrid_search() → rerank_passages() → reorder_context()
   - Multi-hop: decompose_query() → search từng phần → merge
4. Format context: format_context_with_token_limit()
5. Build prompts:
   - SYSTEM_PROMPT (từ system_prompt_vi_v5.txt)
   - user_prompt (context + question + yêu cầu bắt buộc)
6. LLM generation:
   temperature=0.1, max_tokens=1200, top_p=0.9
7. Clean response: clean_response_text()
8. Return: {answer, citations, mode}
```

**User Prompt Template (line 3539-3550):**
```
[THÔNG TIN THAM KHẢO]
{context}

[CÂU HỎI]
{question}

[YÊU CẦU BẮT BUỘC]
1. CHỈ trả lời thông tin về đối tượng được hỏi...
2. KHÔNG dùng markdown CODE BLOCK
3. Xuống dòng cho mỗi ý...
4. Luôn có trích dẫn [n]
```

### 9.3 LLM Parameters

```python
llm.create_chat_completion(
    temperature=0.1,     # Rất thấp để consistent
    max_tokens=1200,     # Giới hạn output
    top_p=0.9,           # Focus high probability
    repeat_penalty=1.05, # Giảm lặp lại
    stream=False
)
```

---

## 10. CHI TIẾT WEB INTERFACE

### 10.1 API Endpoints (index_and_run.py)

| Endpoint | Method | Mô tả | Line |
|----------|--------|-------|------|
| `/` | GET | Serve index.html | - |
| `/ask` | POST | RAG Q&A (non-streaming) | 3396 |
| `/ask/stream` | POST | RAG Q&A (SSE streaming) | 3201 |
| `/kbs` | GET | List knowledge bases | - |
| `/kbs` | POST | Create KB | - |
| `/upload` | POST | Upload documents | - |
| `/build-index` | POST | Rebuild index | - |

### 10.2 Frontend Architecture (static/index.html)

**Libraries:**
- `marked.js`: Markdown → HTML
- `Chart.js`: Analytics charts

**Key Functions:**

| Function | Line | Mô tả |
|----------|------|-------|
| `sendMessage()` | ~2359 | Gửi câu hỏi đến /ask |
| `createMessage()` | ~1832 | Tạo message bubble |
| `formatAssistantAnswer()` | 1879 | Format markdown + citations |
| `highlightCitation()` | 2036 | Highlight citation khi click |

### 10.3 Citation Rendering (line 1879-1961)

**Luồng xử lý:**
```javascript
1. Nhận answer + citations từ API
2. marked.parse(content) → HTML
3. Regex replace [n] → <span class="citation-ref" onclick="highlightCitation(n)">[n]</span>
4. Thêm citations container với title + source
5. highlightCitation(n) → scroll + highlight nguồn tương ứng
```

**Citation HTML Structure:**
```html
<div class="message-bubble">
  <div class="answer-content">
    ...text với <span class="citation-ref">[1]</span>...
  </div>
</div>
<div class="citations">
  <span class="citation" data-citation-id="1">[1] Điều 20... · TieuChuanChucDanh</span>
</div>
```

### 10.4 Markdown Rendering

**Cấu hình marked.js (line 1889-1895):**
```javascript
marked.setOptions({
  breaks: true,      // \n → <br>
  gfm: true,         // GitHub Flavored Markdown
  headerIds: false,
  mangle: false
});
```

**Post-processing:**
- Highlight Vietnamese terms (Giảng viên, Thạc sĩ...)
- Format legal refs (Điều, Khoản, Phụ lục)
- Fix stuck list items

---

## 11. VẤN ĐỀ ĐÃ NHẬN DIỆN

| # | Vấn đề | File | Line | Mô tả |
|---|--------|------|------|-------|
| 1 | Retrieval sai nguồn | index_and_run.py | 1315-1356 | Role filtering chưa đủ chặt, "cao cấp" được lấy khi hỏi "chính" |
| 2 | Bảng không render | static/index.html | 1879 | marked.js cần thêm config cho tables |
| 3 | Meta-text đầu câu | system_prompt_vi_v5.txt | - | LLM đôi khi thêm "Tôi sẽ..." |
| 4 | Câu kết thừa | system_prompt_vi_v5.txt | - | "Điều kiện cụ thể sẽ..." |

---

## 12. Files cần đọc để hiểu sâu

| Priority | File | Nội dung | Lines quan trọng |
|----------|------|----------|------------------|
| 1 | `index_and_run.py` | Toàn bộ logic RAG | 1029-1449, 3396-3600 |
| 2 | `system_prompt_vi_v5.txt` | Prompt hướng dẫn LLM | Toàn bộ |
| 3 | `static/index.html` | Frontend + citation | 1879-2049 |
| 4 | `streaming_llama.py` | Streaming logic | - |
| 5 | `rag_logger.py` | Logging system | - |
| 6 | `kb_manager.py` | KB management | - |
