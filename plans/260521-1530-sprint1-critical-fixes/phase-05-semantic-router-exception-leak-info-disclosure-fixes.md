# Phase 05 — Semantic Router Exception-Leak Fix (Critical-14 only)

**Created:** 2026-05-21
**Status:** pending
**Priority:** Critical (production blocker)
**Closes:** Critical-14 (`semantic_router.py:189` raw exception in user response)
**TDD:** Yes

**Red Team note (accepted):** Original draft bundled four sinks — Critical-14 (semantic_router) + Medium A-M-6 (error envelope HTML echo) + Medium A-M-7 (citation-chunk XSS) + Medium D-M-3 (health endpoint leaks model paths). Three of four are Mediums in the same triage class as `Pydantic schemas on config endpoints (Medium) — Sprint 3` per overview Out-of-scope `:60`. Bundling Sprint-3 work under a Critical-14 banner is scope creep. **Phase 05 ships only the Critical-14 fix.** A-M-6 / A-M-7 / D-M-3 deferred to Sprint 3 alongside other Medium info-disclosure work.

## Context Links

- Overview: `sprint1-critical-fixes-production-blocking-tdd-overview.md`
- Defective sink: `core/semantic_router.py:189` — `response=f"Loi xu ly: {str(e)}"`
- Existing helper: `core/output_safety.py::sanitize_answer` (HTML strip + script tag rejection — already exists, used elsewhere)

## Overview

Critical-14: `core/semantic_router.py:189` puts raw exception strings (DB error, file path, library version) into the user-visible `RouteResult.response`. OWASP A05.

Replace with a generic Vietnamese message + correlation_id; full exception logged with the correlation_id so admins can correlate the user-facing surface to the log line.

## Out of scope (deferred to Sprint 3)

- `core/error_handlers.py:99-105` `_envelope` echoes `exc.detail` verbatim into JSON `error.message`. Filename like `<script>alert(1)</script>.pdf` would land in response. **(Medium A-M-6, Sprint 3.)**
- `routes/ask_streaming_handler.py:209-213` ships citation `text` raw in SSE; passages from poisoned PDFs/DOCX → stored XSS. **(Medium A-M-7, Sprint 3.)**
- `routes/api_v1.py:67-118` public `GET /api/v1/health` returns absolute model paths + quantization → fingerprinting for tailored prompt-injection. **(Medium D-M-3, Sprint 3.)**

These are real defects; they are **Medium severity** and consistent with other Sprint-3 info-disclosure items in the overview. Bundling them into Sprint-1's Critical-14 phase risks regression in Vietnamese citation rendering, frontend `/health` consumers, and existing error-envelope tests — for items already triaged as non-blocking.

## Key Insights

- One sink, one fix. The pattern (untrusted/sensitive data flowing across the response boundary without scrubbing) appears in 4 places across the codebase, but only this one is in Sprint-1 scope.
- Logs may keep full details (admin reads logs); HTTP responses must not.
- Correlation_id at 12-char hex (UUID4) gives 48 bits — birthday collision at ~1.6M requests; for an in-house service this is sufficient. Sprint 3 may revisit if request volume scales beyond ~100k/day.

## Requirements

### Functional
- `core/semantic_router.py:185-192` returns a generic Vietnamese message (no exception text); full exception logged with correlation_id
- Correlation_id is exposed in `RouteResult.metadata["correlation_id"]` so admins can map UI errors to log lines
- No change to other response sinks in this phase (deferred to Sprint 3)

### Non-functional
- Logs continue to include full traceback + correlation_id (no regression in observability)
- User-facing response uses Vietnamese (matches product language)
- Sanitization adds < 1ms per response

## Architecture

```
Boundary             | Trusted source       | Untrusted source        | Sanitization (Sprint 1)
─────────────────────┼──────────────────────┼─────────────────────────┼─────────────────────────
semantic_router      | system prompt        | user query, KB content   | strip exception text from response
                     |                      | exception strings        | log full exception with correlation_id
─────────────────────┼──────────────────────┼─────────────────────────┼─────────────────────────
error_handlers       | route metadata       | exc.detail               | (Sprint 3)
─────────────────────┼──────────────────────┼─────────────────────────┼─────────────────────────
SSE citation         | passage IDs, scores  | passage text from KB doc | (Sprint 3)
─────────────────────┼──────────────────────┼─────────────────────────┼─────────────────────────
public health        | health bool, version | model paths, quantization| (Sprint 3)
```

