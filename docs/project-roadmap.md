# Project Roadmap - RAG Vietnamese CPU

**Phiên bản:** 2.3.0 | **Cập nhật:** 2025-01-13

---

## Version History

| Version | Date | Status | Highlights |
|---------|------|--------|------------|
| 1.x | 2024 Q3 | Completed | Initial RAG system |
| 2.0.0 | 2024-12-21 | Completed | Core refactoring |
| 2.1.0 | 2024-12-21 | Completed | API versioning, Docker |
| 2.2.0 | 2024-12-21 | Completed | Analytics, XSS protection |
| 2.3.0 | 2025-01-12 | Completed | Pipeline optimization |
| 2.4.0 | 2025 Q1 | Planned | Authentication, Rate limiting |
| 3.0.0 | 2025 Q2 | Planned | Multi-language, GPU support |

---

## Completed Features

### v2.3.0 - Pipeline Optimization (Jan 2025)

#### Phase 1: Config Tuning
- [x] `HYBRID_ALPHA`: 0.9 → 0.75 (better semantic/keyword balance)
- [x] `BM25_BOOST`: 0.7 → 1.0 (full keyword matching)
- [x] `HYBRID_POOL`: 60 → 40 (reduced pool size)
- [x] `CACHE_SEMANTIC_THRESHOLD`: 0.92 → 0.88 (more cache hits)
- [x] `MAX_CONTEXT_TOKENS`: 12000 → 6144 (50% reduction)
- [x] Added `_safe_float_range()` for config validation

#### Phase 2: Enhanced Caching
- [x] `CACHE_EMBEDDING_SIZE`: 5000 (LRU embedding cache)
- [x] `CACHE_RERANK_SIZE`: 10000 (rerank score cache)
- [x] `CACHE_RETRIEVAL_TTL`: 1800 (30min retrieval cache)
- [x] Multi-tier caching architecture (Exact, Semantic, Embedding, Rerank)

#### Phase 3: Reranker Optimization
- [x] `RERANKER_USE_FP16`: true (faster inference)
- [x] `RERANKER_BATCH_SIZE`: 8 (batch processing)
- [x] `RERANKER_MAX_CANDIDATES`: 6 → 4 (reduced candidates)
- [x] `RERANKER_MIN_SCORE`: 0.15 (score threshold)

#### Phase 4: LLM Optimization
- [x] `LLM_N_BATCH`: 512 (batch prompt processing)
- [x] `LLM_USE_MMAP`: true (memory-mapped model)
- [x] `CTX_LEN`: 16384 → 8192 (faster inference)

#### Phase 5: Parallel Search
- [x] `USE_PARALLEL_SEARCH`: true
- [x] `PARALLEL_SEARCH_WORKERS`: 2
- [x] ThreadPoolExecutor for FAISS+BM25 parallel

#### Advanced RAG Features
- [x] RRF Fusion (`core/rrf_fusion.py`)
- [x] CRAG-lite evaluation (`core/crag_evaluation.py`)
- [x] Graph RAG for legal docs (`core/legal_graph.py`)
- [x] Async search (`core/async_search.py`)

#### Tests
- [x] `test_rrf_fusion.py` (18 tests)
- [x] `test_crag_evaluation.py` (16 tests)
- [x] `test_legal_graph.py` (14 tests)
- [x] Total: 201 tests (from 156)

### v2.2.0 - Frontend & Analytics (Dec 2024)

- [x] Offline libraries (Chart.js, Marked.js, DOMPurify)
- [x] Analytics backend (`routes/analytics.py`)
- [x] Analytics dashboard (`static/analytics.html`)
- [x] XSS protection (DOMPurify sanitization)
- [x] NotificationManager, debounce, CacheManager
- [x] Dashboard summary endpoint

### v2.1.0 - API & Infrastructure (Dec 2024)

- [x] API versioning (`/api/v1/*`)
- [x] Standard response format (`core/responses.py`)
- [x] Health checks (`core/health.py`)
- [x] Prometheus metrics
- [x] Docker support (Dockerfile, docker-compose.yml)
- [x] Kubernetes probes (liveness, readiness)
- [x] Pagination support

### v2.0.0 - Core Refactoring (Dec 2024)

- [x] RAGConfig singleton (`core/config_values.py`)
- [x] RAGContext DI container (`core/rag_context.py`)
- [x] Ask endpoints moved to `routes/ask.py`
- [x] AppState bridge (`routes/state.py`)
- [x] Pydantic input validation
- [x] 156 unit tests

---

## Planned Features

### v2.4.0 - Security & Reliability (Q1 2025)

#### Authentication
- [ ] API key authentication
- [ ] OAuth 2.0 support
- [ ] User session management
- [ ] Role-based access control (RBAC)

