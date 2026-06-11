# Product Development Requirements (PDR) - RAG Vietnamese CPU

**Phiên bản:** 2.5.x | **Cập nhật:** 2026-05-18

---

## 1. Tổng Quan Dự Án

### 1.1 Mô Tả

Hệ thống RAG (Retrieval-Augmented Generation) tiếng Việt cho Học viện Hải quân Việt Nam. Hỗ trợ hỏi đáp thông minh dựa trên cơ sở tri thức nội bộ, chạy hoàn toàn offline trên CPU.

### 1.2 Mục Tiêu

| Mục tiêu | Mô tả |
|----------|-------|
| **Offline Operation** | Hoạt động không cần internet |
| **CPU-only** | Không yêu cầu GPU |
| **Vietnamese-first** | Ưu tiên tiếng Việt |
| **Legal Domain** | Tối ưu cho văn bản pháp luật, nội quy |
| **Production Ready** | Sẵn sàng triển khai production |

### 1.3 Stakeholders

| Role | Responsibilities |
|------|------------------|
| End Users | Tra cứu, hỏi đáp |
| Administrators | Quản lý KB, monitoring |
| Developers | Maintenance, extensions |

---

## 2. Yêu Cầu Chức Năng

### 2.1 Core Features

| ID | Feature | Priority | Status |
|----|---------|----------|--------|
| F001 | Hỏi đáp RAG (sync/stream) | P0 | Done |
| F002 | Hybrid Search (FAISS + BM25) | P0 | Done |
| F003 | BGE Reranker | P0 | Done |
| F004 | Multi-hop Context | P1 | Done |
| F005 | Multi-KB Support | P1 | Done |
| F006 | Vietnamese Text Processing | P0 | Done |

### 2.2 Advanced RAG (v2.3)

| ID | Feature | Priority | Status |
|----|---------|----------|--------|
| F007 | RRF Fusion | P2 | Done |
| F008 | CRAG-lite Evaluation | P2 | Done |
| F009 | Graph RAG (Legal) | P2 | Done |
| F010 | Multi-tier Caching | P1 | Done |
| F011 | Parallel Search | P1 | Done |

### 2.3 API & Infrastructure

| ID | Feature | Priority | Status |
|----|---------|----------|--------|
| F012 | API Versioning | P1 | Done |
| F013 | Standard Responses | P1 | Done |
| F014 | Health Checks | P1 | Done |
| F015 | Prometheus Metrics | P2 | Done |
| F016 | Docker Support | P1 | Done |

### 2.4 UI/UX

| ID | Feature | Priority | Status |
|----|---------|----------|--------|
| F017 | Streaming Response | P1 | Done |
| F018 | Dark/Light Theme | P2 | Done |
| F019 | Analytics Dashboard | P2 | Done |
| F020 | Debug Dashboard | P3 | Done |
| F021 | Citation Display | P1 | Done |

### 2.5 RAG v2.5 Features (New)

| ID | Feature | Priority | Status |
|----|---------|----------|--------|
| F030 | Prompt Templates | P1 | Done |
| F031 | Conversation Memory | P1 | Done |
| F032 | LangChain Adapter | P2 | Done |
| F033 | Semantic Router | P1 | Done |
| F034 | Response Validator | P1 | Done |

### 2.6 Security

| ID | Feature | Priority | Status |
|----|---------|----------|--------|
| F022 | Input Validation | P0 | Done |
| F023 | XSS Protection | P1 | Done |
| F024 | Offline Libraries | P1 | Done |
| F025 | Authentication | P1 | Planned v2.6 |
| F026 | Rate Limiting | P2 | Planned v2.6 |

---

## 3. Yêu Cầu Phi Chức Năng

### 3.1 Performance

| Metric | Requirement | Current |
|--------|-------------|---------|
| Query Latency (P50) | < 3s | ~2.5s |
| Query Latency (P95) | < 8s | ~6s |
| Concurrent Users | 10+ | Supported |
| Cache Hit Rate | > 30% | ~35% |

### 3.2 Scalability

