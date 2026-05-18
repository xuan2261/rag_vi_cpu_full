# Nguồn nội dung tạo slide NotebookLM - Chatbot AI HVHQ

## 1. Mục tiêu deck

Tạo bộ slide tiếng Việt để tham gia cuộc thi **SÁNG TẠO KH&CN CHO CÁN BỘ, GIẢNG VIÊN TRẺ VÀ HỌC VIÊN LẦN THỨ BA**.

Sản phẩm: **Xây dựng phần mềm Chatbot AI nội bộ hỗ trợ tra cứu thông tin trên mạng LAN tại Học viện Hải quân**.

Thông điệp chính:

1. **An toàn:** toàn bộ hệ thống RAG chạy offline trong LAN, dữ liệu không rời máy chủ nội bộ.
2. **Hiệu quả:** hỏi đáp tiếng Việt dựa trên tài liệu nội bộ, có trích dẫn nguồn, giảm tra cứu thủ công.
3. **Khả thi:** CPU-only, không cần GPU bắt buộc, không mất phí API cloud, có Docker/standalone.
4. **Có thật và kiểm chứng được:** có UI, API, debug dashboard, logging dashboard, FAISS/BM25 index, model local, tests.

## 2. Nguồn đã dùng

- `README.md`: tổng quan dự án, tính năng, API, cấu trúc.
- `baocaothuyetminh/BaoCaoThuyetMinh_HVHQ_RAG_Xuan_NoiDung_2026.docx`: báo cáo thuyết minh chính.
- `baocaothuyetminh/_extracted_report/media/`: hình trích từ báo cáo.
- `docs/system-architecture.md`: kiến trúc hệ thống và luồng query.
- `docs/codebase-summary.md`: thống kê module, route, test.
- `docs/project-roadmap.md`: roadmap hiện tại.
- `docs/CHANGELOG.md`: thay đổi mới, test validation.
- `core/config_values.py`: cấu hình thực tế như PORT, HYBRID_ALPHA, CTX_LEN, MAX_TOKENS.
- `routes/`, `tests/`: đối chiếu route endpoints và test functions.

## 3. Hình ảnh cần đưa vào slide

| Hình | Đường dẫn | Dùng cho |
|---|---|---|
| Logo HVHQ | `static/logo.png` | Cover, closing |
| Pipeline RAG | `baocaothuyetminh/_extracted_report/media/image1.png` | Slide pipeline hỏi đáp |
| Kiến trúc 5 tầng | `baocaothuyetminh/_extracted_report/media/image2.png` | Slide kiến trúc |
| Build Knowledge Base | `baocaothuyetminh/_extracted_report/media/image3.png` | Slide pipeline dữ liệu |
| Chat demo có câu trả lời | `baocaothuyetminh/_extracted_report/media/image4.png` | Slide demo hỏi đáp |
| Logging dashboard | `baocaothuyetminh/_extracted_report/media/image5.png` | Slide monitoring |
| Enhanced RAG Debug Dashboard | `baocaothuyetminh/_extracted_report/media/image6.png` | Slide debug trace |
| Semantic Router | `baocaothuyetminh/_extracted_report/media/image7.png` | Slide router |
| UI dark theme | `plans/reports/ui-test-260114-1951/01-home.png` | Slide tổng quan sản phẩm |

## 4. Outline slide đề xuất

### Slide 1 - Cover

Tiêu đề: **Chatbot AI nội bộ hỗ trợ tra cứu thông tin trên mạng LAN**

Phụ đề: Giải pháp RAG tiếng Việt chạy offline trên CPU, phục vụ khai thác tri thức nội bộ Học viện Hải quân.

Tác giả: Đại úy Bùi Thanh Xuân; Đại úy Nguyễn Thế Anh; Thiếu tá Hồ Thị Sương.

Visual:

- Logo Học viện Hải quân.
- Screenshot giao diện hỏi đáp.
- 3 nhãn: Offline, CPU-only, có citation.

Speaker note:

> Chúng tôi trình bày một giải pháp AI nội bộ, không phụ thuộc cloud, chạy trên mạng LAN, dùng để biến kho tài liệu của Học viện thành một hệ thống hỏi đáp có nguồn kiểm chứng.

