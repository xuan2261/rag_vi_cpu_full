---
name: fastapi-auth-security-testing-patterns
description: Research findings for TDD Phase 01 — auth dependency, path traversal, error sanitization, CORS, SSE disconnect patterns with codebase-specific citations
metadata:
  type: project
---

# FastAPI Auth & Security Testing Patterns — Phase 01 Research

**Date:** 2026-05-18 | **Scope:** HVHQ RAG, LAN-only, no user isolation

---

## 1. FastAPI Auth Dependency Pattern

**Recommended pattern** — Bearer token via `Depends`:

```python
import hmac, os
from fastapi import Header, HTTPException, Depends
from typing import Annotated

ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")  # set at deploy time

def require_admin(authorization: Annotated[str, Header()] = "") -> None:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token, ADMIN_TOKEN):
        raise HTTPException(status_code=401, detail="Unauthorized")
```

Apply to entire router: `router = APIRouter(dependencies=[Depends(require_admin)])`.

**Existing pattern** (`routes/prompts.py:20-33`): IP-based `_check_admin_access` — keep as secondary gate, not replacement. Bearer token is the primary gate.

**Test cases:**
- `test_auth_missing_header` — POST mutation endpoint, no header → assert 401
- `test_auth_wrong_token` — `Authorization: Bearer wrong` → assert 401
- `test_auth_timing_safe` — two wrong tokens of different length → response time delta < 5ms (hmac.compare_digest guarantee)
- `test_auth_valid_token` — correct bearer → assert 200/expected response
- `test_auth_read_endpoints_unprotected` — GET `/kbs`, GET `/prompts/` → assert 200 without token (read-only stays open)

---

## 2. Path Traversal Vulnerabilities (5 confirmed sites)

| Site | File:Line | Issue |
|------|-----------|-------|
| `/upload` (root) | `core/app_factory.py:83` | `data_dir / filename` — zero validation, no size cap |
| `POST /kbs/{kb_name}/upload` | `knowledge_base.py:372-373` | `upload_dir / file.filename` — raw filename, no `.name` strip |
| `DELETE /kbs/{kb_name}/documents` | `knowledge_base.py:327-338` | `str(full_path).startswith(str(kb_data_dir))` — string prefix, not `resolve().is_relative_to()` |
| `POST /models/change` | `models.py:159` | `Path(req.model_path).exists()` — arbitrary FS path accepted |
| `kb_name` path param | `knowledge_base.py:158,278,353` | No validation; `../` in kb_name traverses directory tree |

**Fix pattern:**
```python
safe = (base_dir / Path(user_input).name).resolve()
if not safe.is_relative_to(base_dir.resolve()):
    raise HTTPException(400, "Invalid path")
```

**Windows-specific:** `:` in filename triggers NTFS alternate data streams (`file.txt:hidden`). Strip with `re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', Path(name).name)`.

**Vietnamese filenames:** URL-encoded diacritics decode fine via `urllib.parse.unquote`; `Path().name` handles them correctly after decode.

**kb_name regex** (unicode-safe): `re.fullmatch(r'[\w\-]{1,64}', kb_name, re.UNICODE)` — `\w` covers Vietnamese chars if needed, or restrict to ASCII: `re.fullmatch(r'[a-zA-Z0-9_\-]{1,64}', kb_name)`.

**Test cases (parametrize):**
```python
TRAVERSAL_INPUTS = ["../secret", "../../etc/passwd", "..\\..\\windows\\system32",
                    "file.txt:stream", "%2e%2e%2fpasswd", "valid_file.txt"]
```
- `test_upload_traversal[input]` — assert 400 for all except `valid_file.txt`
- `test_delete_doc_outside_kb` — `file_path=../../other_kb/doc.txt` → assert 400
- `test_model_path_traversal` — `model_path=/etc/passwd` → assert 400 (not 404 leaking FS info)
- `test_kb_name_traversal` — `kb_name=../admin` → assert 400

