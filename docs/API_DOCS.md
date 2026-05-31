# API Documentation - RAG Vietnamese System

## Base URL

```
http://localhost:8686
```

---

## Endpoints

### 1. POST /ask

Xử lý câu hỏi RAG (non-streaming)

#### Request

```json
{
  "question": "Giảng viên chính cần điều kiện gì?",
  "kb": "chucdanh",
  "top_k": 5,
  "force_vietnamese": true,
  "use_hybrid": true,
  "use_reranker": true,
  "multi_hop": false
}
```

#### Parameters

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| question | string | required | Câu hỏi của user |
| kb | string | "default" | Knowledge base name |
| top_k | int | 5 | Số lượng context chunks |
| force_vietnamese | bool | false | Bắt buộc trả lời tiếng Việt |
| use_hybrid | bool | true | Sử dụng FAISS + BM25 |
| use_reranker | bool | true | Sử dụng BGE reranker |
| multi_hop | bool | false | Multi-hop reasoning |
| session_id | string | null | Session ID cho multi-turn conversation |

Public `/ask` requests do not accept model path overrides. Change active models
through the admin-gated model management endpoints.

#### Response

```json
{
  "answer": "Giảng viên chính cần có các điều kiện sau:\n• Có học vị thạc sĩ trở lên\n• Có 3 năm kinh nghiệm giảng dạy\n• Được đánh giá hoàn thành tốt nhiệm vụ [1][2]",
  "citations": [
    "Điều 22. Giảng viên chính - Khoản 1",
    "Điều 22. Giảng viên chính - Khoản 2"
  ],
  "mode": "rag",
  "kb": "chucdanh",
  "metrics": {
    "total_time": 2.345,
    "retrieval_time": 0.234,
    "generation_time": 2.011,
    "tokens_used": 512,
    "tokens_per_second": 25.4,
    "context_length": 2048,
    "citations_count": 2
  },
  "debug": null
}
```

#### Response Fields

| Field | Type | Description |
|-------|------|-------------|
| answer | string | Câu trả lời đã format |
| citations | array | Danh sách nguồn trích dẫn |
| mode | string | "rag" hoặc "canonical" |
| kb | string | Knowledge base đã sử dụng |
| metrics | object | Performance metrics |
| debug | object | Debug info (nếu enable) |

---

### 2. POST /ask/stream

Xử lý câu hỏi RAG với streaming response (SSE)

#### Request

Giống `/ask`

#### Response (Server-Sent Events)

```text
data: {"type":"metadata","data":{"session_id":"...","kb":"chucdanh","context_length":1234}}

data: {"type":"content","data":{"content":"Giảng","tokens_so_far":1,"time_to_first_token":0.42}}

data: {"type":"content","data":{"content":" viên chính","tokens_so_far":2}}

data: {"type":"complete","data":{"answer":"Giảng viên chính...","citations":[...],"metrics":{"tokens_per_second":25.4}}}
```

#### Event Types

| Event | Description |
|-------|-------------|
| `metadata` | Session/context info trước khi stream bắt đầu |
| `content` | Token chunk từ LLM (`data.content`) |
| `complete` | Stream hoàn thành, kèm `answer`, `citations[]`, `metrics` |
| `error` | Có lỗi xảy ra |

#### JavaScript Example