### Slide 2 - Lộ trình trình bày

4 phần:

1. Vấn đề thực tế.
2. Giải pháp đề xuất.
3. Demo vận hành.
4. Hiệu quả và nhân rộng.

Visual: 4 card ngang, mỗi card có số thứ tự.

### Slide 3 - Bài toán thực tế

Nội dung chính:

- Tài liệu nội bộ lớn, phân tán ở PDF/DOCX/TXT.
- Tra cứu thủ công bằng Ctrl+F không hiểu ngữ nghĩa.
- AI thương mại không phù hợp yêu cầu bảo mật.
- Nhiều câu hỏi nghiệp vụ lặp lại gây tải cho cán bộ phụ trách.

Số liệu nên nêu:

- Tra cứu thủ công có thể mất 15-30 phút/lần.
- Yêu cầu mục tiêu: không Internet, không GPU bắt buộc, có nguồn trích dẫn.

### Slide 4 - Khoảng trống giải pháp hiện có

So sánh:

| Phương án | Hạn chế |
|---|---|
| Cloud AI | dữ liệu rời mạng nội bộ, phụ thuộc Internet/API |
| Keyword search | không hiểu ngữ nghĩa, khó tổng hợp điều khoản |
| RAG dùng GPU | chi phí cao, khó nhân rộng |
| HVHQ RAG | offline, CPU, tiếng Việt, citation, debug trace |

Thông điệp:

> Sản phẩm không cạnh tranh bằng quy mô model; sản phẩm phù hợp hơn với bài toán bảo mật và hạ tầng của đơn vị.

### Slide 5 - Tổng quan giải pháp

Luồng người dùng:

1. Người dùng hỏi bằng tiếng Việt trong trình duyệt.
2. Hệ thống tìm trong knowledge base nội bộ.
3. LLM local sinh câu trả lời.
4. Câu trả lời đi kèm nguồn trích dẫn.

Visual: screenshot UI dark hoặc screenshot chat demo.

### Slide 6 - Ba giá trị cốt lõi

1. **An toàn thông tin:** dữ liệu, model, index, log nằm trên máy chủ nội bộ.
2. **Hiệu quả tri thức:** câu trả lời có citation, giảm hallucination.
3. **Chi phí thấp:** CPU-only, không API cloud, có thể nhân rộng.

### Slide 7 - Đối tượng sử dụng

Đối tượng:

- Cán bộ, giảng viên: tra cứu quy chế, tiêu chuẩn chức danh, văn bản pháp quy.
- Học viên: tự học, hỏi nội quy, quy chế đào tạo.
- Bộ phận hành chính: quy trình, biểu mẫu, thủ tục.
- Đơn vị kỹ thuật: tài liệu kỹ thuật, bảo trì, sửa chữa.

Visual: sơ đồ "máy chủ nội bộ → LAN → người dùng".

### Slide 8 - Kiến trúc hệ thống 5 tầng

Dùng hình: `image2.png`.

Giải thích:

- Frontend static: chat UI, analytics, debug dashboard, logging UI.
- FastAPI: 14 routes, hiện repo có 88 route endpoints.
- Core Engine: RAGConfig, RAGContext, Hybrid Search, Cache, Router, Prompt Manager, Conversation Memory, Validator.
- Models: vi-qwen2, vietnamese-bi-encoder, bge-reranker.
- Index/Data: FAISS, BM25, PDF/DOCX/TXT.

### Slide 9 - Pipeline hỏi đáp RAG

Dùng hình: `image1.png`.

Luồng:

1. Validate input và lấy lịch sử hội thoại.
2. Semantic Router chọn pipeline.
3. Cache 4 tầng kiểm tra câu hỏi tương đương.
4. Hybrid Search FAISS + BM25.
5. RRF fusion và BGE reranking.
6. Format context và render prompt.
7. LLM local sinh câu trả lời streaming.
8. Response Validator kiểm tra citation/hallucination risk.
9. Trả câu trả lời kèm nguồn.

Mermaid:

