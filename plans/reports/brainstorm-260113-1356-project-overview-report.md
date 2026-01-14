# BÁO CÁO TỔNG QUAN DỰ ÁN
# HỆ THỐNG RAG TIẾNG VIỆT - HVHQ RAG ASSISTANT

**Phiên bản:** 2.3.0
**Ngày báo cáo:** 13/01/2025
**Đơn vị:** Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam

---

## MỤC LỤC

1. [Giới Thiệu Chung](#1-giới-thiệu-chung)
2. [Mục Tiêu Dự Án](#2-mục-tiêu-dự-án)
3. [Kiến Trúc Hệ Thống](#3-kiến-trúc-hệ-thống)
4. [Các Thành Phần Chính](#4-các-thành-phần-chính)
5. [Tính Năng Hệ Thống](#5-tính-năng-hệ-thống)
6. [Công Nghệ Sử Dụng](#6-công-nghệ-sử-dụng)
7. [Yêu Cầu Hệ Thống](#7-yêu-cầu-hệ-thống)
8. [Hiệu Năng & Tối Ưu](#8-hiệu-năng--tối-ưu)
9. [Bảo Mật](#9-bảo-mật)
10. [Triển Khai](#10-triển-khai)
11. [Kiểm Thử](#11-kiểm-thử)
12. [Thống Kê Dự Án](#12-thống-kê-dự-án)
13. [Kế Hoạch Phát Triển](#13-kế-hoạch-phát-triển)

---

## 1. GIỚI THIỆU CHUNG

### 1.1 Tổng Quan

**HVHQ RAG Assistant** là hệ thống trợ lý AI hỏi đáp thông minh sử dụng công nghệ RAG (Retrieval-Augmented Generation) được phát triển cho Học viện Hải quân Việt Nam. Hệ thống cho phép tra cứu và hỏi đáp dựa trên cơ sở tri thức nội bộ.

### 1.2 Đặc Điểm Nổi Bật

| Đặc điểm | Mô tả |
|----------|-------|
| **Offline hoàn toàn** | Hoạt động không cần kết nối internet |
| **CPU-only** | Không yêu cầu GPU, chạy trên phần cứng thông thường |
| **Tiếng Việt ưu tiên** | Tối ưu hóa cho ngôn ngữ tiếng Việt |
| **Văn bản pháp luật** | Tối ưu cho văn bản pháp luật, nội quy, quy chế |
| **Production-ready** | Sẵn sàng triển khai production |

### 1.3 Đối Tượng Sử Dụng

| Vai trò | Mô tả |
|---------|-------|
| **Người dùng cuối** | Tra cứu, hỏi đáp thông tin từ cơ sở tri thức |
| **Quản trị viên** | Quản lý knowledge base, giám sát hệ thống |
| **Nhà phát triển** | Bảo trì, mở rộng hệ thống |

---

## 2. MỤC TIÊU DỰ ÁN

### 2.1 Mục Tiêu Chính

1. **Hỗ trợ tra cứu thông tin nhanh chóng** - Giúp cán bộ, học viên tra cứu nội quy, quy chế, văn bản pháp luật
2. **Tự động hóa hỏi đáp** - Giảm tải công việc trả lời câu hỏi lặp lại cho bộ phận hành chính
3. **Bảo mật thông tin** - Hoạt động offline, không rò rỉ dữ liệu ra bên ngoài
4. **Tiết kiệm chi phí** - Không cần GPU đắt tiền, không cần dịch vụ cloud

### 2.2 Chỉ Tiêu Hiệu Năng

| Chỉ tiêu | Yêu cầu | Thực tế |
|----------|---------|---------|
| Độ trễ truy vấn (P50) | < 3 giây | ~2.5 giây |
| Độ trễ truy vấn (P95) | < 8 giây | ~6 giây |
| Số người dùng đồng thời | 10+ | Hỗ trợ |
| Tỷ lệ cache hit | > 30% | ~35% |
| Uptime | 99.5% | Đạt |

---

## 3. KIẾN TRÚC HỆ THỐNG

### 3.1 Kiến Trúc Tổng Quan

```
┌─────────────────────────────────────────────────────────────────┐
│                     FRONTEND (static/)                           │
│                   HTML/CSS/JavaScript UI                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │  index.html │  │analytics.html│  │enhanced_debug_dashboard │  │
│  │  (Chat UI)  │  │ (Dashboard)  │  │      (Debug UI)        │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   FASTAPI APPLICATION                            │
│                    (index_and_run.py)                           │
├─────────────────────────────────────────────────────────────────┤
│  ROUTES LAYER (routes/)                                         │
│  ┌─────────┐ ┌─────────┐ ┌───────────┐ ┌─────────┐ ┌─────────┐ │
│  │ ask.py  │ │api_v1.py│ │analytics.py│ │debug.py │ │system.py│ │
│  │ /ask/*  │ │/api/v1/*│ │/analytics/*│ │/debug/* │ │/system/*│ │
│  └─────────┘ └─────────┘ └───────────┘ └─────────┘ └─────────┘ │
│  ┌───────────────┐ ┌─────────────┐                              │
│  │knowledge_base.py│ │ models.py  │                              │
│  │    /kbs/*     │ │ /models/*  │                               │
│  └───────────────┘ └─────────────┘                              │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      CORE ENGINE (core/)                         │
├─────────────────────────────────────────────────────────────────┤
│  SEARCH & RETRIEVAL                                              │
│  ┌──────────┐ ┌─────────────┐ ┌───────────┐ ┌─────────────────┐ │
│  │search.py │ │async_search │ │rrf_fusion │ │crag_evaluation  │ │
│  │Hybrid    │ │Parallel     │ │Multi-query│ │Quality check    │ │
│  └──────────┘ └─────────────┘ └───────────┘ └─────────────────┘ │
│  ┌─────────────┐ ┌───────────┐                                  │
│  │legal_graph  │ │ cache.py  │                                  │
│  │Graph RAG    │ │Multi-tier │                                  │
│  └─────────────┘ └───────────┘                                  │
├─────────────────────────────────────────────────────────────────┤
│  CONFIGURATION & DI                                              │
│  ┌───────────────┐ ┌─────────────┐ ┌───────────────────────────┐│
│  │config_values  │ │rag_context  │ │       state.py            ││
│  │RAGConfig      │ │RAGContext DI│ │    AppState Bridge        ││
│  └───────────────┘ └─────────────┘ └───────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    ▼                       ▼
┌──────────────────────────┐   ┌──────────────────────────┐
│    MODELS (models/)       │   │     INDEX (index/)       │
├──────────────────────────┤   ├──────────────────────────┤
│  LLM (Qwen2.5-3B GGUF)   │   │  FAISS vector indices    │
│  Embedding (vi-bi-encoder)│   │  BM25 keyword indices    │
│  Reranker (bge-v2-m3)    │   │  Metadata JSON files     │
└──────────────────────────┘   └──────────────────────────┘
```

### 3.2 Luồng Xử Lý Query

```
Người dùng nhập câu hỏi
         │
         ▼
┌─────────────────┐
│ 1. Validate &   │  Kiểm tra đầu vào với Pydantic
│    Clean Input  │
└─────────────────┘
         │
         ▼
┌─────────────────┐      ┌─────────────────┐
│ 2. Cache Check  │─YES─▶│ Return cached   │
│ (Exact/Semantic)│      │    response     │
└─────────────────┘      └─────────────────┘
         │ NO
         ▼
┌─────────────────┐
│ 3. Query        │  Normalize, expand, detect intent
│    Processing   │
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ 4. Hybrid       │  FAISS (semantic) + BM25 (keyword)
│    Search       │  chạy song song
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ 5. Role/Rank    │  Boost theo metadata của văn bản
│    Boosting     │
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ 6. Reranking    │  BGE cross-encoder sắp xếp lại
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ 7. Context      │  Giới hạn token, loại bỏ trùng lặp
│    Formatting   │
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ 8. LLM          │  Sinh câu trả lời với context
│    Generation   │
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ 9. Response     │  Làm sạch, validate response
│    Cleaning     │
└─────────────────┘
         │
         ▼
    Trả về người dùng
```

---

## 4. CÁC THÀNH PHẦN CHÍNH

### 4.1 Entry Point (`index_and_run.py`)

**Trách nhiệm:**
- Load environment từ file .env
- Khởi tạo RAGConfig singleton
- Khởi tạo logging (rag_logger, rag_debugger)
- Load models (LLM, Embedding, Reranker)
- Khởi tạo AppState với dependencies
- Mount static files và routers
- Khởi động FastAPI server

**CLI Commands:**
```bash
python index_and_run.py                        # Chạy server
python index_and_run.py --build-index          # Build index
python index_and_run.py --build-index --kb default  # Build KB cụ thể
```

### 4.2 Core Engine (`core/`)

| Module | LOC | Chức năng |
|--------|-----|-----------|
| `config_values.py` | 175 | RAGConfig singleton - quản lý config từ .env |
| `rag_context.py` | 350 | RAGContext - Dependency Injection container |
| `search.py` | 600 | Hybrid search, multi-hop, reranking |
| `async_search.py` | 150 | Tìm kiếm song song FAISS+BM25 |
| `rrf_fusion.py` | 200 | RRF Fusion đa truy vấn |
| `crag_evaluation.py` | 180 | CRAG-lite đánh giá chất lượng |
| `legal_graph.py` | 250 | Graph RAG cho văn bản pháp luật |
| `cache.py` | 300 | Bộ nhớ đệm đa tầng |
| `text_processing.py` | 400 | Xử lý văn bản tiếng Việt |
| `responses.py` | 200 | Standard API responses |
| `health.py` | 250 | Health checks & Prometheus metrics |

### 4.3 Routes Layer (`routes/`)

| Module | Endpoints | LOC | Chức năng |
|--------|-----------|-----|-----------|
| `ask.py` | `/ask`, `/ask/stream` | 860 | Hỏi đáp RAG chính |
| `api_v1.py` | `/api/v1/*` | 500 | Versioned API, health, metrics |
| `analytics.py` | `/api/analytics/*` | 300 | Thống kê sử dụng |
| `knowledge_base.py` | `/kbs/*` | 400 | Quản lý knowledge base |
| `models.py` | `/models/*` | 200 | Quản lý models |
| `debug.py` | `/debug/*` | 350 | Debug sessions, tracing |
| `system.py` | `/system/*` | 150 | Thông tin hệ thống |
| `state.py` | - | 120 | AppState singleton bridge |

### 4.4 Frontend (`static/`)

| File | LOC | Chức năng |
|------|-----|-----------|
| `index.html` | 5,500 | Giao diện chat chính |
| `analytics.html` | 2,800 | Dashboard thống kê |
| `enhanced_debug_dashboard.html` | 2,000 | Debug session viewer |

**Thư viện Offline (`static/libs/`):**
- `chart.min.js` (v4.x) - Biểu đồ thống kê
- `marked.min.js` (v9.x) - Parse markdown
- `purify.min.js` (v3.x) - XSS protection

---

## 5. TÍNH NĂNG HỆ THỐNG

### 5.1 Tính Năng Cốt Lõi (Core Features)

| ID | Tính năng | Mô tả | Trạng thái |
|----|-----------|-------|------------|
| F001 | Hỏi đáp RAG | Hỏi đáp sync/streaming | ✅ Hoàn thành |
| F002 | Hybrid Search | FAISS (semantic) + BM25 (keyword) | ✅ Hoàn thành |
| F003 | BGE Reranker | Tăng độ chính xác kết quả | ✅ Hoàn thành |
| F004 | Multi-hop Context | Truy vấn phức tạp nhiều bước | ✅ Hoàn thành |
| F005 | Multi-KB | Hỗ trợ nhiều knowledge bases | ✅ Hoàn thành |
| F006 | Vietnamese Processing | Xử lý văn bản tiếng Việt | ✅ Hoàn thành |

### 5.2 Tính Năng RAG Nâng Cao (v2.3)

| ID | Tính năng | Mô tả | Trạng thái |
|----|-----------|-------|------------|
| F007 | RRF Fusion | Fusion đa truy vấn | ✅ Hoàn thành |
| F008 | CRAG-lite | Đánh giá chất lượng retrieval | ✅ Hoàn thành |
| F009 | Graph RAG | Graph cho văn bản pháp luật | ✅ Hoàn thành |
| F010 | Multi-tier Cache | Bộ nhớ đệm đa tầng | ✅ Hoàn thành |
| F011 | Parallel Search | Tìm kiếm song song | ✅ Hoàn thành |

### 5.3 API & Infrastructure

| ID | Tính năng | Mô tả | Trạng thái |
|----|-----------|-------|------------|
| F012 | API Versioning | `/api/v1/*` endpoints | ✅ Hoàn thành |
| F013 | Standard Responses | JSON format nhất quán | ✅ Hoàn thành |
| F014 | Health Checks | Kubernetes ready | ✅ Hoàn thành |
| F015 | Prometheus Metrics | Monitoring integration | ✅ Hoàn thành |
| F016 | Docker Support | Containerized deployment | ✅ Hoàn thành |

### 5.4 UI/UX

| ID | Tính năng | Mô tả | Trạng thái |
|----|-----------|-------|------------|
| F017 | Streaming Response | Hiển thị real-time | ✅ Hoàn thành |
| F018 | Dark/Light Theme | Chế độ tối/sáng | ✅ Hoàn thành |
| F019 | Analytics Dashboard | Thống kê sử dụng | ✅ Hoàn thành |
| F020 | Debug Dashboard | Xem debug session | ✅ Hoàn thành |
| F021 | Citation Display | Hiển thị nguồn trích dẫn | ✅ Hoàn thành |

### 5.5 Bảo Mật

| ID | Tính năng | Mô tả | Trạng thái |
|----|-----------|-------|------------|
| F022 | Input Validation | Pydantic validators | ✅ Hoàn thành |
| F023 | XSS Protection | DOMPurify sanitization | ✅ Hoàn thành |
| F024 | Offline Libraries | Không phụ thuộc CDN | ✅ Hoàn thành |
| F025 | Authentication | API key, OAuth | 📋 Kế hoạch |
| F026 | Rate Limiting | Giới hạn request | 📋 Kế hoạch |

---

## 6. CÔNG NGHỆ SỬ DỤNG

### 6.1 Backend

| Công nghệ | Phiên bản | Mục đích |
|-----------|-----------|----------|
| Python | 3.10-3.11 | Ngôn ngữ chính |
| FastAPI | 0.100+ | Web framework |
| Pydantic | 2.x | Data validation |
| FAISS | 1.7+ | Vector search |
| llama-cpp-python | 0.2+ | LLM inference |
| sentence-transformers | 2.2+ | Embedding models |

### 6.2 AI Models

| Model | Loại | Format | Kích thước |
|-------|------|--------|------------|
| Qwen2.5-3B-Instruct | LLM | GGUF Q4_K_M | ~2GB |
| vietnamese-bi-encoder | Embedding | SentenceTransformer | ~500MB |
| bge-reranker-v2-m3 | Reranker | CrossEncoder | ~1.5GB |

### 6.3 Frontend

| Công nghệ | Phiên bản | Mục đích |
|-----------|-----------|----------|
| HTML5/CSS3 | - | Giao diện |
| JavaScript ES6+ | - | Logic phía client |
| Chart.js | 4.x | Biểu đồ thống kê |
| Marked.js | 9.x | Markdown rendering |
| DOMPurify | 3.x | XSS protection |

### 6.4 Infrastructure

| Công nghệ | Phiên bản | Mục đích |
|-----------|-----------|----------|
| Docker | 20.10+ | Containerization |
| Docker Compose | 2.x | Orchestration |
| Prometheus | - | Metrics collection |
| Grafana | - | Monitoring dashboard |

---

## 7. YÊU CẦU HỆ THỐNG

### 7.1 Phần Cứng

| Thành phần | Tối thiểu | Khuyến nghị |
|------------|-----------|-------------|
| CPU | 4 cores | 8+ cores |
| RAM | 16GB | 32GB |
| Storage | 50GB | 100GB |
| GPU | Không yêu cầu | Tùy chọn |

### 7.2 Phần Mềm

| Thành phần | Yêu cầu |
|------------|---------|
| Hệ điều hành | Linux/Windows/macOS |
| Python | 3.10-3.11 |
| Docker | 20.10+ (tùy chọn) |

### 7.3 Mạng

- **Chế độ Offline:** Hoạt động hoàn toàn không cần internet
- **Chế độ Docker:** Chỉ cần mạng nội bộ để truy cập web UI

---

## 8. HIỆU NĂNG & TỐI ƯU

### 8.1 Chiến Lược Tối Ưu (v2.3)

#### Phase 1: Config Tuning
| Tham số | Giá trị cũ | Giá trị mới |
|---------|------------|-------------|
| `HYBRID_ALPHA` | 0.9 | 0.75 |
| `BM25_BOOST` | 0.7 | 1.0 |
| `HYBRID_POOL` | 60 | 40 |
| `MAX_CONTEXT_TOKENS` | 12000 | 6144 |

#### Phase 2: Enhanced Caching
| Tham số | Giá trị |
|---------|---------|
| `CACHE_EMBEDDING_SIZE` | 5000 |
| `CACHE_RERANK_SIZE` | 10000 |
| `CACHE_RETRIEVAL_TTL` | 1800s |

#### Phase 3: Reranker Optimization
| Tham số | Giá trị |
|---------|---------|
| `RERANKER_USE_FP16` | true |
| `RERANKER_BATCH_SIZE` | 8 |
| `RERANKER_MAX_CANDIDATES` | 4 |

#### Phase 4: LLM Optimization
| Tham số | Giá trị |
|---------|---------|
| `LLM_N_BATCH` | 512 |
| `LLM_USE_MMAP` | true |
| `CTX_LEN` | 8192 |

#### Phase 5: Parallel Search
| Tham số | Giá trị |
|---------|---------|
| `USE_PARALLEL_SEARCH` | true |
| `PARALLEL_SEARCH_WORKERS` | 2 |

### 8.2 Kiến Trúc Caching

```
┌─────────────────────────────────────────────────────────────────┐
│                        RAGCache                                  │
├─────────────────────────────────────────────────────────────────┤
│  Layer 1: Exact Cache     │  LRU, TTL 24h, 1000 entries         │
│  Layer 2: Semantic Cache  │  Embedding similarity > 0.88        │
│  Layer 3: Embedding Cache │  LRU 5000, cache embeddings         │
│  Layer 4: Rerank Cache    │  LRU 10000, cache rerank scores     │
└─────────────────────────────────────────────────────────────────┘
```

---

## 9. BẢO MẬT

### 9.1 Validation Đầu Vào

- **Pydantic Field Validators:** Kiểm tra dữ liệu đầu vào
- **Path Traversal Prevention:** Ngăn chặn truy cập file trái phép
- **Max Length Limits:** Giới hạn độ dài input

### 9.2 XSS Protection

- **DOMPurify:** Sanitize HTML output
- **Offline Libraries:** Không phụ thuộc CDN bên ngoài

### 9.3 Kế Hoạch Bảo Mật

| Tính năng | Trạng thái |
|-----------|------------|
| Input Validation | ✅ Hoàn thành |
| XSS Protection | ✅ Hoàn thành |
| API Key Auth | 📋 Kế hoạch |
| OAuth Integration | 📋 Kế hoạch |
| Rate Limiting | 📋 Kế hoạch |

---

## 10. TRIỂN KHAI

### 10.1 Triển Khai Local

```bash
# Clone project
git clone <repository-url>
cd rag_vi_cpu_full

# Tạo virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# Cài đặt dependencies
pip install -r requirements.txt

# Cấu hình
cp .env.example .env
# Chỉnh sửa .env theo hướng dẫn

# Build index
python index_and_run.py --build-index --kb default

# Chạy server
python index_and_run.py

# Truy cập: http://localhost:8000
```

### 10.2 Triển Khai Docker

```bash
# Build và chạy
docker-compose up -d

# Với monitoring
docker-compose --profile monitoring up -d

# Xem logs
docker-compose logs -f rag-app
```

### 10.3 Checklist Triển Khai Production

- [ ] Cấu hình file `.env`
- [ ] Tải các models cần thiết
- [ ] Build knowledge base index
- [ ] Cấu hình reverse proxy (nginx)
- [ ] Thiết lập monitoring (Prometheus/Grafana)
- [ ] Cấu hình backup cho data/index

---

## 11. KIỂM THỬ

### 11.1 Tổng Quan Tests

| Chỉ tiêu | Giá trị |
|----------|---------|
| Tổng số tests | 201 |
| Coverage trung bình | ~88% |
| Framework | pytest |

### 11.2 Chi Tiết Test Files

| File | Tests | Coverage | Mô tả |
|------|-------|----------|-------|
| `test_config_values.py` | 15 | 95% | RAGConfig singleton |
| `test_rag_context.py` | 29 | 90% | DI container |
| `test_ask_validation.py` | 24 | 100% | Input validation |
| `test_search.py` | 22 | 85% | Search algorithms |
| `test_compliance.py` | 18 | 90% | Response cleaning |
| `test_retrieval.py` | 20 | 85% | Retrieval & filtering |
| `test_role_rank.py` | 15 | 90% | Role/rank boosting |
| `test_rrf_fusion.py` | 18 | 85% | RRF fusion |
| `test_crag_evaluation.py` | 16 | 80% | CRAG-lite |
| `test_legal_graph.py` | 14 | 80% | Graph RAG |

### 11.3 Lệnh Chạy Tests

```bash
# Chạy tất cả tests
pytest tests/ -v

# Với coverage
pytest tests/ --cov=core

# Test file cụ thể
pytest tests/test_search.py -v

# Test case cụ thể
pytest tests/test_ask_validation.py::TestAskValidation::test_valid_question -v
```

---

## 12. THỐNG KÊ DỰ ÁN

### 12.1 Quy Mô Codebase

| Thành phần | Giá trị |
|------------|---------|
| Tổng Lines of Code | ~27,600 |
| Modules Python | 40+ |
| Unit Tests | 201 |
| API Endpoints | 57 |

### 12.2 Chi Tiết Từng Layer

| Layer | Modules | LOC |
|-------|---------|-----|
| Entry Point | 1 | ~1,700 |
| Core Engine | 22 | ~5,400 |
| Routes | 9 | ~4,200 |
| Frontend | 3 | ~10,300 |
| Tests | 11 | ~2,000 |
| Khác | - | ~4,000 |

### 12.3 API Endpoints

| Category | Count | Prefix |
|----------|-------|--------|
| Ask/Query | 2 | `/ask` |
| API v1 | 15 | `/api/v1/` |
| Analytics | 6 | `/api/analytics/` |
| Knowledge Base | 8 | `/kbs/` |
| Models | 5 | `/models/` |
| Debug | 10 | `/debug/` |
| System | 6 | `/system/` |
| Static | 5 | `/` |
| **Tổng** | **57** | |

---

## 13. KẾ HOẠCH PHÁT TRIỂN

### 13.1 Tính Năng Đang Phát Triển

| Tính năng | Ưu tiên | Tiến độ |
|-----------|---------|---------|
| Authentication (API Key) | P1 | Kế hoạch |
| OAuth Integration | P2 | Kế hoạch |
| Rate Limiting | P2 | Kế hoạch |
| Advanced Analytics | P3 | Kế hoạch |

### 13.2 Cải Tiến Dự Kiến

1. **Hiệu năng:**
   - Tiếp tục tối ưu cache hit rate
   - Cải thiện độ trễ P95

2. **Bảo mật:**
   - Triển khai authentication
   - Thêm rate limiting

3. **Tính năng:**
   - Multi-language support
   - Advanced analytics

### 13.3 Lịch Sử Phiên Bản

| Phiên bản | Ngày | Thay đổi chính |
|-----------|------|----------------|
| v2.3.0 | 01/2025 | Performance optimization, Offline libs, Analytics |
| v2.1.0 | 12/2024 | API versioning, Health checks, Docker |
| v2.0.0 | 12/2024 | Core refactoring, Pydantic, 201 tests |
| v1.0.0 | 11/2024 | Initial release |

---

## PHỤ LỤC

### A. Cấu Trúc Thư Mục Chi Tiết

```
rag_vi_cpu_full/
├── index_and_run.py          # Entry point chính
├── .env                      # Environment configuration
├── app_config.json           # Runtime configuration
├── Dockerfile                # Docker build
├── docker-compose.yml        # Docker compose
├── requirements.txt          # Python dependencies
│
├── core/                     # Core engine (22 modules)
│   ├── config_values.py      # RAGConfig singleton
│   ├── rag_context.py        # Dependency Injection
│   ├── search.py             # Hybrid search, multi-hop
│   ├── async_search.py       # Parallel search
│   ├── rrf_fusion.py         # RRF Fusion
│   ├── crag_evaluation.py    # CRAG-lite
│   ├── legal_graph.py        # Graph RAG
│   ├── cache.py              # Multi-tier cache
│   ├── text_processing.py    # Text utilities
│   ├── responses.py          # Standard responses
│   ├── health.py             # Health & metrics
│   └── ...
│
├── routes/                   # API routes (9 modules)
│   ├── ask.py                # /ask endpoints
│   ├── api_v1.py             # /api/v1/* versioned API
│   ├── analytics.py          # /api/analytics/*
│   ├── knowledge_base.py     # /kbs endpoints
│   ├── models.py             # /models endpoints
│   ├── debug.py              # /debug/* tracing
│   ├── system.py             # /system/* info
│   └── state.py              # AppState singleton
│
├── static/                   # Frontend
│   ├── index.html            # Main UI
│   ├── analytics.html        # Analytics dashboard
│   ├── enhanced_debug_dashboard.html
│   └── libs/                 # Offline libraries
│
├── tests/                    # 201 unit tests
├── docs/                     # Documentation
├── data/                     # Knowledge base documents
├── index/                    # FAISS & BM25 indices
└── models/                   # LLM, Embedding, Reranker
```

### B. Biến Môi Trường Quan Trọng

| Biến | Default | Mô tả |
|------|---------|-------|
| `PORT` | 8000 | Server port |
| `HOST` | 0.0.0.0 | Server host |
| `CTX_LEN` | 8192 | Context window |
| `MAX_TOKENS` | 600 | Max output tokens |
| `HYBRID_ALPHA` | 0.75 | Semantic vs keyword (0-1) |
| `BM25_BOOST` | 1.0 | Keyword boost |
| `CACHE_ENABLED` | true | Enable caching |
| `USE_RAG_FUSION` | false | Enable RRF fusion |
| `USE_CRAG_EVALUATION` | false | Enable CRAG-lite |
| `USE_GRAPH_RAG` | false | Enable Graph RAG |

---

**Tài liệu này được tạo tự động bởi Claude Code Agent**
**Ngày tạo:** 13/01/2025
