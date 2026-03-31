# Phase 3: Tách routes/ask.py Fat Router

## Overview
- **Priority:** P1
- **Status:** Pending
- **Effort:** 1.5h
- **Risk:** Medium — thay đổi main API router

## Context
- `routes/ask.py` hiện tại: **1339 LOC** (gấp 6.7x guideline 200 LOC)
- Chứa: endpoint handlers + RAG pipeline execution logic + streaming logic + response formatting
- Mục tiêu: tách thành ~400 LOC router + modules hỗ trợ

## Key Insights

`routes/ask.py` hiện chứa:
1. **Endpoint handlers** — `/ask`, `/ask/stream`, `/ask/classify`, `/ask/intents`, session endpoints
2. **RAG pipeline execution** — full pipeline logic (search → rerank → context → LLM → response)
3. **Streaming logic** — SSE streaming response generation
4. **Response formatting** — source building, citation formatting
5. **Pipeline orchestration** — intent routing, pipeline selection, parameter resolution

## Architecture: Tách Thành Gì

```
routes/ask.py (1339 LOC)
    ↓ tách thành
├── routes/ask.py                  (~350 LOC) - Endpoint handlers only
├── routes/ask_pipeline_handler.py (~300 LOC) - RAG pipeline execution logic
└── routes/ask_streaming_handler.py (~200 LOC) - SSE streaming logic
```

**Lưu ý:** `core/pipeline_executor.py` (Phase 2) chứa low-level wrappers.
`routes/ask_pipeline_handler.py` chứa high-level orchestration gọi pipeline_executor.

## Related Code Files

### Files to CREATE
| File | LOC est. | Responsibility |
|------|----------|----------------|
| `routes/ask_pipeline_handler.py` | ~300 | `execute_rag_pipeline()` — full pipeline: intent → search → rerank → context → LLM → response |
| `routes/ask_streaming_handler.py` | ~200 | `stream_rag_response()` — SSE streaming response generation |

### Files to MODIFY
| File | Changes |
|------|---------|
| `routes/ask.py` | Slim down: import pipeline_handler + streaming_handler, chỉ giữ endpoint definitions |

### Files KHÔNG THAY ĐỔI
- `routes/state.py` — Không ảnh hưởng
- `core/pipeline_executor.py` — Được gọi bởi ask_pipeline_handler, không sửa
- Tất cả routes khác

## Implementation Steps

### Step 1: Đọc routes/ask.py, map ranh giới (10 phút)

Xác định:
- **Endpoint definitions** — `@router.post("/ask")`, `@router.post("/ask/stream")`, etc.
- **Pipeline execution** — functions thực hiện RAG pipeline
- **Streaming logic** — SSE event generation, token-by-token streaming
- **Helper functions** — response formatting, source building

### Step 2: Tạo routes/ask_pipeline_handler.py (~300 LOC)

```python
# routes/ask_pipeline_handler.py
"""RAG pipeline execution handler for /ask endpoints."""

from routes.state import get_app_state

async def execute_rag_pipeline(
    question: str,
    kb: str,
    top_k: int,
    session_id: str = None,
    **kwargs
) -> dict:
    """Execute full RAG pipeline: intent → search → rerank → context → LLM → response.

    Returns dict with: answer, sources, session_id, metadata
    """
    # Move pipeline execution logic from ask.py

def build_sources(passages: list) -> list:
    """Build citation sources from passages."""
    # Move from ask.py

def format_rag_response(answer: str, sources: list, session_id: str, **meta) -> dict:
    """Format final response dict."""
    # Move from ask.py
```

### Step 3: Tạo routes/ask_streaming_handler.py (~200 LOC)

```python
# routes/ask_streaming_handler.py
"""SSE streaming response handler for /ask/stream endpoint."""

from fastapi.responses import StreamingResponse

async def stream_rag_response(
    question: str,
    kb: str,
    top_k: int,
    session_id: str = None,
    **kwargs
) -> StreamingResponse:
    """Execute RAG pipeline with SSE streaming output."""
    # Move streaming logic from ask.py

async def sse_event_generator(llm, prompt, **params):
    """Generate SSE events for token-by-token streaming."""
    # Move from ask.py
```

### Step 4: Slim routes/ask.py (~350 LOC)

Chỉ giữ endpoint definitions:
```python
# routes/ask.py - Endpoint definitions only (~350 LOC)
"""Ask endpoints: /ask, /ask/stream, /ask/classify, session management."""

from routes.ask_pipeline_handler import execute_rag_pipeline, format_rag_response
from routes.ask_streaming_handler import stream_rag_response

@router.post("/ask")
async def ask(req: AskReq):
    result = await execute_rag_pipeline(req.question, req.kb, req.top_k, ...)
    return success_response(result)

@router.post("/ask/stream")
async def ask_stream(req: AskReq):
    return await stream_rag_response(req.question, req.kb, req.top_k, ...)

# Keep: /ask/classify, /ask/intents, session endpoints (these are thin)
```

### Step 5: Update imports

Đảm bảo ask_pipeline_handler và ask_streaming_handler import đúng từ:
- `routes.state` → `get_app_state()`
- `core.pipeline_executor` → low-level wrappers
- `core.prompt_manager` → template rendering
- `core.conversation_memory` → session handling

### Step 6: Chạy tests

```bash
pytest tests/ -v
pytest tests/test_ask_validation.py -v  # Test /ask endpoints specifically
```

## Todo List

- [ ] Đọc routes/ask.py, map từng section (endpoints vs pipeline vs streaming)
- [ ] Tạo routes/ask_pipeline_handler.py — tách pipeline execution
- [ ] Tạo routes/ask_streaming_handler.py — tách SSE streaming
- [ ] Slim routes/ask.py xuống ~350 LOC
- [ ] Update imports
- [ ] pytest tests/ -v → all pass
- [ ] Manual test: /ask và /ask/stream endpoints

## Success Criteria

- `routes/ask.py` ≤ 400 LOC
- 2 modules mới, mỗi module ≤ 300 LOC
- `pytest tests/ -v` → 100% pass
- `/ask` sync endpoint hoạt động bình thường
- `/ask/stream` streaming endpoint hoạt động bình thường
- Không thay đổi API contract

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| Streaming break | High | Test SSE streaming end-to-end |
| Request context lost | Medium | Đảm bảo function signatures giữ nguyên params |
| Import cycle | Medium | ask_pipeline_handler imports state, KHÔNG import ask.py |
| Test failures | Medium | Run test_ask_validation.py riêng trước |

## Next Steps

- Phase 4: Test & validate toàn bộ