```mermaid
flowchart LR
  Q[Câu hỏi] --> V[Validate + History]
  V --> R[Semantic Router]
  R --> C{Cache hit?}
  C -- Có --> A[Trả câu trả lời đã kiểm chứng]
  C -- Không --> H[Hybrid Search: FAISS + BM25]
  H --> F[RRF Fusion]
  F --> B[BGE Reranker]
  B --> P[Prompt Template]
  P --> L[LLM local CPU]
  L --> X[Response Validator]
  X --> O[Câu trả lời + citation]
```

### Slide 10 - Pipeline xây dựng Knowledge Base

Dùng hình: `image3.png`.

Các bước:

1. Nạp PDF/DOCX/TXT vào `data/<kb>`.
2. Trích xuất text.
3. Chunk thông minh, đặc biệt theo Điều/Khoản/Điểm cho văn bản pháp luật.
4. Embedding bằng vietnamese-bi-encoder.
5. Lưu FAISS semantic index.
6. Lưu BM25 keyword index.
7. Metadata lưu nguồn file, trang, điều/khoản để citation.

### Slide 11 - Hybrid Search + Reranking

Giải thích:

- FAISS tìm theo ngữ nghĩa.
- BM25 tìm theo keyword, số điều/khoản, thuật ngữ chính xác.
- RRF Fusion hợp nhất ứng viên.
- BGE Reranker xếp hạng lại top candidates.

Thông số hiện tại:

- `HYBRID_ALPHA=0.85`.
- `BM25_BOOST=0.5`.
- `RERANKER_MAX_CANDIDATES=15`.
- `CACHE_SEMANTIC_THRESHOLD=0.88`.

### Slide 12 - Semantic Router

Dùng hình: `image7.png`.

5 intent/pipeline:

| Intent | Pipeline | Config |
|---|---|---|
| general | GeneralPipeline | alpha=0.75, top_k=5 |
| legal | LegalPipeline | alpha=0.70, top_k=8 |
| technical | TechnicalPipeline | alpha=0.80, top_k=6 |
| comparison | ComparisonPipeline | alpha=0.75, top_k=10 |
| definition | DefinitionPipeline | alpha=0.85, top_k=4 |

Ví dụ:

> "giảng viên chính cần điều kiện gì?" → legal → LegalPipeline → ưu tiên citation điều khoản.

### Slide 13 - Cache 4 tầng

4 tầng:

1. Exact hash cache.
2. Semantic cache với cosine similarity ≥ 0.88.
3. Embedding LRU cache: 20.000 entries.
4. Rerank LRU cache: 50.000 entries.

Giá trị:

- Câu hỏi lặp/tương đương có thể trả nhanh.
- Ước tính cache hit 25-35%.
- TTL 24 giờ.

### Slide 14 - Bảo mật by design

Thông điệp:

- Không gửi tài liệu/câu hỏi ra ngoài mạng LAN.
- Không phụ thuộc API cloud, không API key, không quota.
- Input validation/Pydantic và DOMPurify giúp giảm rủi ro XSS/prompt injection cơ bản.
- Lưu ý minh bạch: authentication/rate limiting/RBAC là roadmap v2.6, cần bổ sung khi triển khai production nhiều nhóm người dùng.

### Slide 15 - Bộ model AI local

| Thành phần | Model | Vai trò |
|---|---|---|
| LLM | vi-qwen2-1.5b-rag-q4_k_m | sinh câu trả lời tiếng Việt |
| Embedding | vietnamese-bi-encoder | tạo vector semantic |
| Reranker | bge-reranker-v2-m3 | xếp hạng lại passages |

Ghi chú:

- Tổng model chính khoảng 3,6GB theo báo cáo.
- Repo hiện có thêm các model tùy chọn như Gemma-4-E2B, Qwen3, Arcee-VyLinh.

### Slide 16 - Chất lượng kỹ thuật

Số liệu đối chiếu repo hiện tại:

- 88 route endpoints trong `routes/`.
- 497 test functions trong 33 test files.
- Core modules tách riêng: config, context, search, cache, router, prompt manager, conversation memory, response validator.
- Có Dockerfile và docker-compose.
- Có docs kỹ thuật đầy đủ.

