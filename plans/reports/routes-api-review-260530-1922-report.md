# Code Review — Routes/API Layer (Adversarial)

Date: 2026-05-30 | Reviewer: code-reviewer subagent | Scope: all FastAPI routers + app_factory

## Summary

- CRITICAL: 0
- HIGH: 1
- MEDIUM: 6
- LOW: 6
- **Unguarded mutation endpoints: 0** (primary goal — all state-changing endpoints auth-gated, verified per decorator)

## Mutation-endpoint auth table (verified by reading decorators + router deps)

| Endpoint | Method | File:line | Gate | Guarded |
|---|---|---|---|---|
| /upload | POST | app_factory.py:172 | per-route `Depends(require_admin)` | ✅ |
| /ask | POST | ask.py:358 | public (read, rate-limited) — by design | n/a |
| /ask/stream | POST | ask.py:126 | public (read, rate-limit + SSE cap) — by design | n/a |
| /ask/clear-history | POST | ask_session_endpoints.py:46 | per-route admin | ✅ |
| /ask/session/{id} | DELETE | ask_session_endpoints.py:72 | per-route admin | ✅ |
| /ask/intents/reload | POST | ask_session_endpoints.py:128 | per-route admin | ✅ |
| /ask/classify | POST | ask_session_endpoints.py:94 | none (read-only classifier) | n/a |
| /api/v1/cache/clear | POST | api_v1.py:528 | `dependencies=ADMIN_DEP` + cooldown | ✅ |
| /kbs | POST | knowledge_base.py:156 | router `_ADMIN` | ✅ |
| /kbs/{kb} | DELETE | knowledge_base.py:190 | router `_ADMIN` | ✅ |
| /build-index | POST | knowledge_base.py:209 | router `_ADMIN` | ✅ |
| /kbs/{kb}/migrate | POST | knowledge_base.py:247 | router `_ADMIN` | ✅ |
| /kbs/migrate-all | POST | knowledge_base.py:273 | router `_ADMIN` | ✅ |
| /kbs/{kb}/generate-samples | POST | knowledge_base.py:310 | router `_ADMIN` | ✅ |
| /kbs/{kb}/sample-queries | POST | knowledge_base.py:367 | router `_ADMIN` | ✅ |
| /kbs/{kb}/documents | DELETE | knowledge_base.py:455 | router `_ADMIN` | ✅ |
| /kbs/{kb}/upload | POST | knowledge_base.py:492 | router `_ADMIN` | ✅ |
| /kbs/{kb}/go-live | POST | knowledge_base.py:653 | router `_ADMIN` | ✅ |
| /models/change | POST | models.py:176 | router `_ADMIN` + path validation | ✅ |
| /config/models | POST | models.py:274 | router `_ADMIN` | ✅ |
| /performance/compare | POST | models.py:338 | router `_ADMIN` | ✅ |
| /config | POST | system_config.py:113 | router `_ADMIN` | ✅ |
| /config/ui | POST | system_config.py:166 | router `_ADMIN` | ✅ |
| /config/reset | POST | system_config.py:200 | router `_ADMIN` | ✅ |
| /config/import | POST | system_config.py:249 | router `_ADMIN` | ✅ |
| /embedding/consistency/fix-all | POST | embedding_migration_routes.py:92 | router `_ADMIN` | ✅ |
| /embedding/models/validate | POST | embedding_migration_routes.py:220 | router `_ADMIN` | ✅ |
| /logging/config | POST | logging_metrics_routes.py:80 | router `_ADMIN` | ✅ |
| /logging/metrics/clear | POST | logging_metrics_routes.py:130 | router `_ADMIN` | ✅ |
| /debug/breakpoints/{name} | POST | debug.py:287 | router admin | ✅ |
| /debug/config | POST | debug.py:354 | router admin | ✅ |
| /debug/sessions | DELETE | debug.py:213 | router admin | ✅ |
| /api/analytics/clear | DELETE | analytics.py:322 | `dependencies=ADMIN_DEP` | ✅ |

Public read endpoints (by design): `/`, `/api/v1/health*`, `/ask*`, `/ask/classify`, `/ask/intents`, `/ask/sessions/stats`, `/api/analytics/overview` (redacted). All raw-data analytics endpoints admin-gated.

## HIGH

**H1 — SSE generator leaks raw exception to client (info disclosure)**
`routes/ask_streaming_handler.py:350-356`. On mid-stream LLM/inference error, generator yields `{"error": str(e), ...}` directly. Response already streaming → `core/error_handlers.py` sanitizer cannot intercept (error goes in-band). `str(e)` may contain internal paths, llama-cpp errors, model details. Public endpoint → anyone on LAN can trigger.
Fix: yield generic message + `correlation_id`, log full server-side.