## Related Code Files

**Modify:**
- `core/semantic_router.py:185-192` (replace exception leak with generic + correlation_id log)

**Tests (NEW):**
- `tests/test_semantic_router_exception_does_not_leak_to_response.py`

**Read for context:**
- `core/output_safety.py` (existing `sanitize_answer` — referenced for Sprint 3 follow-up, not used here)

## Implementation Steps (TDD)

### Step 1 — Failing test: semantic_router exception leak
1. Write `tests/test_semantic_router_exception_does_not_leak_to_response.py`:
   - `test_pipeline_failure_returns_generic_vietnamese_message`
     - Mock pipeline to raise `RuntimeError("/srv/secrets/db.sqlite locked, version 3.41.2")`
     - Call `semantic_router.route(query)`
     - Assert `result.response` does NOT contain `"/srv/secrets"`, `"db.sqlite"`, `"RuntimeError"`, `"3.41.2"`
     - Assert `result.response == "Có lỗi khi xử lý câu hỏi của bạn. Vui lòng thử lại sau."` (or whatever generic VN message lands)
   - `test_pipeline_failure_logged_with_full_exception_and_correlation_id`
     - Capture logs; assert ERROR with full exception traceback + correlation_id present
   - `test_correlation_id_exposed_in_metadata`
     - Assert `result.metadata["correlation_id"]` is a 12-char hex string
2. Run → MUST fail (current code echoes `str(e)`)

### Step 2 — Fix semantic_router
1. In `core/semantic_router.py:185-192`:
```python
import uuid
correlation_id = uuid.uuid4().hex[:12]
rag_logger.error(
    "SEMANTIC_ROUTER",
    f"Pipeline {pipeline_name} failed [cid={correlation_id}]: {e}",
    exc_info=True,
)
return RouteResult(
    pipeline=pipeline_name,
    response="Có lỗi khi xử lý câu hỏi của bạn. Vui lòng thử lại sau.",
    citations=[],
    metadata={"error": True, "correlation_id": correlation_id},
)
```
2. Run tests → MUST pass

## Todo List

- [ ] Test `test_pipeline_failure_returns_generic_vietnamese_message` written, failing
- [ ] Test `test_pipeline_failure_logged_with_full_exception_and_correlation_id` written, failing
- [ ] Test `test_correlation_id_exposed_in_metadata` written, failing
- [ ] `semantic_router._handle_error` (or equivalent at `:185-192`) returns generic message + logs with cid
- [ ] All semantic_router tests pass
- [ ] Full pytest pass (no regression in `tests/test_semantic_router*.py`, `tests/test_output_xss*.py`, `tests/test_info_disclosure_endpoints.py`)

## Success Criteria

- ≥3 new tests in `tests/test_semantic_router_exception_does_not_leak_to_response.py`
- Hand-run attack: kill SQLite mid-`/ask` → response says "Có lỗi khi xử lý..." not internal error string; log has full traceback + correlation_id

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Generic message hides legitimate errors that user could act on (e.g., timeout vs validation) | Low | Low | Log has full info; Sprint 3 may differentiate user-actionable categories |
| Correlation IDs collide | Very low | Low | UUID4 12-char hex (48 bits) sufficient at current request volume |
| Three Sprint-3 mediums not addressed leaves XSS / info-disclosure surface | Medium | Medium | Triage triage explicit: A-M-6 / A-M-7 / D-M-3 are Medium, consistent with other Sprint-3 items. If exploited before Sprint 3 ships, schedule pull-forward. |

## Security Considerations

- Closes Critical-14 (OWASP A05 — Security Misconfiguration / verbose error messages).
- A-M-6, A-M-7, D-M-3 remain open until Sprint 3. Tracked explicitly in Out-of-scope and Risk Assessment so they don't drop off the radar.

## Next Steps

- Phase 06 verifies this phase with one attack rerun (`test_attack_semantic_router_failure_no_internal_leak`)
- Sprint 3 will pick up: error-envelope HTML strip, citation sanitization across all fields (text + source + title + article), public-health path-leak removal, prompt-injection delimiters, Pydantic schemas, auth on session endpoints