### Slide 17 - Demo hệ thống 7 bước

Kịch bản demo:

1. Chọn knowledge base `chucdanh`.
2. Chọn LLM local và embedding model.
3. Bật streaming.
4. Nhập câu hỏi: "khi nào thì được miễn điều kiện ngoại ngữ?"
5. Hệ thống route vào pipeline phù hợp.
6. Tìm nguồn trong KB.
7. Trả câu trả lời kèm citation và source cards.

### Slide 18 - Demo hỏi đáp có citation

Dùng hình: `image4.png`.

Nội dung nói:

- Câu hỏi tự nhiên bằng tiếng Việt.
- Hệ thống trả lời theo Điều 7.
- Câu trả lời liệt kê các trường hợp miễn ngoại ngữ.
- Source cards phía dưới giúp kiểm chứng.

### Slide 19 - Demo debug trace

Dùng hình: `image6.png`.

Nội dung nói:

- Debug Dashboard hiển thị session success.
- Trace từng bước có timestamp.
- Có thể export JSON/raw data/formatted view.
- Giúp chứng minh pipeline chạy thật, không chỉ là ảnh demo.

### Slide 20 - Logging và monitoring

Dùng hình: `image5.png`.

Nội dung nói:

- Theo dõi CPU/memory.
- Bật/tắt nhóm log như retrieval performance, LLM generation, quality analysis.
- Export report để phục vụ vận hành lâu dài.

### Slide 21 - Kết quả thử nghiệm

Số liệu nên trình bày thận trọng:

- Debug session đơn giản: E2E khoảng 17,62s.
- Debug session phức tạp: E2E khoảng 38,20s.
- Reranker top score: 0.97-0.99 cho passages liên quan nhất.
- Token generation nên trình bày là khoảng **~11-14 tok/s trên CPU**. Lý do: báo cáo có chỗ ghi 141/144 tok/s, nhưng tính từ tokens/time trong bảng debug thì khoảng 11 tok/s; text báo cáo và README dùng khoảng ~14 tok/s.
- Cache hit ước tính: 25-35%.
- TTFT P50 khoảng 7,6s, P95 khoảng 18,4s theo báo cáo.

### Slide 22 - Điểm mới sáng tạo

6 điểm:

1. RAG tiếng Việt offline, CPU-only.
2. Chunking văn bản pháp luật theo Điều/Khoản/Điểm.
3. Hybrid Search + RRF + BGE Reranking.
4. Semantic Router 5 pipeline.
5. Prompt Templates hot-reload.
6. Response Validator + Debug Trace.

### Slide 23 - Hiệu quả kinh tế

So sánh:

| Khoản mục | Giải pháp cloud/GPU | Chatbot AI HVHQ |
|---|---|---|
| API AI | 500-2.000 USD/tháng | 0 đồng API |
| GPU | 3.000-15.000 USD/thiết bị | không bắt buộc |
| Internet | cần ổn định | không cần Internet |
| Bảo mật dữ liệu | cần giải pháp bổ sung | offline từ kiến trúc |

Thông điệp:

> Chi phí chính là phần cứng CPU/RAM một lần và nhân lực cập nhật KB; không có chi phí theo lượt hỏi.

### Slide 24 - Tính khả thi triển khai

2 phương án:

- Standalone: Python 3.10-3.11, `pip install -r requirements.txt`, copy model, build index, chạy server.
- Docker: `docker-compose up -d`.

Yêu cầu:

- Tối thiểu 4 cores/16GB RAM.
- Khuyến nghị 8+ cores/32GB RAM.
- SSD 50GB+ nếu nhiều KB và logs.
- LAN nội bộ cho nhiều người dùng.

### Slide 25 - Nhân rộng

Ý tưởng:

- Học viện: quy chế, chức danh, đào tạo.
- Đơn vị kỹ thuật: tài liệu bảo trì, sửa chữa.
- Hành chính: biểu mẫu, công văn, thủ tục.
- Huấn luyện: giáo án, quy trình, điều lệnh.

Thông điệp:

> Nhân rộng bằng cách thay knowledge base, không cần viết lại core code.

### Slide 26 - Roadmap

Hiện trạng:

