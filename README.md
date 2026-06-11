# HVHQ RAG Assistant - Chatbot RAG tiếng Việt

## Học viện Hải quân Việt Nam

Hệ thống trợ lý AI hỏi đáp thông minh, chạy **hoàn toàn offline** trên **CPU**, ưu tiên **tiếng Việt**.

**Phiên bản:** 2.5.x | **Cập nhật:** 2026-05-18

---

## Tính Năng Chính

### Core Features
- **RAG với FAISS in-process** - Không cần database server
- **Hybrid Search** - FAISS (semantic) + BM25 (keyword)
- **BGE Reranker v2** - Tăng độ chính xác kết quả
- **Multi-hop Context** - Truy vấn phức tạp với nhiều bước
- **Multi-KB** - Hỗ trợ nhiều knowledge bases

### RAG v2.5 Features (New)
- **Prompt Templates** - Hot-reloadable prompt management (9 templates)
- **Conversation Memory** - Multi-turn chat với sliding window (10 exchanges)
- **Intent Classifier** - Keyword/embedding intent classification (prompt-template selection + metadata)
- **Response Validator** - Response quality validation (citations, hallucination detection)

### Optional Integrations
- **LangChain Adapter** - External RAG integration (HVHQRetriever); not on the default `/ask` path
- **Semantic Router** - DEPRECATED, pending removal (Phase 4); dead in production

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
# Tạo file .env và cấu hình theo nhu cầu
# Xem docs/INSTALLATION.md để biết các biến môi trường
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
# http://localhost:8000  (PORT mặc định, thay đổi qua .env)
```

---

## Tài Liệu

| Document | Mô tả |
|----------|-------|
| [USER_GUIDE.md](docs/USER_GUIDE.md) | Hướng dẫn sử dụng chi tiết cho người dùng cuối |
| [INSTALLATION.md](docs/INSTALLATION.md) | Hướng dẫn cài đặt và triển khai |
| [API_REFERENCE.md](docs/API_REFERENCE.md) | Tài liệu API đầy đủ |
| [system-architecture.md](docs/system-architecture.md) | Kiến trúc hệ thống |
| [codebase-summary.md](docs/codebase-summary.md) | Tổng quan codebase và module reference |
| [project-overview-pdr.md](docs/project-overview-pdr.md) | Product Development Requirements |
| [project-roadmap.md](docs/project-roadmap.md) | Roadmap và lịch sử phiên bản |
| [MODULES.md](docs/MODULES.md) | Chi tiết các module |
| [DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) | Hướng dẫn phát triển |
| [CHANGELOG.md](docs/CHANGELOG.md) | Lịch sử thay đổi |

---

## Cấu Trúc Dự Án

```
rag_vi_cpu_full/
├── index_and_run.py      # Entry point - CLI, startup orchestration (~491 LOC)
├── core/                 # Core engine (33 modules) - RAGConfig, search, context, models, semantic_router, etc.
├── routes/               # API routes (14 modules, 11 registered routers, 88 endpoints)
├── adapters/             # LangChain integration (HVHQRetriever) - optional, off the default /ask path
├── pipelines/            # DEPRECATED, pending removal (Phase 4) - dead in production
├── prompts/              # templates.yaml (9 YAML templates)
├── config/               # intents.yaml
├── static/               # Frontend (index.html, analytics.html, debug dashboards, libs/)
├── scripts/              # Utility scripts
├── _archive/             # Archived dead code
├── tests/                # ~500+ unit tests (33 test files)
├── docs/                 # Documentation
├── data/                 # Knowledge base documents
├── index/                # FAISS & BM25 indices
└── models/               # LLM (models/model/), Embedding, Reranker
```

Xem [docs/codebase-summary.md](docs/codebase-summary.md) để biết chi tiết từng module.

---

## API Endpoints

### Core Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| POST | `/ask` | RAG query (sync) |
| POST | `/ask/stream` | RAG query (streaming) |
| GET | `/kbs` | List knowledge bases |
| POST | `/build-index` | Build/rebuild index |
| POST | `/ask/classify` | Intent classification (v2.5) |
| GET | `/ask/intents` | List intents (v2.5) |
| DELETE | `/ask/clear-history` | Clear session history (v2.5) |
| GET | `/prompts` | List prompt templates (v2.5) |
| POST | `/prompts/reload` | Hot-reload templates (v2.5) |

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

# Kết quả: ~500+ tests passed (33 test files)
```

**Test Coverage:**
- `test_ask_validation.py` - Input validation
- `test_config_values.py` - Configuration
- `test_rag_context.py` - Dependency injection
- `test_search.py` - Search algorithms
- `test_compliance.py` - Response cleaning
- `test_retrieval.py` - Retrieval & filtering
- `test_response_validator.py` - Response quality validation (v2.5)
- `test_intent_classifier.py` - Intent classification (v2.5)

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
LLM_MODELS_DIR=./models/model
EMBEDDING_MODELS_DIR=./models/embedding

# LLM
CTX_LEN=16384
MAX_TOKENS=1500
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

| Version | Date | Highlights |
|---------|------|------------|
| **2.5.x** | May 2026 | Context-starvation fix, hybrid-rag-fix, answer render polish, observability flags |
| **2.5.2** | Apr 2026 | Streaming render stability, Qwen3 answer quality hardening, 500+ tests |
| **2.5.0** | Feb 2025 | Prompt Templates, Conversation Memory, LangChain Adapter, Semantic Router |
| 2.3.0 | Dec 2024 | Offline libs, Analytics, XSS protection |
| 2.1.0 | Dec 2024 | API versioning, Docker, Health checks |
| 2.0.0 | Dec 2024 | Core refactoring (RAGConfig, RAGContext), 156 unit tests |

Xem [CHANGELOG.md](docs/CHANGELOG.md) để biết chi tiết.

---

## License

Internal use - Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam

## Support

- Email: [admin@hvhq.edu.vn]
- Docs: [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
