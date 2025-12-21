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
├── routes/               # API routes (FastAPI routers)
│   ├── api_v1.py         # Versioned API endpoints
│   ├── ask.py            # Q&A endpoints
│   ├── models.py         # Model management
│   ├── knowledge_base.py # KB management
│   ├── system.py         # System endpoints
│   ├── analytics.py      # Analytics endpoints
│   ├── debug.py          # Debug endpoints
│   └── state.py          # Shared state management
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
- **Version**: 2.2.0
- **Tests**: 156 passed
- **Last updated**: 2025-12-21

## Tính năng chính
- Hybrid search (FAISS + BM25)
- Reranking với cross-encoder
- Multi-hop context
- Streaming responses
- Debug tracing
- Analytics dashboard
- XSS protection

## Ghi chú quan trọng
- Sử dụng `get_app_state()` từ `routes.state` để truy cập shared state
- Frontend dashboards cần Chart.js từ `/static/libs/chart.min.js`
- Debug traces tính thời gian từ timestamps khi `execution_time` = 0
