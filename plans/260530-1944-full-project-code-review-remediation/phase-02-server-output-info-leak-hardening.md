---
phase: 02
title: "Server output info-leak hardening"
status: complete
priority: P1
effort: 4-5h
dependencies: []
---

# Phase 02 — Server output info-leak hardening

Findings: **H2 (HIGH)**, **M2**, **M9**, **M10** (MEDIUM).

## Overview
Several paths leak internal details to clients: SSE streams raw `str(e)` to a public endpoint (H2); CORS wildcard `*` is hardcoded on the stream path (M2); 4xx upload/error paths leak absolute paths (M9); `api_v1` admin handlers return `str(e)` (M10). Pattern fix: return a generic message + correlation_id to the client, log the detail server-side; drop manually-injected `Access-Control-Allow-Origin: *` headers.

## Requirements
- No raw exception string reaches a client over SSE or JSON.
- Client errors carry a correlation_id that maps to a server-side log line.
- No hardcoded `*` ACAO header on streaming responses (consistent with deny-by-default sync `/ask`).
- 4xx detail text contains no absolute filesystem paths.

## Architecture
Data flow (SSE): exception in generator → currently `yield data:{error: str(e)}`. Fix: catch → log `(correlation_id, str(e))` server-side via `rag_logger` → yield `{error: "<generic>", correlation_id}`. CORS: rely on the app-level CORS middleware (deny-by-default), remove manual header writes.

## Related Code Files
**Modify:**
- `routes/ask_streaming_handler.py:350-356` — generic SSE error payload + correlation_id; log `str(e)` server-side only.
- `routes/ask.py:177,310,346` — remove hardcoded `Access-Control-Allow-Origin: *` from streaming response headers.
- `core/upload_safety.py:149` — strip absolute path from `OSError` 4xx detail (generic "could not save upload").
- `core/error_handlers.py:98` — do not pass 4xx `detail` through verbatim if it can contain paths; sanitize.
- `routes/api_v1.py:290,357,504,525` — replace `str(e)` with generic-500 + correlation_id (match existing generic-500 elsewhere).
**Read for context:**
- existing 5xx sanitizer + correlation_id helper in `core/error_handlers.py` (the SSE path bypasses it — H2).
**Create:**
- `tests/test_error_output_no_internal_leak.py`

## Implementation Steps
1. **(TDD first)** Write `tests/test_error_output_no_internal_leak.py`:
   - `test_stream_error_payload_is_generic` — force an exception in the stream generator; assert SSE error chunk has no path/model substring and includes a `correlation_id` key.
   - `test_stream_response_has_no_wildcard_cors` — assert streaming response headers do NOT contain `Access-Control-Allow-Origin: *`.
   - `test_upload_4xx_detail_hides_absolute_path` — trigger upload OSError; assert detail has no drive-letter/`/`-rooted path.
   - `test_api_v1_handler_returns_generic_500` — force handler exception; assert body lacks `str(e)` internals, has correlation_id.
   Run → fail.
2. Implement the generic-message + correlation_id pattern at each site; log raw detail server-side.
3. Remove manual ACAO headers on the three `ask.py` lines.
4. Run `pytest tests/test_error_output_no_internal_leak.py -v` → green; run `pytest tests/` subset for ask/api_v1.

## Todo List
- [ ] Write failing leak tests
- [ ] Harden SSE error payload (H2)
- [ ] Remove wildcard CORS on stream (M2)
- [ ] Sanitize upload 4xx detail (M9)
- [ ] Sanitize error_handlers 4xx passthrough (M9)
- [ ] Generic-500 in api_v1 handlers (M10)
- [ ] Green tests + regression run

## Success Criteria
- All four leak tests pass; no client-visible internal strings; correlation_id present.

## Risk Assessment
- **Likelihood Low / Impact Med:** over-genericizing could hide useful 4xx validation messages (legit input errors). Mitigation: keep structured validation messages (no paths) for 4xx; only genericize 5xx and path-bearing OSError text.
- Removing ACAO `*` could break a cross-origin dev client. Mitigation: app-level CORS middleware already governs allowed origins; confirm dev origin is in its allowlist.
