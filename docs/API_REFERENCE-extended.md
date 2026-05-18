# API Reference - Extended

Phần mở rộng của tài liệu API, bao gồm Prompts, Analytics, Intent Classification, API v1 và Error handling.

---

## Mục Lục

1. [Prompts API](#1-prompts-api)
2. [Intent Classification API](#2-intent-classification-api)
3. [Analytics API](#3-analytics-api)
4. [API v1 (Versioned)](#4-api-v1-versioned)
5. [Error Handling](#5-error-handling)
6. [Rate Limiting](#6-rate-limiting)

---

## 1. Prompts API

API quản lý prompt templates với khả năng hot-reload.

### 1.1 GET /prompts

Lấy danh sách tất cả prompt templates.

**Response:**
```json
{
    "ok": true,
    "data": {
        "templates": {
            "qa_default": "Template mac dinh cho hoi dap RAG",
            "qa_legal": "Template cho cau hoi phap luat/quy dinh",
            "qa_technical": "Template cho cau hoi ky thuat",
            "qa_with_history": "Template co lich su hoi thoai cho multi-turn",
            "qa_strict": "Template che do nghiem ngat",
            "qa_force_vietnamese": "Template bat buoc tra loi bang tieng Viet",
            "qa_simple": "Template don gian cho streaming response",
            "qa_comparison": "Template so sanh nhieu doi tuong",
            "qa_vi_qwen_rag": "Template toi uu cho Vi-Qwen2-RAG model"
        },
        "count": 9,
        "default": "qa_default"
    }
}
```

---

### 1.2 GET /prompts/{template_name}

Lấy thông tin chi tiết một template.

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `template_name` | string | Tên template |

**Response:**
```json
{
    "ok": true,
    "data": {
        "name": "qa_default",
        "description": "Template mac dinh cho hoi dap RAG",
        "variables": ["context", "question", "tail"],
        "system_prompt_preview": "Bạn là trợ lý AI của Học viện Hải quân...",
        "user_prompt_preview": "[THÔNG TIN THAM KHẢO]\n{context}..."
    }
}
```

**Error Response (404):**
```json
{
    "detail": "Template 'unknown' not found"
}
```

---

### 1.3 POST /prompts/reload

Hot-reload tất cả templates từ disk. Chỉ cho phép từ localhost.

**Security:** Localhost only (127.0.0.1, ::1)

**Response:**
```json
{
    "ok": true,
    "data": {
        "status": "reloaded",
        "previous_count": 9,
        "current_count": 9,
        "templates": ["qa_default", "qa_legal", "qa_technical", "qa_with_history", "qa_strict", "qa_force_vietnamese", "qa_simple", "qa_comparison", "qa_vi_qwen_rag"]
    },
    "message": "Templates reloaded successfully"
}
```

**Error Response (403):**
```json
{
    "detail": "Admin operation only allowed from localhost"
}
```

---

## 2. Intent Classification API (Phase 4)

### 2.1 POST /ask/classify

Phan loai intent cua query ma khong thuc thi RAG pipeline.

**Request:**
```json
{
    "question": "Dieu 15 quy dinh gi?"
}
```

**Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `question` | string | Yes | Query to classify (1-10000 chars) |

**Response:**
```json
{
    "success": true,
    "question": "Dieu 15 quy dinh gi?",
    "classification": {
        "intent": "legal",
        "confidence": 0.5,
        "matched_keywords": ["dieu", "quy dinh"],
        "pipeline": "legal",
        "prompt_template": "qa_legal",
        "search_config": {
            "alpha": 0.7,
            "top_k": 8,
            "use_rerank": true
        }
    }
}
```

**Response Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `intent` | string | Detected intent (legal, technical, comparison, definition, general) |
| `confidence` | float | Confidence score (0-1) |
| `matched_keywords` | array | Keywords that matched from query |
| `pipeline` | string | Recommended pipeline for this intent |
| `prompt_template` | string | Template to use for generation |
| `search_config` | object | Optimized search parameters |

**Intent Types:**

| Intent | Description | Example Query |
|--------|-------------|---------------|
| `legal` | Cau hoi phap luat | "Dieu 15 quy dinh gi?" |
| `technical` | Cau hoi ky thuat | "Cach van hanh radar?" |
| `comparison` | So sanh 2+ doi tuong | "So sanh Dieu 15 va Dieu 16?" |
| `definition` | Hoi dinh nghia | "Hai quan la gi?" |
| `general` | Cac cau hoi khac | "Cho toi biet thong tin..." |

---

### 2.2 Intent in /ask Response

Response cua `/ask` endpoint gio bao gom `intent` field:

**Response (partial):**
```json
{
    "answer": "Theo quy dinh...",
    "citations": ["Điều 15 - ten-tai-lieu.pdf"],
    "mode": "rag",
    "kb": "default",
    "intent": {
        "name": "legal",
        "confidence": 0.5,
        "matched_keywords": ["dieu", "quy dinh"],
        "pipeline": "legal"
    },
    "session_id": "sess-1736834520-a1b2c3d4"
}
```

**Note:** Intent classification is backward compatible - clients can ignore this field if not needed.

---

## 3. Analytics API

### 3.1 GET /api/analytics/overview

Thống kê tổng quan.

**Response:**
```json
{
    "ok": true,
    "stats": {
        "total_queries": 1500,
        "avg_response_time": 2.5,
        "queries_today": 45,
        "avg_sources": 4.2
    }
}
```

---

### 3.2 GET /api/analytics/timeseries

Thống kê theo thời gian.

**Query Parameters:**

| Parameter | Type | Default | Options |
|-----------|------|---------|---------|
| `period` | string | "day" | "hour", "day", "week", "month" |
| `limit` | integer | 14 | 1-100 |

**Response:**
```json
{
    "ok": true,
    "data": [
        {"period": "2024-12-20", "count": 45},
        {"period": "2024-12-21", "count": 52}
    ]
}
```

---

### 3.3 GET /api/analytics/response-time

Phân bổ thời gian phản hồi.

**Response:**
```json
{
    "ok": true,
    "distribution": [
        {"range": "0-1s", "count": 50},
        {"range": "1-2s", "count": 120},
        {"range": "2-3s", "count": 80},
        {"range": "3-5s", "count": 40},
        {"range": ">5s", "count": 10}
    ]
}
```

---

### 3.4 GET /api/analytics/kb-stats

Thống kê theo knowledge base.

**Response:**
```json
{
    "ok": true,
    "stats": {
        "default": {
            "total_queries": 800,
            "avg_response_time": 2.3
        },
        "quy_che": {
            "total_queries": 500,
            "avg_response_time": 2.8
        }
    }
}
```

---

### 3.5 GET /api/analytics/popular-words

Từ khóa phổ biến.

**Query Parameters:**

| Parameter | Type | Default |
|-----------|------|---------|
| `limit` | integer | 10 |

**Response:**
```json
{
    "ok": true,
    "words": [
        {"word": "quy định", "count": 85},
        {"word": "giảng viên", "count": 72},
        {"word": "nâng ngạch", "count": 45}
    ]
}
```

---

### 3.6 GET /api/analytics/recent

Các queries gần đây.

**Query Parameters:**

| Parameter | Type | Default |
|-----------|------|---------|
| `limit` | integer | 20 |

**Response:**
```json
{
    "ok": true,
    "queries": [
        {
            "timestamp": "2024-12-21T10:30:00",
            "question": "Điều kiện nâng ngạch?",
            "kb": "default",
            "response_time": 2.5,
            "num_sources": 4,
            "answer_length": 500
        }
    ]
}
```

---

## 4. API v1 (Versioned)

API v1 cung cấp endpoints chuẩn hóa với response format nhất quán.

### 4.1 GET /api/v1/health

Full health check.

**Response:**
```json
{
    "success": true,
    "data": {
        "status": "healthy",
        "timestamp": "2026-05-18T10:30:00",
        "version": "2.5.x",
        "uptime_seconds": 3600,
        "components": {
            "llm": {"name": "llm", "status": "healthy", "latency_ms": 1.2},
            "embedding": {"name": "embedding", "status": "healthy"},
            "kb_manager": {"name": "kb_manager", "status": "healthy"},
            "storage": {"name": "storage", "status": "healthy"}
        },
        "system": {
            "cpu": {"count": 8, "percent": 25.5},
            "memory": {"total_gb": 16, "available_gb": 8, "used_percent": 50}
        }
    }
}
```

---

### 4.2 GET /api/v1/health/live

Kubernetes liveness probe.

**Response:**
```json
{
    "status": "ok",
    "timestamp": "2024-12-21T10:30:00"
}
```

---

### 4.3 GET /api/v1/health/ready

Kubernetes readiness probe.

**Response (ready):**
```json
{
    "status": "ready",
    "timestamp": "2024-12-21T10:30:00"
}
```

**Response (not ready):**
```json
{
    "status": "not_ready",
    "reasons": ["LLM not loaded"],
    "timestamp": "2024-12-21T10:30:00"
}
```

---

### 4.4 GET /api/v1/status

System status.

**Response:**
```json
{
    "success": true,
    "data": {
        "timestamp": "2026-05-18T10:30:00",
        "version": "2.5.x",
        "system": {
            "cpu": {...},
            "memory": {...},
            "disk": {...}
        },
        "models": {
            "llm": "/models/llm/gemma.gguf",
            "embedding": "/models/embedding/bge-m3"
        },
        "knowledge_bases": {
            "total": 3,
            "indexed": 3
        }
    }
}
```

---

### 4.5 GET /api/v1/metrics

Prometheus metrics (text format).

**Response:** `text/plain`
```
# TYPE rag_uptime_seconds gauge
rag_uptime_seconds 3600.00

# TYPE rag_requests_total counter
rag_requests_total{status="success"} 150
rag_requests_total{status="error"} 5

# TYPE rag_latency_seconds histogram
rag_latency_seconds_bucket{le="0.5"} 50
rag_latency_seconds_bucket{le="1.0"} 100
```

---

### 4.6 GET /api/v1/metrics/json

Metrics in JSON format.

**Response:**
```json
{
    "success": true,
    "data": {
        "counters": {
            "rag_requests_total": {"success": 150, "error": 5}
        },
        "gauges": {
            "rag_uptime_seconds": 3600,
            "rag_cpu_percent": 25.5
        },
        "histograms": {
            "rag_latency_seconds": {
                "count": 155,
                "sum": 387.5,
                "buckets": {...}
            }
        }
    }
}
```

---

### 4.7 GET /api/v1/knowledge-bases

List KBs với pagination.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `page` | integer | 1 | Số trang |
| `page_size` | integer | 20 | Số items/trang (1-100) |
| `search` | string | null | Filter theo tên |

**Response:**
```json
{
    "success": true,
    "data": [
        {"name": "default", "display_name": "Default", ...}
    ],
    "pagination": {
        "page": 1,
        "page_size": 20,
        "total_items": 3,
        "total_pages": 1,
        "has_next": false,
        "has_prev": false
    }
}
```

---

### 4.8 GET /api/v1/dashboard/summary

Dashboard summary data.

**Response:**
```json
{
    "success": true,
    "data": {
        "timestamp": "2024-12-21T10:30:00",
        "system": {
            "status": "healthy",
            "cpu_percent": 25.5,
            "memory_percent": 50.0,
            "memory_available_mb": 8192
        },
        "models": {
            "llm_loaded": true,
            "llm_name": "gemma-2b.Q4_K_M.gguf",
            "embedding_loaded": true,
            "embedding_name": "bge-m3"
        },
        "knowledge_bases": {
            "total_count": 3,
            "indexed_count": 3,
            "total_documents": 45,
            "total_chunks": 380
        },
        "activity": {
            "queries_today": 52,
            "avg_response_time": 2.3
        }
    }
}
```

---

### 4.9 GET /api/v1/info

API info và capabilities.

**Response:**
```json
{
    "success": true,
    "data": {
        "api_version": "v1",
        "app_version": "2.5.x",
        "capabilities": [
            "rag_query",
            "streaming",
            "multi_kb",
            "hybrid_search",
            "reranking",
            "prompt_templates",
            "conversation_memory",
            "semantic_router"
        ],
        "endpoints": {
            "health": "/api/v1/health",
            "metrics": "/api/v1/metrics",
            "knowledge_bases": "/api/v1/knowledge-bases",
            "status": "/api/v1/status",
            "dashboard": "/api/v1/dashboard/summary"
        }
    }
}
```

---

## 5. Error Handling

### 5.1 Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `INVALID_REQUEST` | 400 | Request không hợp lệ |
| `INVALID_QUESTION` | 400 | Câu hỏi không hợp lệ |
| `KB_NOT_FOUND` | 404 | KB không tồn tại |
| `MODEL_NOT_FOUND` | 404 | Model không tồn tại |
| `INDEX_NOT_FOUND` | 404 | Index không tồn tại |
| `VALIDATION_ERROR` | 422 | Lỗi validation |
| `INTERNAL_ERROR` | 500 | Lỗi server |
| `SERVICE_UNAVAILABLE` | 503 | Service không khả dụng |

### 5.2 Error Response Format

```json
{
    "success": false,
    "error": "Detailed error message",
    "code": "ERROR_CODE",
    "details": {
        "field": "question",
        "reason": "must be at least 1 character"
    }
}
```

---

## 6. Rate Limiting

Hiện tại chưa có rate limiting. Khuyến nghị:

- Client-side: Debounce requests (300ms)
- Server-side: Implement rate limiting cho production

---

## Tài Liệu Liên Quan

- [API_REFERENCE.md](./API_REFERENCE.md) - Core endpoints