- v2.5.x đã hoàn thiện chất lượng câu trả lời, citation, stream regression.

Kế hoạch:

- v2.6: API key/OAuth2, rate limiting, audit log, RBAC.
- v3.0: GPU acceleration tùy chọn, multi-language, summarization/question generation.
- Pilot: chọn một đơn vị/KB mẫu để vận hành 4-6 tuần, đo số lượt hỏi, thời gian tiết kiệm, câu hỏi thường gặp.

### Slide 27 - Câu hỏi ban giám khảo có thể đặt

1. Dữ liệu có ra ngoài không?  
   Trả lời: Không, toàn bộ pipeline nằm trong LAN/máy chủ nội bộ.

2. Không GPU thì có dùng được không?  
   Trả lời: Có, hệ thống thiết kế CPU-only; GPU là tùy chọn tăng tốc.

3. Làm sao kiểm chứng câu trả lời?  
   Trả lời: Có source citation và debug trace.

4. Nếu tài liệu thay đổi?  
   Trả lời: Cập nhật KB và rebuild index, không cần re-train LLM.

5. Rủi ro hiện tại?  
   Trả lời: Authentication/rate limiting/RBAC cần bổ sung ở v2.6 trước khi production diện rộng.

### Slide 28 - Kết luận

3 takeaways:

- **An toàn:** offline, LAN, dữ liệu không rời đơn vị.
- **Hiệu quả:** hỏi đáp có citation, giảm tra cứu thủ công.
- **Khả thi:** CPU-only, chi phí thấp, có thể nhân rộng.

Câu kết:

> Chatbot AI HVHQ biến kho tài liệu nội bộ thành tri thức có thể hỏi, kiểm chứng và nhân rộng.

## 5. Mermaid diagram bổ sung cho NotebookLM

### Kiến trúc tổng thể

```mermaid
flowchart TB
  U[Người dùng trong LAN] --> F[Frontend static: Chat UI, Analytics, Debug, Logging]
  F --> API[FastAPI routes: ask, kbs, models, debug, analytics, api/v1]
  API --> C[Core Engine: RAGContext, Search, Cache, Router, Prompt, Validator]
  C --> P[Pipelines: general, legal, technical, comparison, definition]
  C --> M[Local Models: LLM, Embedding, Reranker]
  C --> I[Index: FAISS semantic + BM25 keyword + metadata]
  I --> D[Data: PDF, DOCX, TXT trong knowledge base]
```

### Demo vận hành

```mermaid
sequenceDiagram
  participant User as Người dùng
  participant UI as Web UI
  participant API as FastAPI /ask/stream
  participant R as Semantic Router
  participant S as Hybrid Search
  participant B as BGE Reranker
  participant L as LLM local
  participant V as Response Validator
  User->>UI: Nhập câu hỏi tiếng Việt
  UI->>API: POST /ask/stream
  API->>R: Classify intent
  R->>S: Chọn pipeline + search config
  S->>S: FAISS + BM25 + RRF
  S->>B: Rerank passages
  B->>L: Context + prompt template
  L-->>UI: Streaming tokens
  L->>V: Validate answer/citation
  V-->>UI: Answer + sources + metadata
```

## 6. Lưu ý khi NotebookLM tự tạo slide

- Không dùng slide thuần text. Mỗi slide cần có ít nhất một visual: screenshot, sơ đồ, bảng, stat card, timeline hoặc process flow.
- Không phóng đại số liệu tốc độ. Dùng dải **~11-14 tok/s** cho token generation CPU.
- Với security, nói rõ hiện trạng: offline là điểm mạnh; authentication/rate limiting/RBAC là roadmap v2.6.
- Với performance, phân biệt TTFT, E2E, reranker time, LLM time. Không gom tất cả thành một con số.
- Giữ thuật ngữ English kỹ thuật: RAG, FAISS, BM25, Reranker, Semantic Router, Prompt Template, Response Validator, Knowledge Base, Docker, API.
- Phong cách trình bày nên trang trọng, kỹ thuật, phù hợp ban giám khảo: navy/teal/gold, nhiều sơ đồ và số liệu kiểm chứng.