---

## 3. Error Response Sanitization

**Two confirmed leak sites:**
- `ask_streaming_handler.py:342-343`: `"error": str(e)` — raw exception in SSE stream
- `routes/ask.py:482,487`: `error_msg = str(e)` yielded directly in SSE error generator

**Fix pattern:**
```python
import uuid, logging
logger = logging.getLogger(__name__)

correlation_id = str(uuid.uuid4())
logger.exception("SSE error [%s]", correlation_id)
yield f'data: {{"type":"error","data":{{"error":"Internal error","correlation_id":"{correlation_id}"}}}}\n\n'
```

**Test cases:**
- `test_sse_error_no_stack_trace` — trigger exception mid-stream, assert response body has no `Traceback`, no file paths
- `test_sse_error_has_correlation_id` — assert `correlation_id` key present in error chunk
- `test_http_exception_generic` — trigger 500 via bad input, assert body is `{"detail": "Internal server error"}` not raw exception

---

## 4. CORS Hardening

**Current state:** No `CORSMiddleware` configured. SSE endpoint manually sets `Access-Control-Allow-Origin: *` (`ask.py:477`).

**Fix:** Add `CORSMiddleware` in `app_factory.py:create_app()`:
```python
from fastapi.middleware.cors import CORSMiddleware
ALLOWED_ORIGINS = os.environ.get("CORS_ORIGINS", "http://localhost:8686").split(",")
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS,
                   allow_methods=["GET","POST","DELETE"], allow_headers=["Authorization","Content-Type"],
                   allow_credentials=False)  # never True with wildcard
```

Remove manual `Access-Control-Allow-Origin: *` header from `ask.py:477`.

**Test cases:**
- `test_cors_allowed_origin` — OPTIONS from `ALLOWED_ORIGINS[0]` → assert 200 + correct ACAO header
- `test_cors_disallowed_origin` — OPTIONS from `http://evil.com` → assert ACAO header absent
- `test_cors_sse_preflight` — OPTIONS `/ask/stream` → assert `Access-Control-Allow-Headers` includes `Cache-Control`

---

## 5. SSE Disconnect Detection

**Current state:** `create_streaming_response_generator` is a **sync** `Iterator[str]` (`ask_streaming_handler.py:47`). No disconnect check. llama-cpp-python `stream=True` loop runs to completion regardless of client state.

**Fix:** Convert to `async` generator + poll `request.is_disconnected()`:
```python
async def create_streaming_response_generator(request: Request, ...) -> AsyncIterator[str]:
    for chunk in stream:  # llama-cpp sync iterator
        if await request.is_disconnected():
            logger.info("Client disconnected, aborting generation")
            break
        # ... yield chunk
```

Pass `request` object from `ask.py` endpoint into the generator. `StreamingResponse` accepts `AsyncIterator`.

**llama-cpp cancellation:** No native cancel API. `break` from the for-loop stops consuming tokens; the underlying C++ thread may finish its current batch but won't generate further. Acceptable for LAN use.

**Test cases:**
- `test_sse_disconnect_stops_generator` — mock `request.is_disconnected()` returning True after 2 chunks; assert generator yields ≤ 3 items total
- `test_sse_normal_completion` — `is_disconnected()` always False; assert all chunks yielded

---

## Unresolved Questions

1. `ADMIN_TOKEN` delivery mechanism — env var at startup or `app_config.json`? Affects test fixture setup.
2. `/upload` root endpoint (`app_factory.py:79`) — delete or keep? It has no KB association and no auth. Recommend delete.
3. `allow_credentials=False` confirmed acceptable for LAN UI? (Cookies not used, so yes — but confirm.)
4. Async generator refactor for SSE: does `StreamingResponse` in current FastAPI version (check `requirements.txt`) support `AsyncIterator` cleanly with llama-cpp sync inner loop?
