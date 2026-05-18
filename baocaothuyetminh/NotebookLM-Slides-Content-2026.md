# NỘI DUNG SLIDES — CUỘC THI SÁNG TẠO KH&CN HVHQ 2026
## Chatbot AI Hỏi Đáp Thông Minh Nội Bộ HVHQ

> File này chứa nội dung chi tiết, hình ảnh, sơ đồ cần có trong slides.
> Dùng để đưa lên NotebookLM tự tạo slides trình chiếu.

---

## SLIDE 1 — TRANG BÌA

**Tiêu đề chính:**
CHATBOT AI HỎI ĐÁP THÔNG MINH NỘI BỘ HVHQ

**Phụ đề:**
Hệ thống RAG tiếng Việt hoàn toàn Offline, chạy CPU
Hỗ trợ tra cứu thông tin trên mạng LAN tại Học viện Hải quân

**Cuộc thi:**
CUỘC THI SÁNG TẠO KH&CN CHO CÁN BỘ, GIẢNG VIÊN TRẺ VÀ HỌC VIÊN LẦN THỨ BA - NĂM 2026

**Tác giả:**
- Đại úy Bùi Thanh Xuân
- Đại úy Nguyễn Thế Anh
- Thiếu tá Hồ Thị Sương
- Khoa Kỹ thuật Cơ sở — Học viện Hải quân Việt Nam
- Lĩnh vực: Công nghệ thông tin

