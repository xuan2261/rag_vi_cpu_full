# Phase 05: Run & Verify

## Context Links
- Parent: [plan.md](plan.md)
- Previous: [Phase 04](phase-04-knowledge-base-index.md)
- Docs: [INSTALLATION.md](../../docs/INSTALLATION.md#8-xác-minh-cài-đặt)

## Overview

| Field | Value |
|-------|-------|
| Date | 2026-01-10 |
| Priority | P1 - Required |
| Effort | 10 min |
| Implementation Status | ⬜ Pending |
| Review Status | ⬜ Pending |

Chạy server và xác minh hệ thống hoạt động.

## Implementation Steps

### Step 1: Start Server (Development)

```bash
python index_and_run.py
```

**Expected output:**
```
[INFO] Loading LLM from models/model/qwen2.5-3b-instruct.Q4_K_M.gguf...
[INFO] Loading embedding model...
[INFO] Loading reranker...
[INFO] Server starting on http://0.0.0.0:8686
INFO:     Uvicorn running on http://0.0.0.0:8686
```

### Step 2: Open Web UI

Mở trình duyệt:
```
http://localhost:8686
```

### Step 3: Health Check

```bash
curl http://localhost:8686/api/v1/health
```

**Expected response:**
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

### Step 4: Test Query

```bash
curl -X POST http://localhost:8686/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Xin chào", "kb": "default"}'
```

**Expected:** JSON response with answer from LLM.

### Step 5: Test via Web UI

1. Mở http://localhost:8686
2. Chọn KB "default"
3. Nhập câu hỏi: "Xin chào"
4. Click "Gửi" hoặc Enter
5. Xem response từ LLM

### Step 6: Run Tests (Optional)

```bash
pytest tests/ -v --tb=short
```

## Important URLs

| URL | Description |
|-----|-------------|
| http://localhost:8686 | Web UI |
| http://localhost:8686/docs | Swagger API docs |
| http://localhost:8686/api/v1/health | Health check |
| http://localhost:8686/analytics.html | Analytics dashboard |

## Todo List

- [ ] Start server
- [ ] Verify no startup errors
- [ ] Open Web UI
- [ ] Health check returns "healthy"
- [ ] Test query works
- [ ] (Optional) Run pytest

## Success Criteria

- [ ] Server starts without errors
- [ ] Health check status = "healthy"
- [ ] Query returns LLM response
- [ ] Web UI loads correctly

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Port already in use | Kill process: `lsof -i :8686` then `kill -9 <PID>` |
| Model file not found | Check GGUF_PATH in .env |
| FAISS index not found | Run `--build-index` first |
| Out of memory | Reduce CTX_LEN in .env |

## Production Mode

```bash
# With multiple workers
uvicorn index_and_run:app --host 0.0.0.0 --port 8686 --workers 4

# With hot reload (dev)
uvicorn index_and_run:app --reload --host 0.0.0.0 --port 8686
```

## Next Steps (Optional)

→ [Phase 06: GPU Setup](phase-06-gpu-setup.md) - Tăng tốc với NVIDIA GPU
→ [Phase 07: Advanced RAG](phase-07-advanced-rag.md) - RAG Fusion, CRAG
→ [Phase 08: Monitoring](phase-08-monitoring.md) - Prometheus + Grafana