#### Rate Limiting
- [ ] Request rate limiting per IP
- [ ] Token bucket algorithm
- [ ] Rate limit headers
- [ ] Configurable limits per endpoint

#### Reliability
- [ ] Circuit breaker pattern
- [ ] Graceful degradation
- [ ] Request retry with backoff
- [ ] Timeout configuration per endpoint

#### Monitoring
- [ ] Distributed tracing (OpenTelemetry)
- [ ] Custom Grafana dashboards
- [ ] Alerting rules
- [ ] Performance baselines

### v3.0.0 - Multi-language & GPU (Q2 2025)

#### Multi-language Support
- [ ] English language support
- [ ] Language detection
- [ ] Cross-lingual search
- [ ] Multi-language embeddings

#### GPU Acceleration
- [ ] CUDA support for embeddings
- [ ] GPU reranking
- [ ] Mixed precision inference
- [ ] Multi-GPU support

#### Advanced Features
- [ ] Conversation memory persistence
- [ ] Document summarization
- [ ] Question generation
- [ ] Feedback learning

### v3.1.0 - Enterprise Features (Q3 2025)

#### Multi-tenancy
- [ ] Tenant isolation
- [ ] Per-tenant KB management
- [ ] Usage quotas
- [ ] Billing integration

#### Administration
- [ ] Admin dashboard
- [ ] User management UI
- [ ] KB management UI
- [ ] Analytics reporting

#### Integration
- [ ] Webhook notifications
- [ ] External API connectors
- [ ] SSO integration
- [ ] Audit logging

---

## Technical Debt

### High Priority

| Item | Status | Notes |
|------|--------|-------|
| Update `top_k` range in docs | Pending | 1-15 → 1-50 |
| Consolidate port documentation | Pending | 8000 is correct |
| Update test count in README | Pending | 156 → 201 |
| Document new v2.3 modules | Done | rrf_fusion, crag_evaluation, legal_graph |

### Medium Priority

| Item | Status | Notes |
|------|--------|-------|
| Add API rate limiting | Planned v2.4 | |
| Implement request caching headers | Planned | |
| Add request ID to all responses | Partial | |
| Standardize error codes | Done | |

### Low Priority

| Item | Status | Notes |
|------|--------|-------|
| Migrate to async handlers | Partial | Some routes still sync |
| Add OpenAPI examples | Planned | |
| Improve test coverage | Ongoing | Target: 90% |
| Performance benchmarks | Planned | |

---

## Performance Targets

### Current (v2.3.0)

| Metric | Target | Actual |
|--------|--------|--------|
| Query latency (P50) | < 3s | ~2.5s |
| Query latency (P95) | < 8s | ~6s |
| Cache hit rate | > 30% | ~35% |
| Memory usage | < 8GB | ~6GB |

### Planned (v3.0.0)

| Metric | Target |
|--------|--------|
| Query latency (P50) | < 1.5s |
| Query latency (P95) | < 4s |
| Cache hit rate | > 50% |
| GPU memory | < 4GB |

---

## Documentation Roadmap

### Completed

- [x] README.md - Project overview
- [x] docs/codebase-summary.md - Codebase structure
- [x] docs/code-standards.md - Coding conventions
- [x] docs/system-architecture.md - Architecture docs
- [x] docs/CHANGELOG.md - Version history
- [x] docs/API_REFERENCE.md - API documentation
- [x] docs/INSTALLATION.md - Setup guide
- [x] docs/USER_GUIDE.md - User manual

### Planned

- [ ] docs/deployment-guide.md - Production deployment
- [ ] docs/performance-tuning.md - Performance guide
- [ ] docs/troubleshooting.md - Common issues
- [ ] docs/contributing.md - Contribution guide

---

## Release Process

### Version Numbering

```
MAJOR.MINOR.PATCH

MAJOR: Breaking changes
MINOR: New features (backward compatible)
PATCH: Bug fixes
```

### Release Checklist

1. [ ] Update version in `index_and_run.py`
2. [ ] Update version in `README.md`
3. [ ] Update `docs/CHANGELOG.md`
4. [ ] Run all tests (`pytest tests/ -v`)
5. [ ] Build Docker image
6. [ ] Tag release (`git tag v2.3.0`)
7. [ ] Update documentation

---

## Contributors

- Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam
- Claude Code Assistant (refactoring, documentation)

---

## Xem Thêm

- [CHANGELOG.md](./CHANGELOG.md) - Chi tiết thay đổi
- [codebase-summary.md](./codebase-summary.md) - Cấu trúc code
- [system-architecture.md](./system-architecture.md) - Kiến trúc
