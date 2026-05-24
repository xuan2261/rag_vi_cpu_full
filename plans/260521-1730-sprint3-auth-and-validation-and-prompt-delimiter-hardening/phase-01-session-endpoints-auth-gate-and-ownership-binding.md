# Sprint 3 Phase 01 — Session Endpoints Auth Gate (Admin-Only)

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (IDOR risk)
**Closes:** D-M-1 (anyone with session UUID reads/wipes that user's history)
**TDD:** Yes

<!-- red-team 2026-05-21: cookie scheme cut; admin-only gate retained -->

## Context Links

- Defect: `routes/ask_session_endpoints.py:43-78` — `GET/DELETE /ask/session/{id}` and `POST /ask/clear-history` have NO auth
- Existing auth primitives: `core/auth.py::require_admin` (admin token bearer dep)
- Existing session-id validator: `core/conversation_memory.py:22` `SESSION_ID_PATTERN` + `_validate_session_id`
- Real session-id format produced by `core/conversation_memory.py:355` is `sess-{epoch}-{uuid8hex}` — NOT raw UUID4

## Overview

Three endpoints expose IDOR (Insecure Direct Object Reference). Anyone holding a session id can read or wipe history. Session ids leak via referer headers, server logs, screenshots, shared URLs.

This phase ships **admin-only gating** as the immediate fix for all three endpoints. Per-user ownership binding (cookie/session) is **deferred to Sprint 5** because no user-identity model exists in the product today — adding cookies without a real user identity is theatrical and would bind to a server-generated id, not to the human.

### Deferred to Sprint 5

Per-user cookie/session ownership. Requires:
- A user-identity model (login or persistent client identifier).
- A decision on whether end-users get an UI-bound auth at all, or whether all admin paths stay operator-only.
File a Sprint 5 ticket: "Session-ownership binding once user-identity model exists".

## Key Insights

- No user/login model exists today — admin gate is the honest, scoped fix.
- Re-using `_validate_session_id` keeps the validator format aligned with what `conversation_memory` actually generates (`sess-{epoch}-{uuid8hex}`), avoiding a regex mismatch with prod sessions.
- **Verified at validation Session 1:** `static/index.html:2166-2174` — UI's `clearChatHistory()` mutates only client-side `chatHistory` array + localStorage. NO fetch to `POST /ask/clear-history`. Backend endpoint is unused by the shipped UI today, so admin-only gate has zero UI regression risk.

## Requirements

### Functional
- `GET /ask/session/{id}`: requires `Depends(require_admin)`.
- `DELETE /ask/session/{id}`: requires `Depends(require_admin)`.
- `POST /ask/clear-history`: requires `Depends(require_admin)`.
- All three validate `session_id` (path param for GET/DELETE, body field for POST) using existing `_validate_session_id` from `core/conversation_memory.py`. Reject with 422 on shape mismatch.

### Non-functional
- No new env vars. No new secrets. No cookie wiring.
- Existing tests still pass.

## Architecture

```
GET    /ask/session/{id}        ┐
DELETE /ask/session/{id}        ├── require_admin (single gate, no exceptions)
POST   /ask/clear-history       ┘

Session-id validation
    Path/body param → _validate_session_id (existing, format `sess-{epoch}-{uuid8hex}`)
    Reject malformed → 422 before any handler logic runs.
```

No cookie scheme. No HMAC. No `HVHQ_SESSION_SECRET`. No `set_cookie` on `/ask` or `/ask/stream`. No `verify_session_cookie` helper. No body-level UUID4 validator (UUID4 is the wrong shape; sessions are `sess-...`).

## Related Code Files

**Modify:**
- `routes/ask_session_endpoints.py` (add `Depends(require_admin)` to all three handlers; reuse `_validate_session_id` for body field on `clear-history`)

**No new files. No edits to:**
- `routes/ask.py`
- `routes/ask_streaming_handler.py`
- `core/auth.py`
- `core/config_values.py`
- `routes/state.py`

**Tests (NEW — 3 files):**
- `tests/test_session_get_endpoint_requires_admin_auth.py`
- `tests/test_session_delete_endpoint_requires_admin_auth.py`
- `tests/test_clear_history_requires_admin.py`

## Implementation Steps (TDD)

### Step 1 — Failing test: GET endpoint requires admin
1. `test_session_get_endpoint_requires_admin_auth`:
   - GET `/ask/session/<valid-session-id>` no Authorization header → 401
   - With invalid token → 403
   - With valid admin token → 200 (history payload, even if empty)
2. Run → MUST fail (currently 200 unauthenticated).

### Step 2 — Failing test: DELETE endpoint requires admin
1. `test_session_delete_endpoint_requires_admin_auth`:
   - DELETE `/ask/session/<valid-session-id>` no token → 401
   - Invalid token → 403
   - Valid admin token → 200 / 204
2. Run → MUST fail.

### Step 3 — Failing test: clear-history requires admin
1. `test_clear_history_requires_admin`:
   - POST `/ask/clear-history` no token → 401
   - Invalid token → 403
   - Valid admin → 200
   - Valid admin + malformed body session id (e.g. `"../etc"`) → 422
2. Run → MUST fail.

### Step 4 — Add `require_admin` dependency
1. Add `_admin = Depends(require_admin)` parameter to GET, DELETE, POST handlers in `routes/ask_session_endpoints.py`.
2. Run all three tests → MUST pass.

### Step 5 — Body validation on clear-history
1. On the `ClearHistoryRequest` model in `routes/ask_session_endpoints.py:39`, add a Pydantic validator that calls `core.conversation_memory._validate_session_id` (or replicates `SESSION_ID_PATTERN`) on the `session_id` field; raise on mismatch → FastAPI returns 422.
2. Run test → MUST pass.

## Todo List

- [ ] 3 tests written, failing
- [ ] `require_admin` added to GET / DELETE / POST handlers
- [ ] `session_id` body validator on `ClearHistoryRequest` (uses existing `SESSION_ID_PATTERN`)
- [ ] All tests pass
- [ ] Existing tests still pass

## Success Criteria

- 3 new tests
- Hand-run: `curl /ask/session/<id>` no token → 401; with valid admin → 200
- Hand-run: `curl -X POST /ask/clear-history -d '{"session_id":"../"}' -H "Authorization: Bearer ..."` → 422

## Risk Assessment

<!-- Validation Session 1 (2026-05-21) — Q1 verified at static/index.html:2166-2174 -->

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Frontend `clearChatHistory` calls `POST /ask/clear-history` and breaks under admin gate | None (verified) | n/a | `static/index.html:2166-2174` shows `clearChatHistory()` only mutates `chatHistory = []` + `saveChatHistory()` (localStorage). NO fetch to backend. Endpoint is dead-code from UI's perspective. Admin-only gating closes IDOR with zero UI regression. |
| Future UI feature wants to call `/ask/clear-history` without admin token | Medium | Low | Sprint 5 ticket: per-user session-ownership binding once user-identity model lands |
| `_validate_session_id` regex drift vs `conversation_memory` generator | Low | Medium | Single source of truth — import the validator, do not duplicate the regex |

## Security Considerations

- No cookie / no HMAC / no shared secret to manage.
- Admin-only is honest about the current capability of the system.
- 422 on shape mismatch ensures malformed ids never reach store layer.

## Next Steps

- Phases 02-06 in parallel where file ownership permits.
- Sprint 5 ticket: per-user session-ownership binding once user-identity model lands.
