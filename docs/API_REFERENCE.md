# API Reference - Core Endpoints

Tài liệu tham khảo cho các API endpoints chính của HVHQ RAG Assistant.

---

## Mục Lục

1. [Tổng Quan](#1-tổng-quan)
2. [Authentication](#2-authentication)
3. [Core Endpoints](#3-core-endpoints)
4. [Knowledge Base API](#4-knowledge-base-api)
5. [Models API](#5-models-api)

---

## 1. Tổng Quan

### 1.1 Base URL

```
http://localhost:8000
```

> Default port là `8000` (từ `core/config_values.py`). Override phổ biến qua `.env`: `PORT=8686`. Thay thế theo môi trường triển khai.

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

## 2. Authentication & Security Headers

Backend áp dụng **Bearer Token authentication** (`Authorization: Bearer <HVHQ_ADMIN_TOKEN>`) qua `core/auth.py::require_admin` (so sánh SHA-256 constant-time; tối thiểu 32 ký tự):

| Nhóm | Endpoints tiêu biểu | Yêu cầu Auth |
|------|---------------------|--------------|
| **Public read / query** | `POST /ask`, `POST /ask/stream`, `GET /kbs`, `GET /models` (đã ẩn đường dẫn tuyệt đối), `GET /api/v1/health/live`, `GET /api/v1/health/ready` | Không |
| **Admin / mutation** | `POST /upload`, `POST /models/change`, `POST /build-index`, `GET /kbs/statistics`, `POST/DELETE /kbs/*`, `/config/*`, `/debug/*`, `/system/*`, `/logging/*`, `/embedding/*`, `/migration/*`, `GET /api/v1/health`, `GET /api/v1/metrics` | `Authorization: Bearer <token>` |

- Mọi phản hồi HTTP đều kèm security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- `GET /api/v1/health/ready` trả **HTTP `503`** kèm `reasons[]` khi `llama-server` hoặc model embedding/LLM chưa sẵn sàng.
- **Lưu ý đang hoãn:** phần nhập/gửi Bearer Token trên giao diện web (`static/*.html`) tạm hoãn sang đợt sau.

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
    "multi_hop": false
}
```

**Parameters:**

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `question` | string | ✅ | - | Câu hỏi (1-10000 ký tự) |
| `kb` | string | ❌ | "default" | Tên knowledge base |
| `top_k` | integer | ❌ | 5 | Số kết quả tìm kiếm (1-15) |
| `force_vietnamese` | boolean | ❌ | false | Buộc trả lời tiếng Việt |
| `multi_hop` | boolean | ❌ | false | Bật multi-hop search |
| `use_hybrid` | boolean | ❌ | true | Dùng FAISS + BM25 hybrid search |
| `use_reranker` | boolean | ❌ | true | Dùng BGE cross-encoder reranker |
| `include_debug` | boolean | ❌ | false | Trả thêm debug summary trong response |
| `session_id` | string | ❌ | null | Session ID cho multi-turn conversation |

Model selection is not accepted on public `/ask` requests. Use admin-gated
`POST /models/change` to change active models.

**Response:**
```json
{
    "answer": "Theo quy định tại Điều 5...",
    "citations": ["Điều 5 - quy_che_dao_tao.pdf", "Điều 7 - quy_che_dao_tao.pdf"],
    "mode": "rag",
    "kb": "default",
    "intent": {
        "name": "legal",
        "confidence": 0.5,
        "matched_keywords": ["điều", "quy định"]
    },
    "metrics": {"retrieval_time": 0.42, "generation_time": 3.1, "total_time": 3.52},
    "session_id": "sess-1736834520-a1b2c3d4",
    "debug": {"session_id": "dbg-xxx", "summary": {...}}
}
```

> `intent` có mặt khi classifier thành công. `session_id` có mặt khi dùng conversation memory. `debug` có mặt khi `include_debug=true`. `metrics` có mặt trên sync `/ask` responses.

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

**SSE Event Schema:**

| type | Các trường chính |
|------|-----------------|
| `metadata` | `session_id`, `kb`, `question`, `context_length`, `citations_count`, `retrieval_time`, `time_to_metadata`, `models.{llm,embedding}` |
| `content` | `content` (token chunk), `tokens_so_far`, `time_to_first_token` (chunk đầu tiên) |
| `complete` | `answer`, `citations[]`, `mode`, `kb`, `metrics{total_time,generation_time,retrieval_time,tokens_used,tokens_per_second,context_length,citations_count}`, `session_id?`, `debug?` |
| `error` | `error`, `session_id` |

> Các block `<think>...</think>` (chain-of-thought) bị strip khỏi stream trước khi gửi client.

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
            if (data.type === 'content') {
                process.stdout.write(data.content);  // token chunk
            } else if (data.type === 'complete') {
                console.log('\nCitations:', data.citations);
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

Public read — liệt kê models có sẵn (**đã ẩn toàn bộ đường dẫn tuyệt đối** khỏi response để tránh lộ cấu trúc thư mục server). Quét cả model ONNX và model SentenceTransformer/CrossEncoder.

**Response:**
```json
{
    "llm_models": [
        {
            "name": "Qwen3.5-2B-Instruct-Q4_K_M",
            "size": 1572864000,
            "size_mb": 1500.0,
            "active": true,
            "quantization": "Q4_K_M"
        }
    ],
    "embedding_models": [
        {
            "name": "vietnamese-bi-encoder-onnx",
            "size": 136314880,
            "size_mb": 130.0,
            "active": true
        }
    ],
    "reranker_models": [
        {
            "name": "bge-reranker-v2-m3-onnx",
            "size": 597688320,
            "size_mb": 570.0,
            "active": true
        }
    ]
}
```

---

### 5.2 POST /models/change

**Yêu cầu Auth:** `Authorization: Bearer <HVHQ_ADMIN_TOKEN>`.

Đổi model đang sử dụng và đồng bộ `AppState`.
- `model_type`: `"llm"`, `"embedding"`, hoặc `"reranker"`.
- Với `model_type="llm"` và `model_path` là URL (`http://...` / `https://...`): được kiểm tra qua `validate_llama_server_url()` đối chiếu `LLAMA_SERVER_ALLOWED_HOSTS` (mặc định `127.0.0.1,localhost,::1`).
- Với đường dẫn filesystem: chặn `..`, null byte và mọi chuỗi chứa `://` để ngăn SSRF/traversal; bắt buộc nằm trong `LLM_MODELS_DIR` / `EMBEDDING_MODELS_DIR` / `RERANKER_MODELS_DIR`.

**Request:**
```json
{
    "model_type": "llm",
    "model_path": "http://127.0.0.1:8081"
}
```

**Response:**
```json
{
    "ok": true,
    "message": "LLM model changed",
    "path": "http://127.0.0.1:8081"
}
```

---

## 6. Ghi Chú Bảo Mật KB & Streaming (V7.1)

- `POST /ask/stream`: hỗ trợ `RAGCache` và lọc HTML/SSE theo thẻ qua `_StreamingSanitizer`.
- `GET /kbs/statistics` (admin): đã gỡ shadow khỏi `/kbs/{kb_name}`.
- `kb_name` được validate bằng regex an toàn; `POST /upload` và `POST /kbs/{kb_name}/upload` áp dụng kiểm tra ZIP-bomb (`MAX_ZIP_ENTRIES=1000`, `MAX_TOTAL_SIZE=64 MB`, đếm byte giải nén thật, chặn `compress_size==0`) và `/upload` chỉ trả về tên file gốc (`saved`).

---

## Tài Liệu Liên Quan

- [API_REFERENCE-extended.md](./API_REFERENCE-extended.md) - Prompts, Analytics, Intent Classification, API v1, Error handling
- [config-parameters-reference.md](./config-parameters-reference.md#7-api-và-cli-parameters) - Tham số `/ask` đầy đủ và CLI flags
- [DEPLOY_WINDOWS_8GB_V7.md](./DEPLOY_WINDOWS_8GB_V7.md) - Kiểm tra triển khai live (`verify_v7_deploy.ps1 -CheckLive`)