**Hình ảnh cần có:**
- Logo Học viện Hải quân (nếu có)
- Banner thiết kế chuyên nghiệp màu navy vàng
- Background trang bìa: gradient navy (#002664 → #00164A)

---

## SLIDE 2 — MỤC LỤC (AGENDA)

**Các phần trình bày:**

| # | Tiêu đề | Mô tả |
|---|---------|--------|
| 01 | Tính cấp thiết & Bối cảnh | Thực trạng tại Học viện Hải quân |
| 02 | Kiến trúc hệ thống tổng thể | 5 tầng phân lớp + Dependency Injection |
| 03 | RAG Pipeline 14 bước | Từ câu hỏi đến câu trả lời |
| 04 | Hybrid Search & Reranking | FAISS + BM25 + BGE Cross-encoder |
| 05 | Semantic Router & Pipelines | 5 pipeline chuyên biệt theo ý định |
| 06 | Demo hệ thống trực tiếp | Thực tế trên máy chủ |
| 07 | Điểm mới & Sáng tạo | 4 điểm mới, nhiều cải tiến |
| 08 | Hiệu quả & Triển khai | KPI, chi phí, lộ trình |

---

## SLIDE 3 — TÍNH CẤP THIẾT: BỐI CẢNH & THỰC TRẠNG

**Tiêu đề:** TÍNH CẤP THIẾT

**Nội dung chính:**

### Bối cảnh chính sách
- Nghị quyết số 52-NQ/TW của Bộ Chính trị về Cách mạng công nghiệp lần thứ tư
- Chuyển đổi số toàn quân mạnh mẽ
- Yêu cầu ứng dụng AI trong quản lý, đào tạo
- Bảo mật thông tin theo Luật Cơ yếu

### Thực trạng tại Học viện Hải quân
1. **Khối lượng tài liệu lớn:** Quy chế, nội quy, giáo trình, văn bản pháp quy lưu trữ phân tán, không có công cụ tra cứu thống nhất.
2. **Tra cứu thủ công kém hiệu quả:** Ctrl+F theo từ khóa — không hiểu ngữ nghĩa, phụ thuộc từ khóa chính xác, mất 15-30 phút/câu hỏi.
3. **Thiếu giải pháp AI phù hợp quân sự:** Yêu cầu bảo mật tuyệt đối: offline, không gửi dữ liệu ra ngoài, chạy trên phần cứng thông thường không GPU.
4. **Phụ thuộc nhân lực tư vấn:** Câu hỏi lặp đi lặp lại về quy định, thủ tục tạo gánh nặng cho đội ngũ cán bộ nghiệp vụ.

**Kết luận:** → Cần một giải pháp AI nội bộ, offline, CPU, tối ưu tiếng Việt, bảo mật tuyệt đối.

**Hình ảnh cần có:**
- Sơ đồ thực trạng: tài liệu phân tán → tra cứu thủ công → mất thời gian
- Icon cho mỗi vấn đề (folder, search, lock, person)

---

## SLIDE 4 — HẠN CHẾ CÁC GIẢI PHÁP HIỆN CÓ

**Tiêu đề:** HẠN CHẾ CÁC GIẢI PHÁP HIỆN CÓ

**Bảng so sánh:**

| Tiêu chí | ChatGPT | Gemini / Claude | HVHQ Chatbot AI |
|----------|---------|-----------------|-----------------|
| Yêu cầu Internet | Cần liên tục | Cần liên tục | Không cần ✅ |
| Kiến thức nội bộ | Không có | Không có | Có ✅ |
| Yêu cầu GPU | 8-24 GB VRAM | 8-24 GB VRAM | Không ✅ |
| Chất lượng tiếng Việt | Hạn chế | Hạn chế | Tối ưu ✅ |
| Cập nhật tri thức | Cần re-train | Cần re-train | Upload file ✅ |
| Trích dẫn nguồn | Không chính xác | Không chính xác | Chính xác ✅ |
| Bảo mật dữ liệu | Ra nước ngoài | Ra nước ngoài | 100% offline ✅ |

**Hình ảnh cần có:**
- Biểu đồ so sánh chi phí ước tính giữa các giải pháp
- Icon checkmark/x cho mỗi giải pháp

---

## SLIDE 5 — KIẾN TRÚC HỆ THỐNG TỔNG THỂ

**Tiêu đề:** KIẾN TRÚC HỆ THỐNG TỔNG THỂ

**Phụ đề:** 5 tầng phân lớp — Separation of Concerns

### 5 Tầng kiến trúc:

```
┌─────────────────────────────────────────────────────────────┐
│  TẦNG 1: GIAO DIỆN                                        │
│  index.html | Analytics Dashboard | Debug Dashboard         │
│  HTML/CSS/JS — Dark/Light Theme — Offline Libraries       │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  TẦNG 2: API GATEWAY                                      │
│  FastAPI — 14 routers — 66 endpoints                        │
│  ask.py | api_v1.py | analytics.py | knowledge_base.py     │
│  debug.py | prompts.py | system.py | models.py              │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  TẦNG 3: CORE ENGINE (30 modules Python)                   │
│  RAGConfig | RAGContext (DI) | search.py | cache.py        │
│  semantic_router.py | response_validator | conversation_   │
│  memory | prompt_manager | rag_debugger | rag_logger        │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  TẦNG 4: AI MODELS (~3.6 GB — chạy CPU)                   │
│  LLM: vi-qwen2-1.5b-rag (~941 MB)                         │
│  Embedding: vietnamese-bi-encoder (~517 MB)                │
│  Reranker: bge-reranker-v2-m3 (~1.5 GB)                   │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  TẦNG 5: DATA LAYER (lưu trữ nội bộ, không ra Internet)  │
│  FAISS Index | BM25 Index | Knowledge Bases (PDF/DOCX/TXT) │
│  Metadata JSON (Điều/Khoản/Trang)                         │
└─────────────────────────────────────────────────────────────┘
```

**Hình ảnh cần có:**
- Sơ đồ kiến trúc 5 tầng (xem file `diagrams_competition/architecture_overview.png`)
- Màu sắc: Navy (#002664) cho các tầng, Gold (#FFD700) cho tầng AI Models

---

## SLIDE 6 — RAG PIPELINE 14 BƯỚC

**Tiêu đề:** RAG PIPELINE — 14 BƯỚC XỬ LÝ

**Phụ đề:** Retrieval-Augmented Generation: Từ câu hỏi đến câu trả lời

### Luồng 14 bước:

```
[Câu hỏi người dùng]
        ↓
[Bước 1-2] Validate & Clean → Pydantic OWASP, ngăn XSS/Prompt injection
        ↓
[Bước 3] Session Memory → Tải tối đa 10 lượt, session tự hết hạn 30 phút
        ↓
[Bước 4] Semantic Router → Phân loại ý định → 5 pipeline chuyên biệt
        ↓
[Bước 5] Cache 4 Tầng → Exact → Semantic (≥0.88) → Embed LRU → Rerank LRU
        ↓ (Cache Hit → Trả lời ngay 5-50ms ✅)
[Bước 6] FAISS Search → top-50 semantic similarity (cosine)
[Bước 7] BM25 Search → top-50 keyword matching (song song)
        ↓
[Bước 8] RRF Fusion → HYBRID_ALPHA=0.85, BM25_BOOST=0.5
        ↓
[Bước 9] BGE Cross-encoder Reranker → top-15 passages
        ↓
[Bước 10-11] Context Format → Cắt theo CTX_LEN=16384, áp dụng Prompt Template YAML
        ↓
[Bước 12] LLM Generate → vi-qwen2-1.5b-rag, streaming SSE ~14 tok/s
        ↓
[Bước 13] Response Validator → Kiểm tra hallucination, trích dẫn, độ dài
        ↓
[Bước 14] Lưu & Trả kết quả → Conversation Memory + danh sách nguồn tài liệu
        ↓
[✅ Câu trả lời + Trích dẫn nguồn]
```

**Điểm nổi bật:**
- Cache 4 tầng bỏ qua 6-12 bước khi cache hit (ước tính 25-35% trường hợp)
- FAISS + BM25 chạy song song ThreadPoolExecutor 4 workers — giảm latency ~30%
- BGE Cross-encoder điểm 0.97-0.99 cho passage liên quan nhất

**Hình ảnh cần có:**
- Sơ đồ pipeline 14 bước (xem `diagrams_competition/rag_pipeline.png`)
- Highlight cache hit path

---

## SLIDE 7 — CHI TIẾT 14 BƯỚC RAG PIPELINE

**Tiêu đề:** CHI TIẾT 14 BƯỚC RAG PIPELINE

**Bảng chi tiết:**

| Bước | Tên | Mô tả |
|------|-----|-------|
| 1-2 | Xác thực đầu vào | Pydantic validator, ngăn XSS/Prompt injection theo OWASP |
| 3 | Lịch sử hội thoại | Tải tối đa 10 lượt, session tự hết hạn sau 30 phút |
| 4 | Semantic Router | Phân loại ý định → 5 pipeline chuyên biệt |
| 5 | Cache 4 tầng | Exact → Semantic (≥0.88) → Embed LRU → Rerank LRU |
| 6-7 | Hybrid Search song song | FAISS top-50 + BM25 top-50, ThreadPool 4 workers |
| 8-9 | RRF Fusion + Reranking | HYBRID_ALPHA=0.85 → BGE Cross-encoder top-15 |
| 10-11 | Định dạng ngữ cảnh | Cắt theo CTX_LEN=16384, prompt template YAML |
| 12 | Sinh câu trả lời | vi-qwen2-1.5b-rag, streaming SSE ~14 tok/s |
| 13 | Response Validator | Kiểm tra hallucination, trích dẫn, độ dài |
| 14 | Lưu & Trả kết quả | Conversation Memory + danh sách nguồn tài liệu |

**Hình ảnh cần có:**
- Bảng grid 3 cột × 4 hàng với màu navy xen kẽ

---

## SLIDE 8 — XÂY DỰNG KNOWLEDGE BASE

**Tiêu đề:** XÂY DỰNG KNOWLEDGE BASE

**Phụ đề:** Quy trình từ tài liệu thô → Index có thể truy vấn

### Quy trình:

```
[Tài liệu gốc: PDF / DOCX / TXT]
        ↓
[Trích xuất văn bản: PyMuPDF + python-docx]
        ↓
[Phân đoạn thông minh: legal_chunk_article_based]
  → Giữ nguyên cấu trúc Điều/Khoản/Điểm
        ↓
[Embedding: vietnamese-bi-encoder — 768 chiều vector]
        ↓
    ├──→ [FAISS Index: Semantic Search]
    └──→ [BM25 Index: Keyword Search]
        ↓
[Metadata JSON: Số Điều, Khoản, Trang, Nguồn]
        ↓
[✅ Knowledge Base sẵn sàng truy vấn]
```

### Điểm nổi bật:
- **legal_chunk_article_based**: Thuật toán phân đoạn đặc biệt cho văn bản pháp luật Việt Nam
- Hỗ trợ PDF, DOCX, TXT
- Metadata đầy đủ: Số điều, khoản, trang, nguồn
- Multi-KB độc lập (VD: chucdanh, noi_quy, ky_thuat)
- Hot-reload không restart server

**Hình ảnh cần có:**
- Sơ đồ quy trình xây dựng KB (xem `diagrams_competition/knowledge_base_build.png`)

---

## SLIDE 9 — HYBRID SEARCH & RERANKING

**Tiêu đề:** HYBRID SEARCH & RERANKING

**Phụ đề:** FAISS (semantic) + BM25 (keyword) + BGE Cross-encoder

### Luồng Hybrid Search:

```
[Câu hỏi người dùng]
    │
    ├──→ [Embedding: vietnamese-bi-encoder]
    │        ↓
    │    [FAISS Vector Search]
    │    Cosine Similarity
    │    Score: 0.58 – 0.64
    │    Top-50 candidates
    │
    ├──→ [BM25 Keyword Search]
    │    TF-IDF tiếng Việt
    │    Score: 19 – 24
    │    Top-50 candidates
    │
    ↓
[RRF Fusion]
HYBRID_ALPHA = 0.85
BM25_BOOST = 0.5
    ↓
[BGE Cross-encoder Reranker]
Score: 0.97 – 0.99 ✅
Top-15 passages
    ↓
[✅ Kết quả cuối cùng]
```

### Số liệu đo lường thực tế:

| Thành phần | Score | Mô tả |
|-----------|-------|--------|
| FAISS | 0.58 – 0.64 | Semantic similarity |
| BM25 | 19 – 24 | TF-IDF keyword |
| Reranker | 0.97 – 0.99 | Cross-encoder — rất cao |
| RRF Config | α = 0.85 | HYBRID_ALPHA |

**Hình ảnh cần có:**
- Sơ đồ Hybrid Search (xem `diagrams_competition/hybrid_search.png`)
- Biểu đồ cột so sánh FAISS vs BM25 scores

---

## SLIDE 10 — SEMANTIC ROUTER & 5 PIPELINES

**Tiêu đề:** SEMANTIC ROUTER & 5 PIPELINES CHUYÊN BIỆT

**Phụ đề:** Intent-based routing — tối ưu tham số theo từng loại câu hỏi

### Luồng Semantic Router:

```
[Câu hỏi người dùng]
        ↓
[Intent Classifier: Keyword + Semantic Similarity]
        ↓
    ├── "general"     → GeneralPipeline (qa_default, α=0.75, top_k=5)
    ├── "legal"       → LegalPipeline (qa_legal, α=0.70, top_k=8)
    ├── "technical"   → TechnicalPipeline (qa_technical, α=0.80, top_k=6)
    ├── "comparison"  → ComparisonPipeline (qa_comparison, α=0.75, top_k=10)
    └── "definition"  → DefinitionPipeline (qa_default, α=0.85, top_k=4)
        ↓
[✅ Câu trả lời có trích dẫn nguồn cụ thể]
```

### Bảng Pipelines:

| Intent | Template | Alpha | Top-K | Use case |
|--------|----------|-------|-------|----------|
| general | qa_default | 0.75 | 5 | Câu hỏi tổng quát |
| legal | qa_legal | 0.70 | 8 | Pháp luật, trích dẫn điều khoản |
| technical | qa_technical | 0.80 | 6 | Kỹ thuật chuyên ngành |
| comparison | qa_comparison | 0.75 | 10 | So sánh, đối chiếu |
| definition | qa_default | 0.85 | 4 | Định nghĩa khái niệm |

**Ví dụ thực tế:**
Câu hỏi: "Giảng viên chính cần những điều kiện gì?"
→ Intent: legal → LegalPipeline → 5 nguồn trích dẫn, 338 tokens

**Hình ảnh cần có:**
- Sơ đồ Semantic Router (xem `diagrams_competition/semantic_router.png`)

---

## SLIDE 11 — CACHE 4 TẦNG

**Tiêu đề:** CACHE 4 TẦNG

**Phụ đề:** Thiết kế độc đáo — giảm 25-35% thời gian phản hồi

### Luồng Cache:

```
[Query đầu vào]
        ↓
[Layer 1: Exact Hash Cache]
LRU 1000 entries | TTL 24h
        ↓ (miss)
[Layer 2: Semantic Cache]
Cosine similarity ≥ 0.88
~25-35% hit rate
        ↓ (miss)
[Layer 3: Embedding LRU]
20.000 entries
Cache embeddings
        ↓ (miss)
[Layer 4: Rerank LRU]
50.000 entries
Cache rerank scores
        ↓ (miss)
[Thực thi đầy đủ 14 bước]

(Layers 1-2 hit → Trả lời ngay 5-50ms ✅)
```

### Thông số:

| Chỉ số | Giá trị |
|--------|---------|
| Cache Hit Rate | ~25-35% |
| Thời gian tiết kiệm | 5-15 giây mỗi cache hit |
| Semantic Threshold | Cosine ≥ 0.88 |
| TTL | 24 giờ (exact + semantic) |

**Hình ảnh cần có:**
- Sơ đồ Cache 4 tầng (xem `diagrams_competition/cache_4tier.png`)

---

## SLIDE 12 — DEMO HỆ THỐNG

**Tiêu đề:** DEMO HỆ THỐNG

**Phụ đề:** Thực tế — Trình diễn trực tiếp trên máy chủ HVHQ

### Luồng Demo:

```
[Mở trình duyệt: http://localhost:8686]
        ↓
[Đăng nhập: Mạng LAN nội bộ HVHQ]
        ↓
[Chọn Knowledge Base: VD "Chức danh SQKT"]
        ↓
[Đặt câu hỏi: Tiếng Việt tự nhiên]
        ↓
[Hệ thống xử lý: 14 bước RAG Pipeline]
        ↓
[Nhận câu trả lời: Có trích dẫn nguồn]
        ↓
[Xem thêm: Debug trace chi tiết]
```

### Các kịch bản Demo:

**Demo 1:** Tra cứu tiêu chuẩn chức danh
- Câu hỏi: "Giảng viên chính cần những điều kiện gì?"
- Kết quả: LegalPipeline → 5 nguồn trích dẫn, 338 tokens

**Demo 2:** Hỏi quy trình, thủ tục
- Câu hỏi: "Thủ tục xét duyệt học viên thế nào?"
- Kết quả: GeneralPipeline → Trả lời ngắn gọn, có nguồn

**Demo 3:** Hỏi đa hướng (multi-hop)
- Câu hỏi: "Điều kiện và thủ tục thăng cấp bậc hạm trưởng?"
- Kết quả: Legal Graph RAG → Nhiều điều khoản liên quan

**Hình ảnh cần có:**
- Sơ đồ luồng demo (xem `diagrams_competition/demo_flow.png`)
- Ảnh chụp màn hình giao diện hỏi đáp thực tế
- Ảnh chụp màn hình Debug Dashboard

---

## SLIDE 13 — GIAO DIỆN NGƯỜI DÙNG

**Tiêu đề:** GIAO DIỆN NGƯỜI DÙNG

**Phụ đề:** Web UI responsive — Dark/Light theme, Streaming, Trích dẫn nguồn

### Tính năng giao diện:

1. **Dark / Light Theme** — Chuyển đổi dễ dàng
2. **Hội thoại Multi-turn** — 10 lượt, session 30 phút
3. **Streaming Real-time** — Hiển thị token ngay khi sinh
4. **Trích dẫn nguồn tài liệu** — File, số điều/khoản/trang
5. **Analytics Dashboard** — Thống kê câu hỏi, từ khóa phổ biến
6. **Debug Dashboard** — Pipeline trace chi tiết 14 bước
7. **Responsive** — Hoạt động trên Mobile và PC
8. **Offline Libraries** — DOMPurify, Chart.js, Marked.js — không CDN

### Các trang giao diện:

- **index.html** — Giao diện hỏi đáp chính
- **analytics.html** — Dashboard thống kê sử dụng
- **enhanced_debug_dashboard.html** — Debug trace pipeline
- **logging_dashboard.html** — Dashboard logging
- **rag_debug_dashboard.html** — RAG debug session

**Hình ảnh cần có:**
- Ảnh chụp màn hình index.html (giao diện hỏi đáp)
- Ảnh chụp màn hình analytics.html (dashboard thống kê)
- Ảnh chụp màn hình debug dashboard (pipeline trace)

---

## SLIDE 14 — KẾT QUẢ DEBUG SESSION THỰC TẾ

**Tiêu đề:** KẾT QUẢ DEBUG SESSION THỰC TẾ

**Phụ đề:** 2 debug session ghi lại từng bước pipeline với số liệu đo lường

### Session 1: Câu hỏi về điều kiện chức danh
- **FAISS Score:** 0.64
- **BM25 Score:** 24.4
- **Reranker Score:** 0.97
- **Kết quả:** 5 passages vượt ngưỡng, 338 tokens, 11.5s
- **Trạng thái:** ✅ Thành công

### Session 2: Câu hỏi đa hướng phức tạp
- **FAISS Score:** 0.58
- **BM25 Score:** 19.3
- **Reranker Score:** 0.97
- **Kết quả:** 3/15 passages vượt ngưỡng (0.970 vs ≤0.003 cho 12 passages còn lại)
- **Trạng thái:** ✅ Thành công

### KEY INSIGHT:
Reranker score 0.97-0.99 cho passage liên quan nhất — BGE Cross-encoder phân biệt tốt nội dung liên quan/không liên quan. Hệ thống tự động lọc chỉ giữ đúng nội dung cần thiết.

### Hiệu năng tổng hợp:
- Tốc độ sinh token ổn định: ~14 tok/s (11-18 tùy câu hỏi)
- Bất kể độ phức tạp câu hỏi

**Hình ảnh cần có:**
- Bảng so sánh 2 debug sessions
- Biểu đồ pipeline trace

---

## SLIDE 15 — ĐIỂM MỚI & ĐIỂM SÁNG TẠO

**Tiêu đề:** ĐIỂM MỚI & ĐIỂM SÁNG TẠO

### ĐIỂM MỚI 1: Hệ thống RAG tiếng Việt hoàn toàn offline, chạy trên CPU phổ thông
- Không một byte dữ liệu nào rời khỏi máy chủ nội bộ
- Tích hợp 3 model AI chuyên biệt trong một kiến trúc thống nhất
- Phù hợp yêu cầu bảo mật quân sự

### ĐIỂM MỚI 2: Thuật toán legal_chunk_article_based cho tài liệu pháp luật Việt Nam
- Nhận diện cấu trúc Điều/Khoản/Điểm bằng regex tiếng Việt
- Mỗi chunk = một đơn vị pháp lý hoàn chỉnh
- Trích dẫn chính xác đến từng điều khoản

### ĐIỂM MỚI 3: Hybrid Search + Reranking 2 tầng tối ưu cho tiếng Việt
- FAISS (semantic) + BM25 (keyword) chạy song song
- HYBRID_ALPHA=0.85, BM25_BOOST=0.5 — xác định qua thử nghiệm thực tế
- BGE Cross-encoder cho độ chính xác cao nhất

### ĐIỂM MỚI 4: Semantic Router với 5 pipeline chuyên biệt
- Intent classification tự động → pipeline tối ưu
- Cải tiến so với one-size-fits-all phổ biến hiện nay
- Mỗi pipeline có tham số riêng (alpha, top_k, template)

**Hình ảnh cần có:**
- Icon badge cho mỗi điểm mới (huy hiệu vàng)
- Sơ đồ minh họa cho từng điểm

---

## SLIDE 16 — KỸ THUẬT TIÊN TIẾN TÍCH HỢP

**Tiêu đề:** KỸ THUẬT TIÊU TIẾN TÍCH HỢP

### RRF Fusion — Reciprocal Rank Fusion
- Tổng hợp kết quả từ nhiều truy vấn biến thể
- Cải thiện recall — kỹ thuật phổ biến trong hệ thống tìm kiếm doanh nghiệp lớn

### CRAG-lite — Corrective RAG
- Đánh giá tự động độ tin cậy kết quả tìm kiếm
- Tự động retry với chiến lược khác khi độ tin cậy thấp
- Giảm hallucination

### Legal Graph RAG — Đồ thị pháp luật
- Xây dựng đồ thị quan hệ giữa các điều khoản (điều X dẫn chiếu đến điều Y)
- Hỗ trợ truy vấn đa bước (multi-hop)
- Cho câu hỏi phức tạp liên quan nhiều điều khoản

### Response Validator — Kiểm tra chất lượng
- Phát hiện hallucination (câu trả không có trong ngữ cảnh)
- Kiểm tra thiếu trích dẫn
- Phát hiện phản hồi lặp lại bất thường

### Multi-tier Caching 4 tầng
- Thiết kế độc đáo kết hợp cache chính xác (exact hash) và cache ngữ nghĩa (cosine similarity)
- Giảm ước tính 25-35% thời gian phản hồi cho câu hỏi thường gặp

---

## SLIDE 17 — THÔNG SỐ KỸ THUẬT ĐẠT ĐƯỢC

**Tiêu đề:** THÔNG SỐ KỸ THUẬT ĐẠT ĐƯỢC

**Phụ đề:** Số liệu thực tế từ máy chủ dev — CPU Intel, RAM 80GB, không GPU

### AI Models (~3.6 GB):

| Model | Tên | Dung lượng | Ghi chú |
|-------|-----|-----------|---------|
| LLM | vi-qwen2-1.5b-rag (GGUF Q4_K_M) | ~941 MB | CPU, ~14 tok/s |
| Embedding | vietnamese-bi-encoder | ~517 MB | 768 chiều, CPU |
| Reranker | bge-reranker-v2-m3 | ~1.5 GB | FP16, batch 16 |

### Hiệu năng:

| Chỉ số | Giá trị | Mô tả |
|--------|---------|-------|
| TTFT P50 | ~7.6s | First token (thời gian hiển thị token đầu tiên) |
| TTFT P95 | ~18.4s | First token P95 |
| E2E P50 | ~10s | End-to-end |
| E2E P95 | ~34s | End-to-end P95 |
| Gen Speed | 14 tok/s | 11-18 tùy câu hỏi |
| RAM avg | 19.9 GB | max 23.6 GB |

### Code & Testing:

| Chỉ số | Giá trị |
|--------|---------|
| Python LOC | 21.480+ (không tính HTML/JS) |
| HTML/JS/CSS | ~10.400 dòng |
| Python Modules | 63 |
| Unit Tests | 343+ (18 test files) |
| Test Coverage | ~80% |
| API Endpoints | 66+ |
| Knowledge Bases | Multi-KB, hot-reload |

**Hình ảnh cần có:**
- Số lớn (big numbers) cho các KPI chính
- Biểu đồ hiệu năng

---

## SLIDE 18 — HIỆU QUẢ KINH TẾ

**Tiêu đề:** HIỆU QUẢ KINH TẾ

**Phụ đề:** So sánh chi phí — HVHQ Chatbot AI vs Giải pháp thương mại

### Bảng so sánh chi phí:

| Hạng mục | HVHQ Chatbot AI ✅ | LLM thương mại |
|----------|-------------------|----------------|
| Phần cứng GPU | Không cần (~0 đ) | 8-24 GB VRAM (30-3000 USD) |
| API / Bản quyền | Miễn phí (MIT/Apache 2.0) | 10-50 USD/tháng |
| Internet | Không cần | Bắt buộc |
| Cập nhật tri thức | Upload file + rebuild index | Cần re-train (hàng trăm nghìn USD) |
| Bảo mật dữ liệu | 100% offline, trong LAN | Dữ liệu ra nước ngoài |
| Thời gian triển khai | 30-60 phút | Tích hợp phức tạp |

### Lợi ích:
- **Tiết kiệm chi phí:** Không GPU, không API, không bản quyền
- **Tăng năng suất:** 15-30 phút → 10-34 giây
- **Bảo mật tuyệt đối:** 100% offline, không dữ liệu ra LAN

**Hình ảnh cần có:**
- Sơ đồ lợi ích (xem `diagrams_competition/roi_benefits.png`)
- Biểu đồ cột so sánh chi phí

---

## SLIDE 19 — TRIỂN KHAI & VẬN HÀNH

**Tiêu đề:** TRIỂN KHAI & VẬN HÀNH

### 3 Phương thức triển khai:

**1. Docker Container**
```bash
docker-compose up -d
```
- Đóng gói đầy đủ, dễ triển khai đồng nhất
- Hỗ trợ Prometheus/Grafana monitoring
- Profile: monitoring → full stack

**2. Standalone (Cài đặt trực tiếp)**
```bash
pip install -r requirements.txt
python index_and_run.py
```
- Cài đặt trực tiếp trên máy chủ nội bộ
- Python 3.10+, 30-60 phút setup
- Phù hợp đơn vị nhỏ

**3. Kubernetes (Kubernetes-ready)**
- Liveness + Readiness probes sẵn sàng
- Containerized, declarative deployment
- Horizontal Pod Autoscaler ready

### Yêu cầu hệ thống:

| Thành phần | Yêu cầu |
|-----------|---------|
| CPU | 4+ lõi (khuyến nghị 8 lõi) |
| RAM | 16GB+ (khuyến nghị 32GB) |
| Storage | ~10 GB (models + indices) |
| OS | Windows / Linux / macOS |
| Python | 3.10 – 3.11 |
| GPU | Không bắt buộc (tùy chọn) |

---

## SLIDE 20 — LỘ TRÌNH PHÁT TRIỂN

**Tiêu đề:** LỘ TRÌNH PHÁT TRIỂN

**Phụ đề:** Từ prototype đến hệ thống AI toàn diện phục vụ Học viện Hải quân

### v1.0 – v2.0: Nền tảng cơ bản (2024)
- ✅ Core RAG
- ✅ Hybrid Search (FAISS + BM25)
- ✅ Web UI cơ bản

### v2.3 – v2.5: Hoàn thiện tính năng (2025)
- ✅ Streaming responses
- ✅ Multi-KB độc lập
- ✅ Analytics Dashboard
- ✅ Semantic Router (5 pipelines)
- ✅ Response Validator
- ✅ Conversation Memory

### v2.6: Bảo mật nâng cao (2026)
- 🔄 API key / OAuth2
- 🔄 Phân quyền truy cập
- 🔄 Rate limiting
- 🔄 Audit log

### v3.0: Mở rộng quy mô (2026+)
- 🔄 GPU acceleration
- 🔄 LMS integration
- 🔄 Multi-hop reasoning
- 🔄 Voice interface

---

## SLIDE 21 — TÓM TẮT

**Tiêu đề:** TÓM TẮT — CHATBOT AI HỎI ĐÁP HVHQ

### 6 điểm chính:

1. **🔒 Bảo mật tuyệt đối:** 100% offline, không dữ liệu ra ngoài, phù hợp môi trường quân sự

2. **🤖 AI tiếng Việt tối ưu:** 3 model chuyên biệt: vi-qwen2-1.5b-rag + vietnamese-bi-encoder + bge-reranker

3. **⚡ Hiệu năng cao:** TTFT ~7.6s, E2E ~10s, 14 tok/s, cache 4 tầng, Hybrid Search song song

4. **⚙️ Kỹ thuật tiên tiến:** RRF Fusion, CRAG-lite, Legal Graph RAG, Response Validator, 5 pipelines

5. **💰 Tiết kiệm chi phí:** Không GPU, không API, không bản quyền, tự host hoàn toàn

6. **📈 Nhân rộng dễ dàng:** Docker, Multi-KB, hot-reload, kiến trúc mở, tài liệu đầy đủ

---

## SLIDE 22 — CẢM ƠN

**Tiêu đề:** CẢM ƠN QUÝ BAN GIÁM KHẢO!

**Phụ đề:** Hẹn gặp lại tại Demo trực tiếp!

**Nhóm tác giả:**
- Đại úy Bùi Thanh Xuân
- Đại úy Nguyễn Thế Anh
- Thiếu tá Hồ Thị Sương

**Đơn vị:** Khoa Kỹ thuật Cơ sở — Học viện Hải quân Việt Nam

**Liên hệ:** admin@hvhq.edu.vn

**Giấy phép:** Apache 2.0 / MIT License

---

## HÌNH ẢNH & SƠ ĐỒ CẦN CÓ

### Từ thư mục `diagrams_competition/`:
1. `architecture_overview.png` — Sơ đồ kiến trúc 5 tầng
2. `rag_pipeline.png` — RAG Pipeline 14 bước
3. `knowledge_base_build.png` — Quy trình xây dựng Knowledge Base
4. `hybrid_search.png` — Hybrid Search FAISS + BM25
5. `semantic_router.png` — Semantic Router 5 pipelines
6. `cache_4tier.png` — Cache 4 tầng
7. `demo_flow.png` — Luồng demo hệ thống
8. `roi_benefits.png` — Lợi ích chi phí

### Ảnh chụp màn hình cần có:
- `static/index.html` — Giao diện hỏi đáp chính
- `static/analytics.html` — Dashboard thống kê
- `static/enhanced_debug_dashboard.html` — Debug trace

### Icon & Badge:
- Logo HVHQ (nếu có)
- Icon CPU, RAM, GPU cho thông số kỹ thuật
- Icon checkmark cho các điểm mới
- Huy hiệu vàng cho mỗi điểm sáng tạo

---

## MÀU SẮC CHỦ ĐẠO

| Màu | Mã hex | Sử dụng |
|-----|--------|---------|
| Navy | #002664 | Màu chính, background |
| Navy Deep | #00164A | Background tối |
| Ice Blue | #CADCFC | Text phụ trên nền tối |
| Gold | #FFD700 | Accent, nhấn mạnh, điểm mới |
| White | #FFFFFF | Text trên nền tối |
| Green | #2E7D32 | Thành công, cache hit |
| Red | #C62828 | Cảnh báo, miss |

---

## FONT SUGGESTIONS

| Loại | Font | Cỡ |
|------|------|-----|
| Tiêu đề chính | Arial Black / Montserrat Bold | 36-44pt |
| Tiêu đề phụ | Arial / Calibri | 20-24pt |
| Body text | Calibri | 14-16pt |
| Caption / Note | Arial | 10-12pt |
| Số lớn (KPI) | Arial Black | 60-72pt |

---

*Nội dung sát thực tế dự án Chatbot AI HVHQ — Phiên bản 2.5.0, cập nhật tháng 02/2025*
*Nguồn: Báo cáo thuyết minh trong `baocaothuyetminh/BaoCaoThuyetMinh_HVHQ_RAG_Xuan_NoiDung_2026.docx`*