| Metric | Requirement |
|--------|-------------|
| Documents per KB | 10,000+ |
| Knowledge Bases | 50+ |
| Total Documents | 100,000+ |

### 3.3 Reliability

| Metric | Requirement |
|--------|-------------|
| Uptime | 99.5% |
| MTTR | < 30 minutes |
| Data Loss | Zero |

### 3.4 Hardware Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| CPU | 4 cores | 8+ cores |
| RAM | 16GB | 32GB |
| Storage | 50GB | 100GB |
| GPU | Not required | Optional |

### 3.5 Software Requirements

| Component | Version |
|-----------|---------|
| Python | 3.10-3.11 |
| OS | Linux/Windows/macOS |
| Docker | 20.10+ (optional) |

---

## 4. Kiến Trúc Hệ Thống

### 4.1 High-Level Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Frontend  │────▶│   FastAPI   │────▶│  Core RAG   │
│   (static/) │     │   Server    │     │   Engine    │
└─────────────┘     └─────────────┘     └─────────────┘
                           │                   │
                    ┌──────┴──────┐     ┌──────┴──────┐
                    │   Routes    │     │   Models    │
                    │   Layer     │     │   Layer     │
                    └─────────────┘     └─────────────┘
```

### 4.2 Component Summary

| Layer | Components | LOC |
|-------|------------|-----|
| Entry Point | index_and_run.py | ~491 (refactored) |
| Core Engine | core/ (33 modules) | ~10,455+ |
| Routes | routes/ (14 modules) | ~4,428 (88 endpoints) |
| Adapters | adapters/ (2 modules) | ~393 |
| Pipelines | pipelines/ (7 modules) | ~309 |
| Tests | tests/ (31 files) | ~5,019+ |
| **Total** | | **~20,000+** |

### 4.3 Key Design Patterns

| Pattern | Usage |
|---------|-------|
| Singleton | RAGConfig, RAGContext, AppState, RAGCache, PromptManager, ConversationManager, IntentClassifier, ResponseValidator (SemanticRouter deprecated, pending removal) |
| Dependency Injection | Core functions via RAGContext |
| Factory | Lazy model loading |
| Standard Response | Consistent API responses |
| Pipeline Strategy | Intent-based routing to specialized pipelines (v2.5) |
| Graceful Degradation | Optional dependencies like LangChain (v2.5) |

---

## 5. API Specification

### 5.1 Endpoints Summary

| Category | Count | Prefix |
|----------|-------|--------|
| Ask/Query | 8 | `/ask` |
| Prompts | 3 | `/prompts` |
| API v1 | 15 | `/api/v1/` |
| Analytics | 6 | `/api/analytics/` |
| Knowledge Base | 8 | `/kbs/` |
| Models | 5 | `/models/` |
| Debug | 10 | `/debug/` |
| System | 6 | `/system/` |
| Config | 8 | `/config/` |
| Embedding/Migration | 10 | `/embedding/`, `/migration/` |
| Logging | 4 | `/logging/` |
| Static | 5 | `/` |
| **Total** | **88** | |

### 5.2 Core Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/ask` | RAG query (sync) |
| POST | `/ask/stream` | RAG query (streaming) |
| GET | `/api/v1/health` | Health check |
| GET | `/api/v1/metrics` | Prometheus metrics |
| GET | `/kbs` | List knowledge bases |

### 5.3 Request/Response Format

**Ask Request:**
```json
{
    "question": "Điều kiện nghỉ phép?",
    "kb": "noi_quy",
    "top_k": 5,
    "stream": false
}
```

**Success Response:**
```json
{
    "success": true,
    "data": {
        "answer": "...",
        "sources": [...],
        "session_id": "..."
    },
    "timestamp": "2025-01-13T00:00:00"
}
```

---

## 6. Configuration

### 6.1 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | 8686 | Server port |
| `CTX_LEN` | 16384 | Context window |
| `HYBRID_ALPHA` | 0.75 | Semantic vs keyword (0-1) |
| `BM25_BOOST` | 1.0 | Keyword boost |
| `CACHE_ENABLED` | true | Enable caching |
| `USE_RAG_FUSION` | false | Enable RRF fusion |
| `USE_CRAG_EVALUATION` | false | Enable CRAG-lite |
| `USE_GRAPH_RAG` | false | Enable Graph RAG |

