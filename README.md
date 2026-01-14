# HVHQ RAG Assistant - Chatbot RAG tiếng Việt

## Học viện Hải quân Việt Nam

Hệ thống trợ lý AI hỏi đáp thông minh, chạy **hoàn toàn offline** trên **CPU**, ưu tiên **tiếng Việt**.

**Phiên bản:** 2.3.0 | **Cập nhật:** Tháng 01/2025

---

## Tính Năng Chính

### Core Features
- **RAG với FAISS in-process** - Không cần database server
- **Hybrid Search** - FAISS (semantic) + BM25 (keyword)
- **BGE Reranker v2** - Tăng độ chính xác kết quả
- **Multi-hop Context** - Truy vấn phức tạp với nhiều bước
- **Multi-KB** - Hỗ trợ nhiều knowledge bases

### UI & UX
- Giao diện web responsive (Dark/Light theme)
- **Streaming mode** - Hiển thị real-time response
- **Force Vietnamese** - Đảm bảo LLM trả lời tiếng Việt
- Citation với nguồn tài liệu
- **Analytics Dashboard** - Thống kê sử dụng

### API & Infrastructure (v2.0+)
- **API Versioning** - `/api/v1/*` endpoints
- **Standard Responses** - Consistent JSON format
- **Health Checks** - Kubernetes ready (liveness/readiness)
- **Prometheus Metrics** - Monitoring integration
- **Docker Support** - Containerized deployment

### Security
- **XSS Protection** - DOMPurify sanitization
- **Input Validation** - Pydantic validators
- **Offline Libraries** - Không phụ thuộc CDN

---

## Quick Start

### 1. Yêu Cầu
- Python 3.10-3.11
- RAM: 16GB+ (khuyến nghị 32GB)
- CPU: 4+ cores

### 2. Cài Đặt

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
```

### 3. Cấu Hình

```bash
cp .env.example .env
# Chỉnh sửa .env theo hướng dẫn
```

### 4. Tải Models

Xem [docs/INSTALLATION.md](docs/INSTALLATION.md#4-cài-đặt-models) để tải:
- **LLM**: Gemma 2B/Vistral 7B (GGUF format)
- **Embedding**: bge-m3/vietnamese-bi-encoder
- **Reranker**: bge-reranker-v2-m3

### 5. Build Index & Run

```bash
# Build index
python index_and_run.py --build-index --kb default

# Chạy server
python index_and_run.py

# Mở trình duyệt
# http://localhost:8000
```

---

## Tài Liệu

| Document | Mô tả |
|----------|-------|
| [USER_GUIDE.md](docs/USER_GUIDE.md) | Hướng dẫn sử dụng chi tiết cho người dùng cuối |
| [INSTALLATION.md](docs/INSTALLATION.md) | Hướng dẫn cài đặt và triển khai |
| [API_REFERENCE.md](docs/API_REFERENCE.md) | Tài liệu API đầy đủ |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Kiến trúc hệ thống |
| [MODULES.md](docs/MODULES.md) | Chi tiết các module |
| [DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) | Hướng dẫn phát triển |
| [CHANGELOG.md](docs/CHANGELOG.md) | Lịch sử thay đổi |

---

## Cấu Trúc Dự Án

```
rag_vi_cpu_full/
├── index_and_run.py          # Entry point chính
├── .env                      # Environment configuration
├── app_config.json           # Runtime configuration
├── Dockerfile                # Docker build
├── docker-compose.yml        # Docker compose
│
├── core/                     # Core engine
│   ├── config_values.py      # RAGConfig singleton
│   ├── rag_context.py        # Dependency Injection
│   ├── search.py             # Hybrid search, multi-hop
│   ├── text_processing.py    # Text utilities
│   ├── responses.py          # Standard API responses
│   ├── health.py             # Health checks & metrics
│   └── async_utils.py        # Async utilities
│
├── routes/                   # API routes
│   ├── ask.py                # /ask endpoints
│   ├── api_v1.py             # /api/v1/* versioned API
│   ├── analytics.py          # /api/analytics/*
│   ├── knowledge_base.py     # /kbs endpoints
│   └── models.py             # /models endpoints
│
├── static/                   # Frontend
│   ├── index.html            # Main UI
│   ├── analytics.html        # Analytics dashboard
│   └── libs/                 # Offline libraries
│       ├── chart.min.js
│       ├── marked.min.js
│       └── purify.min.js
│
├── scripts/                  # Utility scripts
│   ├── check_and_install_packages.py
│   ├── download_vietnamese_model.py
│   └── update_config.py
│
├── tests/                    # 201 unit tests
├── docs/                     # Documentation
├── data/                     # Knowledge base documents
├── index/                    # FAISS & BM25 indices
└── models/                   # LLM, Embedding, Reranker
```

---

## API Endpoints

### Core Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| POST | `/ask` | RAG query (sync) |
| POST | `/ask/stream` | RAG query (streaming) |
| GET | `/kbs` | List knowledge bases |
| POST | `/build-index` | Build/rebuild index |

### API v1 (Versioned)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/api/v1/health` | Full health check |
| GET | `/api/v1/health/live` | Liveness probe |
| GET | `/api/v1/health/ready` | Readiness probe |
| GET | `/api/v1/metrics` | Prometheus metrics |
| GET | `/api/v1/dashboard/summary` | Dashboard data |
| GET | `/api/v1/knowledge-bases` | List KBs (paginated) |