## MEDIUM

**M1 — CORS wildcard hardcoded on stream responses**
`routes/ask.py:177-178, 310-311, 346`. Every `StreamingResponse` hardcodes `Access-Control-Allow-Origin: *`, bypassing deny-by-default allowlist in `app_factory._register_cors_middleware`. Any web page (opened by LAN user) can read RAG responses cross-origin. Sync `/ask` (ask.py:634) does NOT set it → inconsistent. Fix: drop manual ACAO headers, let middleware decide.

**M2 — Race condition on `_analytics_store` (no lock)**
`routes/analytics.py:42,67-71,317,326`. Global list; `record_query` appends + reassigns slice while GET handlers iterate concurrently on threadpool. Risk: "list changed size during iteration" → 500, or lost records. `AnalyticsBuffer` has a lock but this list doesn't. Fix: `threading.Lock` or `collections.deque(maxlen=...)`.

**M3 — `str(e)` leaks to client in api_v1**
`routes/api_v1.py:290, 357, 504, 525, 551`. Returns `error_response(..., str(e))` — raw exception. Inconsistent with generic-500 policy. Admin-gated → lower risk. Fix: generic message + server log.

**M4 — Heavy sync ops block worker, no timeout**
`knowledge_base.py:209` (`/build-index`) and `embedding_migration_routes.py:92` (`/fix-all` rebuilds ALL KBs) run synchronously in handler, block worker thread for minutes. Admin-gated. Should move to background like `/kbs/{kb}/go-live` does (executor + status poll).

**M5 — SSE concurrency cap is per-process, not shared across workers**
`core/sse_concurrency.py` uses module-level `threading` counter. Multiple uvicorn workers → effective cap = 4×N. OK for single-process CPU deploy; note if scaling workers.

**M6 — `CreateKBRequest` missing length/charset validation at Pydantic layer**
`knowledge_base.py:55-60`. `name`/`display_name`/`description` lack `max_length`. Handler only checks `isalnum()` for `name` (very long alphanumeric still passes → overlong KB dir name, filesystem error). Fix: `Field(max_length=...)`.

## LOW

- **L1** `ask.py:362` — sync `/ask` no global concurrency cap (only per-host rate-limit). Many distinct hosts can pin CPU. LAN-internal → acceptable.
- **L2** `knowledge_base.py:485` — echoes user-input `file_path` into JSON message. Not XSS (JSON API) but reflects input.
- **L3** `ask_session_endpoints.py:83` — `/ask/sessions/stats` public, exposes conversation counts. Low sensitivity.
- **L4** `ask_routing.py:114-122` — chitchat `early_response` in sync `/ask` not passed through `sanitize_answer` (stream wraps complete). Canned content → low risk.
- **L5** `api_v1.py:512` cache-clear cooldown + analytics/SSE — global per-process; multi-worker → per-worker cooldown.
- **L6** `models.py:231-234` — reranker loader dynamic import in handler; OK but should inject via state.

## Edge cases (scout) — verified safe

- `/kbs/{kb}/documents` DELETE: regex `^[a-z0-9_-]{1,64}$` + `safe_join` realpath-containment + `relative_to` ValueError→400 + unlink in try (anti-TOCTOU). ✅
- `/debug/files/{filename}`: `safe_filename` + `safe_join` + `.json`-only + `is_file`. ✅
- `/models/change`: `_validate_model_path` confines path to base dir; upload (DATA_DIR) ≠ model dir (MODELS_DIR) so no RCE chain. ✅
- SSE disconnect: polls `request.is_disconnected()` + `sync_gen.close()` in finally + slot release with double-release guard. ✅

## Positive observations

- Comprehensive, correct auth gating: router-level dependency on every admin router, explicit public-read opt-out. Constant-time token compare, fail-closed (503) when unset.
- `core/path_safety.py` thorough on Windows (ADS, device names, UNC, NFC, zero-width, percent-encoding, junction/symlink).
- `error_handlers.py` sanitizes 5xx + correlation_id + anti log-injection on X-Request-ID (except SSE in-band — see H1).
- Interactive docs disabled by default (app_factory.py:82).
- Rate limit atomic via SQLite (multi-worker safe).

## Unresolved questions

1. Production: single uvicorn process or multiple workers? Affects SSE cap (M5) and global cooldowns (L5) correctness.
2. Is `chitchat_response` (ask_routing.py) fully curated static strings, or can it contain user/LLM-generated content? If latter → needs `sanitize_answer` (L4).
3. CORS wildcard on stream (M1): intentional for a specific frontend, or leftover? If UI is same-origin, remove entirely.