### 6.2 Model Configuration

| Model | Path | Format |
|-------|------|--------|
| LLM (default) | models/model/Qwen2.5-3B-Instruct-Q5_K_M.gguf | GGUF |
| LLM (alt) | models/model/Gemma-4-E2B-it-Q4_K_M.gguf | GGUF |
| Embedding | models/embedding/bge-m3 | SentenceTransformer |
| Reranker | models/bge-reranker-v2-m3 | CrossEncoder |

---

## 7. Testing

### 7.1 Test Coverage

| Module | Tests | Coverage |
|--------|-------|----------|
| config_values | 15 | 95% |
| rag_context | 29 | 90% |
| ask_validation | 24 | 100% |
| search | 22 | 85% |
| compliance | 18 | 90% |
| retrieval | 20 | 85% |
| role_rank | 15 | 90% |
| rrf_fusion | 18 | 85% |
| crag_evaluation | 16 | 80% |
| legal_graph | 14 | 80% |
| prompt_manager | 12 | 90% |
| conversation_memory | 18 | 85% |
| langchain_adapter | 15 | 85% |
| semantic_router | 20 | 90% |
| intent_classifier | 20+ | 85% |
| response_validator | 20+ | 85% |
| streaming/quality (Apr-May 2026) | 100+ | 85% |
| **Total** | **~500+** | **~88%** |
| **Test Files** | **31** | |

### 7.2 Test Commands

```bash
pytest tests/ -v              # All tests
pytest tests/ --cov=core      # With coverage
pytest tests/test_search.py   # Specific file
```

---

## 8. Deployment

### 8.1 Local Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python index_and_run.py
```

### 8.2 Docker Deployment

```bash
docker-compose up -d                           # Basic
docker-compose --profile monitoring up -d      # With monitoring
```

### 8.3 Production Checklist

- [ ] Configure `.env` file
- [ ] Download required models
- [ ] Build knowledge base index
- [ ] Configure reverse proxy (nginx)
- [ ] Set up monitoring (Prometheus/Grafana)
- [ ] Configure backup for data/index

---

## 9. Acceptance Criteria

### 9.1 Functional

| ID | Criteria | Status |
|----|----------|--------|
| AC001 | User can ask questions in Vietnamese | Pass |
| AC002 | System returns relevant answers with sources | Pass |
| AC003 | Streaming mode displays real-time response | Pass |
| AC004 | Multiple knowledge bases supported | Pass |
| AC005 | Analytics dashboard shows usage stats | Pass |
| AC006 | Prompt templates hot-reloadable without restart (9 templates) | Pass |
| AC007 | Conversation memory persists multi-turn sessions (sliding window 10) | Pass |
| AC008 | Semantic router routes queries to correct pipeline | Pass |
| AC009 | Streaming final render stable: no citation artifacts, no answer regression, wrong-KB returns not-found | Pass |

### 9.2 Non-Functional

| ID | Criteria | Status |
|----|----------|--------|
| AC010 | Query response < 8s (P95) | Pass |
| AC011 | System runs on CPU only | Pass |
| AC012 | No external network required | Pass |
| AC013 | Docker deployment works | Pass |
| AC014 | All ~500+ tests pass | Pass |

---

## 10. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| LLM hallucination | High | CRAG evaluation, source citation |
| Memory overflow | High | Token limits, batch processing |
| Slow queries | Medium | Caching, parallel search |
| Security breach | High | Input validation, XSS protection |
| Model drift | Medium | Version control, testing |

---

## 11. Xem Thêm

- [codebase-summary.md](./codebase-summary.md) - Chi tiết codebase
- [system-architecture.md](./system-architecture.md) - Kiến trúc hệ thống
- [project-roadmap.md](./project-roadmap.md) - Roadmap phát triển
- [code-standards.md](./code-standards.md) - Coding conventions