### Analytics

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/api/analytics/overview` | Thống kê tổng quan |
| GET | `/api/analytics/timeseries` | Queries theo thời gian |
| GET | `/api/analytics/popular-words` | Từ khóa phổ biến |

Xem [API_REFERENCE.md](docs/API_REFERENCE.md) để biết chi tiết.

---

## Testing

```bash
# Chạy tất cả tests
pytest tests/ -v

# Kết quả: 201 tests passed
```

**Test Coverage:**
- `test_ask_validation.py` - Input validation
- `test_config_values.py` - Configuration
- `test_rag_context.py` - Dependency injection
- `test_search.py` - Search algorithms
- `test_compliance.py` - Response cleaning
- `test_retrieval.py` - Retrieval & filtering

---

## Docker Deployment

```bash
# Build & run
docker-compose up -d

# Với monitoring
docker-compose --profile monitoring up -d

# Xem logs
docker-compose logs -f rag-app
```

---

## Configuration

### Environment Variables (.env)

```env
# Directories
DATA_DIR=./data
INDEX_DIR=./index
LLM_MODELS_DIR=./models/llm
EMBEDDING_MODELS_DIR=./models/embedding

# LLM
CTX_LEN=16384
MAX_TOKENS=2048
TEMPERATURE=0.3

# Server
HOST=0.0.0.0
PORT=8000
```

---

## Troubleshooting

### Streaming không hoạt động
- Kiểm tra checkbox "Streaming" trong UI
- Fallback tự động về non-streaming nếu lỗi

### Out of memory
- Giảm `CTX_LEN` trong .env
- Sử dụng model GGUF nhỏ hơn (Q4_K_M)

### Không tìm thấy thông tin
- Kiểm tra KB đã được chọn đúng
- Rebuild index sau khi thêm tài liệu

Xem thêm: [USER_GUIDE.md#10-xử-lý-sự-cố](docs/USER_GUIDE.md#10-xử-lý-sự-cố)

---

## Version History

### v2.3.0 (Dec 2024)
- Offline libraries (Chart.js, Marked.js, DOMPurify)
- Analytics backend & dashboard
- XSS protection
- NotificationManager, debounce, CacheManager

### v2.1.0 (Dec 2024)
- API versioning (/api/v1/*)
- Standard responses & pagination
- Health checks & Prometheus metrics
- Docker support

### v2.0.0 (Dec 2024)
- Core refactoring (RAGConfig, RAGContext)
- Input validation (Pydantic)
- 201 unit tests

Xem [CHANGELOG.md](docs/CHANGELOG.md) để biết chi tiết.

---

## License

Internal use - Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam

## Support

- Email: [admin@hvhq.edu.vn]
- Docs: [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
