# API Reference - Tài Liệu API Chi Tiết

Tài liệu tham khảo đầy đủ cho tất cả API endpoints của HVHQ RAG Assistant.

---

## Mục Lục

1. [Tổng Quan](#1-tổng-quan)
2. [Authentication](#2-authentication)
3. [Core Endpoints](#3-core-endpoints)
4. [Knowledge Base API](#4-knowledge-base-api)
5. [Models API](#5-models-api)
6. [Prompts API](#6-prompts-api)
7. [Analytics API](#7-analytics-api)
8. [API v1 (Versioned)](#8-api-v1-versioned)
9. [Error Handling](#9-error-handling)
10. [Rate Limiting](#10-rate-limiting)

---

## 1. Tổng Quan

### 1.1 Base URL

```
http://localhost:8686
```

### 1.2 Content Types

| Request | Response |
|---------|----------|
| `application/json` | `application/json` |
| `multipart/form-data` (upload) | `text/event-stream` (streaming) |

### 1.3 Response Format

**Success Response:**
```json
{
    "ok": true,
    "data": { ... },
    "message": "optional message"
}
```

**Error Response:**
```json
{
    "ok": false,
    "error": "Error description",
    "code": "ERROR_CODE"
}
```

**API v1 Response (Standard):**
```json
{
    "success": true,
    "data": { ... },
    "error": null,
    "timestamp": "2024-12-21T10:30:00",
    "request_id": "optional-id"
}
```

---

## 2. Authentication

Hiện tại hệ thống **không yêu cầu authentication** cho các API nội bộ.

Trong môi trường production, nên thêm:
- API Key authentication
- JWT tokens
- IP whitelist

---

## 3. Core Endpoints

### 3.1 POST /ask

Gửi câu hỏi và nhận câu trả lời (synchronous).

**Request:**
```json
{
    "question": "Điều kiện nâng ngạch giảng viên chính?",
    "kb": "default",
    "top_k": 5,
    "force_vietnamese": true,
    "multi_hop": false,
    "llm_model": null,
    "emb_model": null
}
```

**Parameters:**

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `question` | string | ✅ | - | Câu hỏi (1-10000 ký tự) |
| `kb` | string | ❌ | "default" | Tên knowledge base |
| `top_k` | integer | ❌ | 5 | Số kết quả tìm kiếm (1-15) |
| `force_vietnamese` | boolean | ❌ | true | Buộc trả lời tiếng Việt |
| `multi_hop` | boolean | ❌ | false | Bật multi-hop search |
| `llm_model` | string | ❌ | null | Path tới LLM model |
| `emb_model` | string | ❌ | null | Path tới embedding model |
| `session_id` | string | ❌ | null | Session ID cho multi-turn conversation |

**Response:**
```json
{
    "ok": true,
    "answer": "Theo quy định tại Điều 5...",
    "citations": [
        {
            "source": "quy_che_dao_tao.pdf",
            "article": "Điều 5",
            "text": "Nội dung trích dẫn...",
            "score": 0.95
        }
    ],
    "metadata": {
        "processing_time": 2.5,
        "tokens_generated": 256,
        "sources_used": 3
    }
}
```

**Error Responses:**

| Status | Code | Description |
|--------|------|-------------|
| 400 | INVALID_QUESTION | Câu hỏi không hợp lệ |
| 404 | KB_NOT_FOUND | Knowledge base không tồn tại |
| 500 | INTERNAL_ERROR | Lỗi server |

---

### 3.2 POST /ask/stream

Gửi câu hỏi và nhận câu trả lời streaming (Server-Sent Events).

**Request:** Giống `/ask` (bao gồm `session_id` tùy chọn)

**Response:** SSE Stream

```
data: {"type": "token", "content": "Theo"}

data: {"type": "token", "content": " quy"}

data: {"type": "token", "content": " định"}

data: {"type": "citations", "content": [...]}

data: {"type": "stats", "content": {"tokens_per_second": 15.5}}

data: {"type": "done"}
```

**Event Types:**

| Type | Description |
|------|-------------|
| `token` | Một token của câu trả lời |
| `citations` | Danh sách nguồn trích dẫn |
| `stats` | Thống kê (tokens/sec, etc.) |
| `error` | Thông báo lỗi |
| `done` | Hoàn thành streaming |

**JavaScript Example:**
```javascript
const response = await fetch('/ask/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question: "...", kb: "default" })
});

const reader = response.body.getReader();
const decoder = new TextDecoder();

while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    
    const chunk = decoder.decode(value);
    const lines = chunk.split('\n');
    
    for (const line of lines) {
        if (line.startsWith('data: ')) {
            const data = JSON.parse(line.slice(6));
            if (data.token) {
                console.log(data.token);
            }
        }
    }
}
```

---

### 3.3 POST /ask/clear-history

Xóa lịch sử hội thoại của một session nhưng giữ session active.

**Request:**
```json
{
    "session_id": "sess-1736834520-a1b2c3d4"
}
```

**Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `session_id` | string | ✅ | Session ID cần xóa lịch sử |

**Response (Success):**
```json
{
    "success": true,
    "session_id": "sess-1736834520-a1b2c3d4",
    "message": "History cleared"
}
```

**Response (Not Found):**
```json
{
    "success": false,
    "session_id": "sess-1736834520-a1b2c3d4",
    "message": "Session not found"
}
```

---

### 3.4 GET /ask/session/{session_id}

Lấy thông tin chi tiết về một conversation session.

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `session_id` | string | Session ID cần lấy thông tin |

**Response (Success):**
```json
{
    "session_id": "sess-1736834520-a1b2c3d4",
    "created_at": 1736834520.123,
    "last_active": 1736835000.456,
    "message_count": 6,
    "history_preview": "User: Quy định nghỉ phép?\nAssistant: Theo Điều 5..."
}
```

**Error Response (404):**
```json
{
    "detail": "Session 'unknown-session' not found"
}
```

---

### 3.5 DELETE /ask/session/{session_id}

Xóa hoàn toàn một conversation session.

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `session_id` | string | Session ID cần xóa |

**Response (Success):**
```json
{
    "success": true,
    "session_id": "sess-1736834520-a1b2c3d4",
    "message": "Session deleted"
}
```

**Error Response (404):**
```json
{
    "detail": "Session 'unknown-session' not found"
}
```

---

### 3.6 GET /ask/sessions/stats

Lấy thống kê về Conversation Manager.

**Response:**
```json
{
    "active_sessions": 15,
    "max_sessions": 1000,
    "session_timeout": 1800,
    "window_size": 10,
    "storage_enabled": true
}
```

**Response Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `active_sessions` | integer | Số session đang active |
| `max_sessions` | integer | Giới hạn tối đa sessions |
| `session_timeout` | integer | Thời gian timeout (giây) |
| `window_size` | integer | Số lượt hội thoại tối đa mỗi session |
| `storage_enabled` | boolean | Có bật lưu trữ disk không |

---

## 4. Knowledge Base API

### 4.1 GET /kbs

Lấy danh sách tất cả knowledge bases.

**Response:**
```json
{
    "ok": true,
    "kbs": ["default", "quy_che", "huong_dan"],
    "kbs_info": [
        {
            "name": "default",
            "display_name": "Default KB",
            "description": "Knowledge base mặc định",
            "has_index": true,
            "document_count": 15,
            "total_chunks": 125
        }
    ]
}
```

---

### 4.2 POST /kbs

Tạo knowledge base mới.

**Request:**
```json
{
    "name": "chucdanh",
    "display_name": "Quy định Chức danh",
    "description": "Các quy định về chức danh giảng viên"
}
```

**Response:**
```json
{
    "ok": true,
    "message": "KB 'chucdanh' created successfully",
    "kb_info": {
        "name": "chucdanh",
        "display_name": "Quy định Chức danh",
        "has_index": false
    }
}
```

---

### 4.3 GET /kbs/{kb_name}

Lấy thông tin chi tiết một KB.

**Response:**
```json
{
    "ok": true,
    "kb_info": {
        "name": "default",
        "has_index": true,
        "document_count": 15,
        "metadata": {
            "display_name": "Default KB",
            "description": "...",
            "created_at": "2024-01-01T00:00:00",
            "updated_at": "2024-12-21T10:30:00",
            "total_chunks": 125,
            "total_documents": 15,
            "total_size_bytes": 5242880,
            "embedding_model_name": "bge-m3",
            "embedding_dimension": 1024,
            "statistics": {
                "avg_chunk_length": 450,
                "min_chunk_length": 100,
                "max_chunk_length": 800,
                "articles_detected": 45,
                "annexes_detected": 3
            },
            "quality_metrics": {
                "overall_score": 85.5,
                "empty_chunks": 0,
                "duplicate_chunks": 2,
                "validation_passed": true
            }
        }
    }
}
```

---

### 4.4 DELETE /kbs/{kb_name}

Xóa một knowledge base.

**Response:**
```json
{
    "ok": true,
    "message": "KB 'chucdanh' deleted successfully"
}
```

**Note:** Không thể xóa KB `default`.

---

### 4.5 GET /kbs/{kb_name}/documents

Lấy danh sách tài liệu trong KB.

**Response:**
```json
{
    "ok": true,
    "documents": [
        {
            "filename": "quy_che_2024.pdf",
            "path": "/data/default/quy_che_2024.pdf",
            "size_mb": "2.5",
            "text_length": 45000,
            "exists": true,
            "modified_at": "2024-12-01T08:00:00"
        }
    ],
    "total_size_bytes": 5242880
}
```

---

### 4.6 POST /kbs/{kb_name}/upload

Upload tài liệu vào KB.

**Request:** `multipart/form-data`

| Field | Type | Description |
|-------|------|-------------|
| `file` | File | File PDF, DOCX, hoặc TXT |

**Response:**
```json
{
    "ok": true,
    "message": "File uploaded successfully",
    "filename": "quy_dinh_moi.pdf",
    "size_bytes": 1048576
}
```

---

### 4.7 DELETE /kbs/{kb_name}/documents

Xóa tài liệu khỏi KB.

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `file_path` | string | Đường dẫn file cần xóa |

**Response:**
```json
{
    "ok": true,
    "message": "Document deleted successfully"
}
```

---

### 4.8 POST /build-index

Xây dựng/rebuild index cho KB.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `kb` | string | "default" | Tên KB |

**Response:**
```json
{
    "ok": true,
    "message": "Index built successfully",
    "stats": {
        "documents_processed": 15,
        "chunks_created": 125,
        "time_seconds": 45.5
    }
}
```

---

## 5. Models API

### 5.1 GET /models

Lấy danh sách models có sẵn.

**Response:**
```json
{
    "ok": true,
    "llm_models": [
        {
            "name": "gemma-2b-Q4",
            "path": "/models/llm/gemma-2b.Q4_K_M.gguf",
            "size_gb": 1.5,
            "active": true
        }
    ],
    "embedding_models": [
        {
            "name": "bge-m3",
            "path": "/models/embedding/bge-m3",
            "active": true
        }
    ]
}
```

---

### 5.2 POST /models/change

Đổi model đang sử dụng.

**Request:**
```json
{
    "model_type": "llm",
    "model_path": "/models/llm/other-model.gguf"
}
```

**Response:**
```json
{
    "ok": true,
    "message": "Model changed successfully",
    "model_type": "llm",
    "new_model": "other-model.gguf"
}
```

---

## 6. Prompts API

API quản lý prompt templates với khả năng hot-reload.

### 6.1 GET /prompts

Lấy danh sách tất cả prompt templates.

**Response:**
```json
{
    "ok": true,
    "data": {
        "templates": {
            "qa_default": "Template mac dinh cho hoi dap RAG",
            "qa_with_history": "Template co lich su hoi thoai cho multi-turn",
            "qa_strict": "Template che do nghiem ngat",
            "qa_force_vietnamese": "Template bat buoc tra loi bang tieng Viet",
            "qa_simple": "Template don gian cho streaming response"
        },
        "count": 5,
        "default": "qa_default"
    }
}
```

---

### 6.2 GET /prompts/{template_name}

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

### 6.3 POST /prompts/reload

Hot-reload tất cả templates từ disk. Chỉ cho phép từ localhost.

**Security:** Localhost only (127.0.0.1, ::1)

**Response:**
```json
{
    "ok": true,
    "data": {
        "status": "reloaded",
        "previous_count": 5,
        "current_count": 5,
        "templates": ["qa_default", "qa_with_history", "qa_strict", "qa_force_vietnamese", "qa_simple"]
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

## 7. Intent Classification API (Phase 4)

### 7.1 POST /ask/classify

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

### 7.2 Intent in /ask Response

Response cua `/ask` endpoint gio bao gom `intent` field:

**Response (partial):**
```json
{
    "ok": true,
    "answer": "Theo quy dinh...",
    "citations": [...],
    "intent": {
        "name": "legal",
        "confidence": 0.5,
        "matched_keywords": ["dieu", "quy dinh"],
        "pipeline": "legal"
    }
}
```

**Note:** Intent classification is backward compatible - clients can ignore this field if not needed.

---

## 8. Analytics API

### 8.1 GET /api/analytics/overview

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

### 8.2 GET /api/analytics/timeseries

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

### 8.3 GET /api/analytics/response-time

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

### 8.4 GET /api/analytics/kb-stats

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

### 8.5 GET /api/analytics/popular-words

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

### 8.6 GET /api/analytics/recent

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

## 9. API v1 (Versioned)

API v1 cung cấp endpoints chuẩn hóa với response format nhất quán.

### 9.1 GET /api/v1/health

Full health check.

**Response:**
```json
{
    "success": true,
    "data": {
        "status": "healthy",
        "timestamp": "2024-12-21T10:30:00",
        "version": "2.0",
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

### 9.2 GET /api/v1/health/live

Kubernetes liveness probe.

**Response:**
```json
{
    "status": "ok",
    "timestamp": "2024-12-21T10:30:00"
}
```

---

### 9.3 GET /api/v1/health/ready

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

### 9.4 GET /api/v1/status

System status.

**Response:**
```json
{
    "success": true,
    "data": {
        "timestamp": "2024-12-21T10:30:00",
        "version": "2.0",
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

### 9.5 GET /api/v1/metrics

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

### 9.6 GET /api/v1/metrics/json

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

### 9.7 GET /api/v1/knowledge-bases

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

### 9.8 GET /api/v1/dashboard/summary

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

### 9.9 GET /api/v1/info

API info và capabilities.

**Response:**
```json
{
    "success": true,
    "data": {
        "api_version": "v1",
        "app_version": "2.2",
        "capabilities": [
            "rag_query",
            "streaming",
            "multi_kb",
            "hybrid_search",
            "reranking"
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

## 10. Error Handling

### 10.1 Error Codes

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

### 10.2 Error Response Format

```json
{
    "ok": false,
    "error": "Detailed error message",
    "code": "ERROR_CODE",
    "details": {
        "field": "question",
        "reason": "must be at least 1 character"
    }
}
```

---

## 11. Rate Limiting

Hiện tại chưa có rate limiting. Khuyến nghị:

- Client-side: Debounce requests (300ms)
- Server-side: Implement rate limiting cho production

---

*API Reference Version: 2.5.0*
*Last Updated: January 2025*