```javascript
const response = await fetch('/ask/stream', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    question: 'Giảng viên chính cần điều kiện gì?',
    kb: 'chucdanh'
  })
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

### 3. GET /kbs

Liệt kê knowledge bases có sẵn

#### Response

```json
{
  "kbs": ["default", "chucdanh", "daotao"],
  "default": "chucdanh"
}
```

---

### 4. GET /models

Liệt kê models đang được load

#### Response

```json
{
  "llm": {
    "name": "Qwen2.5-3B-Instruct-Q5_K_M",
    "path": "models/model/Qwen2.5-3B-Instruct-Q5_K_M.gguf",
    "loaded": true
  },
  "embedding": {
    "name": "bge-m3",
    "path": "models/embedding/bge-m3",
    "loaded": true
  },
  "reranker": {
    "name": "bge-reranker-v2-m3",
    "path": "models/bge-reranker-v2-m3",
    "loaded": true
  }
}
```

---

### 5. POST /models/change

Chuyển đổi model

#### Request

```json
{
  "model_type": "llm",
  "model_path": "models/new-model.gguf"
}
```

#### Response

```json
{
  "success": true,
  "message": "Switched to models/new-model.gguf"
}
```

---

### 6. GET /api/v1/health

Health check endpoint (canonical). Endpoint legacy `/health` vẫn hoạt động nhưng trả format đơn giản hơn.

#### Response

```json
{
  "success": true,
  "data": {
    "status": "healthy",
    "components": {
      "llm": {"status": "healthy"},
      "embedding": {"status": "healthy"},
      "kb_manager": {"status": "healthy"}
    }
  }
}
```

---

### 7. GET /static/index.html

Web UI interface

---

## Tổng Quan Endpoints

Hệ thống có **88 endpoints** trên 14 router files. Bảng dưới tóm tắt theo nhóm:

| Router group | Prefix | Số endpoints | Mô tả |
|---|---|---|---|
| ask | `/ask`, `/ask/stream` | ~10 | Q&A, streaming, session management |
| knowledge_base | `/kbs`, `/build-index` | ~12 | KB CRUD, upload, index |
| models | `/models`, `/models/change` | ~6 | Model management |
| api_v1 | `/api/v1/*` | ~10 | Health, metrics, status, dashboard |
| analytics | `/api/analytics/*` | ~8 | Usage analytics |
| debug | `/debug/*` | ~6 | Debug sessions, traces |
| system | `/system/*` | ~5 | System status, init |
| system_config | `/config/*` | ~8 | Runtime config management |
| prompts | `/prompts/*` | ~3 | Prompt templates |
| logging_metrics | `/logging/*` | ~8 | Logging config, metrics |
| embedding_migration | `/embedding/*`, `/migration/*` | ~8 | Embedding consistency, migration |
| ask_streaming_handler | (internal) | - | SSE generator (không expose trực tiếp) |

Chi tiết từng endpoint: [API_REFERENCE.md](./API_REFERENCE.md) (core) và [API_REFERENCE-extended.md](./API_REFERENCE-extended.md) (extended).

## Error Responses

### 400 Bad Request

```json
{
  "detail": "Question is required"
}
```

### 404 Not Found

```json
{
  "detail": "Knowledge base 'unknown' not found"
}
```

### 500 Internal Server Error

```json
{
  "detail": "LLM generation failed: Out of memory"
}
```

---

## Rate Limiting

Rate limiting chưa được triển khai (tracked as F026). Khuyến nghị tạm thời:
- Max 10 concurrent requests
- Timeout 120 seconds per request

---

## CORS

Server cho phép tất cả origins (`*`) cho development.
Production nên restrict specific origins.

---

## Examples

### cURL

```bash
# Non-streaming
curl -X POST http://localhost:8686/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Giảng viên chính cần điều kiện gì?", "kb": "chucdanh"}'

# Streaming
curl -X POST http://localhost:8686/ask/stream \
  -H "Content-Type: application/json" \
  -d '{"question": "Điều kiện nâng ngạch?", "kb": "chucdanh"}' \
  --no-buffer
```

### Python

```python
import requests

# Non-streaming
response = requests.post(
    "http://localhost:8686/ask",
    json={
        "question": "Giảng viên chính cần điều kiện gì?",
        "kb": "chucdanh",
        "top_k": 5
    }
)
data = response.json()
print(data["answer"])

# Streaming
import sseclient

response = requests.post(
    "http://localhost:8686/ask/stream",
    json={"question": "Điều kiện nâng ngạch?"},
    stream=True
)
client = sseclient.SSEClient(response)
for event in client.events():
    data = json.loads(event.data)
    if "token" in data:
        print(data["token"], end="", flush=True)
```

### JavaScript (Fetch)

```javascript
// Non-streaming
const response = await fetch('/ask', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    question: 'Giảng viên chính cần điều kiện gì?',
    kb: 'chucdanh'
  })
});
const data = await response.json();
console.log(data.answer);
```

---

## Changelog

### v2.5 (2025-01)
- Prompt Templates system: 9 templates, hot-reload (`/prompts/*`)
- Conversation Memory: multi-turn via `session_id`, session management endpoints
- Semantic Router: intent-aware retrieval, `/ask/classify` endpoint
- LangChain adapter (`adapters/`)
- Response validator: citation check, hallucination guard, retry logic

### v6 (Dec 2025)
- Added `/ask/stream` endpoint
- Added context filtering before LLM
- Improved role-rank detection
- Added metrics in response

### v5
- Added hybrid search (FAISS + BM25)
- Added reranker support
- Added multi-hop reasoning

### v4
- Added multi-KB support
- Added `/kbs` endpoint
