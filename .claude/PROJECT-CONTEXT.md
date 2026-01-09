# PROJECT-CONTEXT - RAG Vietnamese CPU Full

## Thông tin dự án
- **Tên**: RAG Vietnamese CPU Full - Hệ thống hỏi đáp thông minh
- **Mục đích**: Hệ thống RAG (Retrieval-Augmented Generation) cho tiếng Việt, chạy offline trên CPU
- **Ngôn ngữ**: Python (Backend), HTML/CSS/JS (Frontend)
- **Framework**: FastAPI

## Cấu trúc chính
```
rag_vi_cpu_full/
├── index_and_run.py      # Main application entry point
├── rag_debugger.py       # Debug/tracing system with auto execution_time
├── routes/               # API routes (FastAPI routers)
│   ├── api_v1.py         # Versioned API endpoints
│   ├── ask.py            # Q&A endpoints
│   ├── models.py         # Model management
│   ├── knowledge_base.py # KB management
│   ├── system.py         # System endpoints
│   ├── analytics.py      # Analytics endpoints
│   ├── debug.py          # Debug endpoints
│   └── state.py          # Shared state management
├── core/                 # Core logic modules
│   ├── chunking.py       # Document chunking (legal_chunk_article_based)
│   ├── query.py          # Query expansion
│   ├── search.py         # Multi-hop context
│   └── text_processing.py # Vietnamese tokenization
├── static/               # Frontend files
│   ├── index.html        # Main UI
│   ├── analytics.html    # Analytics dashboard
│   ├── logging_dashboard.html      # Logging dashboard
│   └── enhanced_debug_dashboard.html # Debug dashboard
├── tests/                # Test suite (156 tests)
├── docs/                 # Documentation
└── debug/                # Debug session files
```

## Trạng thái hiện tại
- **Version**: 2.2.1
- **Tests**: 156 passed
- **Last updated**: 2025-12-22

## Công nghệ sử dụng
| Component | Technology | Ghi chú |
|-----------|------------|---------|
| **Embedding** | vietnamese-bi-encoder | Tối ưu cho tiếng Việt |
| **Vector Store** | FAISS (IndexFlatIP) | CPU-optimized |
| **Keyword Search** | BM25Okapi | Vietnamese tokenizer |
| **Reranker** | BGE cross-encoder (bge-reranker-v2-m3) | Min score 0.15 |
| **LLM** | Qwen2.5-3B (GGUF) | Via llama-cpp-python |
| **Document Parsing** | pypdf, python-docx | Basic extraction |
| **Chunking** | legal_chunk_article_based | Tách theo "Điều" |

## Tính năng chính
- Hybrid search (FAISS + BM25) với weighted fusion
- Role-based boosting (3.0x cho role/rank match)
- Reranking với cross-encoder
- Multi-hop context
- Streaming responses
- Debug tracing với auto execution_time
- Analytics dashboard
- XSS protection

## Ghi chú quan trọng
- Sử dụng `get_app_state()` từ `routes.state` để truy cập shared state
- Frontend dashboards cần Chart.js từ `/static/libs/chart.min.js`
- `rag_debugger.breakpoint()` tự động tính `execution_time` từ breakpoint trước đó nếu không được cung cấp

## Việc đã hoàn thành gần đây
- [x] Cập nhật backend để ghi `execution_time` cho tất cả breakpoints
- [x] Thêm `last_breakpoint_time` vào DebugSession để auto-calculate
- [x] Kiểm tra dashboards hoạt động đúng với execution_time mới
- [x] Phân tích và so sánh architecture với pipeline Docling→LangExtract→LightRAG
- [x] Nghiên cứu công nghệ RAG mới 2024-2025 phù hợp offline/CPU

## Việc cần làm tiếp theo
- [ ] Implement Contextual Retrieval (prepend metadata vào chunks)
- [ ] ONNX quantization cho embedding model (tăng tốc 2-3x)
- [ ] Test với nhiều sessions cùng lúc
- [ ] Commit các thay đổi mới
- [ ] (Tùy chọn) RAPTOR summaries cho câu hỏi tổng hợp
- [ ] (Tùy chọn) LightRAG cho relationship queries

## Upgrade Roadmap (đề xuất)
```
Phase 1 (Ngay): Contextual Retrieval + ONNX embedding
    ↓
Phase 2 (1-2 tuần): Caching layer + Response cache
    ↓
Phase 3 (Tùy chọn): RAPTOR cho câu hỏi tổng hợp
    ↓
Phase 4 (Khi cần): LightRAG cho relationship queries
```

## Các công nghệ đã đánh giá (2024-2025)
| Công nghệ | Phù hợp | Ghi chú |
|-----------|---------|---------|
| Contextual Retrieval | ⭐⭐⭐⭐⭐ | Giảm 49% retrieval failures |
| ONNX Runtime | ⭐⭐⭐⭐⭐ | Tăng tốc CPU 2-3x |
| Late Chunking | ⭐⭐⭐ | Đã có legal chunking tốt |
| RAPTOR | ⭐⭐⭐⭐ | Cho câu hỏi tổng hợp |
| LightRAG | ⭐⭐⭐⭐ | Nhẹ hơn GraphRAG |
| ColBERT | ⭐⭐ | Quá nặng cho CPU |
| GraphRAG (Microsoft) | ⭐⭐ | Resource intensive |
