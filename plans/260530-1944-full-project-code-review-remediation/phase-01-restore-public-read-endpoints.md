---
phase: 01
title: "Restore public read endpoints with path redaction"
status: complete
priority: P1
effort: 3-4h
dependencies: []
---

# Phase 01 — Restore public read endpoints with path redaction

Finding: **C1 (CRITICAL)**. Approach **CONFIRMED by user 2026-05-30: PUBLIC + REDACT** — implement directly (no longer a blocker).

## Overview
An uncommitted diff moved `_ADMIN = [Depends(require_admin)]` to the
`APIRouter(dependencies=_ADMIN)` level on multiple routers. This was
**intentional hardening** (Sprint 4 — `docs/journals/260524-sprint-4-security-and-test-suite-fixes.md` §B, CHANGELOG 2.5.5) reacting to a test (`tests/test_auth_route_enumeration.py`) that flagged sensitive GET endpoints lacking `require_admin`. BUT it locked the public reads `GET /kbs` and `GET /models`, which `static/index.html` calls with **no Authorization header** (frontend has zero token handling — grep confirmed at `static/index.html:3305,3319`). The public chat UI is broken.

**User decision (CONFIRMED 2026-05-30) — PUBLIC + REDACT:**
- Make EXACTLY two endpoints public: `GET /kbs` (list, `knowledge_base.py:69`) + `GET /models` (`models.py:110`).
- **Redact `GET /models`**: its 200 body currently leaks absolute filesystem paths (`models.py:129` per-gguf `path`, `:158` per-embedding `path`, `:167-168` `current_llm`/`current_embedding`, `:169-172` `llm_models_dir`/`embedding_models_dir`). Strip ALL absolute paths; keep only `name`/`active`/`size`/`size_mb`/`quantization`. Reason (red-team verified): premise "no more sensitive than /ask" is FALSE for `/models` — `/ask` returns no server paths; `/models` would hand an anon attacker the full model-dir layout (drive letters, `C:\Users\...` usernames, GGUF filenames → quantization/CVE fingerprinting). This directly collides with the repo's own `tests/test_info_disclosure_endpoints.py:36-40` `SENSITIVE_MARKERS = ("/home/", "C:\\\\", ".gguf")`.
- **KB-management panel stays admin-gated**: `GET /kbs/{kb_name}/documents` (`:411`, leaks abs paths at `:430` `doc["path"]` + `:421` `file_path.stat()`), `GET /kbs/{kb_name}/documents/analyze` (`:528`), `GET /kbs/{kb_name}` (`:141`). These are NOT returned to public; they remain admin-only.

## Requirements
- Unauthenticated client: `GET /kbs` → 200; `GET /models` → 200 with NO absolute path anywhere in the body.
- Every sensitive GET in `knowledge_base.py` (the 7 below) stays admin-gated → 401/503 without token.
- All KB/model mutation endpoints (POST/PUT/DELETE) stay admin-gated.
- `PUBLIC_ALLOWLIST` (`tests/test_auth_route_enumeration.py:17-38`) gains **exactly two** entries: `("GET","/kbs")` and `("GET","/models")` — no more.
- Do NOT add Bearer-token handling to the frontend (the split avoids it).

## Architecture
Data flow: browser (no auth header) → `GET /kbs` / `GET /models` → router. Currently the router-level dependency rejects before the handler. Fix: remove the router-level dependency from `knowledge_base.py:22-23` and `models.py:19-20`, then **re-apply `dependencies=_ADMIN` per-route on EVERY route except the two public list-reads** — this INCLUDES sensitive GETs, not only mutations. The other four routers (`system_config`, `system`, `logging_metrics_routes`, `embedding_migration_routes`) keep router-level admin unchanged. Separately, edit the `GET /models` handler return (`models.py:164-173`) to drop path-bearing keys.

### Re-gate enumeration — `knowledge_base.py` (router-level removed → re-gate each)
Public (the ONLY ungated route in this file): `GET /kbs` (`:69`).
Sensitive GETs that MUST be re-gated (do NOT leave public):
| Route | Line | Why gated |
|---|---|---|
| `GET /kbs/descriptor-status` | :130 | docstring says "(admin only)" |
| `GET /kbs/{kb_name}` | :141 | full internal kb_info dict |
| `GET /kbs/{kb_name}/consistency` | :231 | embedding-model path/hash |
| `GET /kbs/statistics` | :293 | aggregate internals |
| `GET /kbs/{kb_name}/documents` | :411 | absolute paths (:430,:421) |
| `GET /kbs/{kb_name}/documents/analyze` | :528 | full doc content |
| `GET /kbs/{kb_name}/go-live/status` | :684 | job status |
Plus every mutation route (POST/PUT/DELETE: create-kb, build-index, upload, go-live, delete, sample-queries, etc.) — re-gate all.

### Re-gate enumeration — `models.py`
Public (ONLY): `GET /models` (`:110`, redacted body).
Re-gate every other route (POST `/models/change` at `:176`, and all other mutations).

## Related Code Files
**Modify:**
- `routes/knowledge_base.py:22-23` — remove router-level `_ADMIN`; add `dependencies=_ADMIN` per-route on the 7 sensitive GETs + all mutations; leave `GET /kbs` (`:69`) ungated.
- `routes/models.py:19-20` — remove router-level `_ADMIN`; re-gate all routes except `GET /models`.
- `routes/models.py:164-173` — redact `GET /models` return: drop `current_llm`, `current_embedding`, `llm_models_dir`, `embedding_models_dir`; drop per-model `path` (`:129`,`:157`). Keep `name`/`active`/`size`/`size_mb`/`quantization`.
- `tests/test_auth_route_enumeration.py:17-38` — add EXACTLY `("GET","/kbs")` and `("GET","/models")` to `PUBLIC_ALLOWLIST`. No other additions.
**Read for context:**
- `core/auth.py` (`require_admin`: constant-time compare, fail-closed 503 when token unset).
- `routes/system_config.py:20`, `routes/system.py`, `routes/logging_metrics_routes.py:15`, `routes/embedding_migration_routes.py:15` (stay router-level admin — do NOT change).
**Create:**
- `tests/test_public_read_endpoints_contract.py`

## Implementation Steps
1. **(TDD first)** Write `tests/test_public_read_endpoints_contract.py` (TestClient, NO auth header):
   - `test_public_can_list_kbs_without_token` → `GET /kbs` == 200.
   - `test_public_can_list_models_without_token` → `GET /models` == 200.
   - `test_models_response_has_no_absolute_path` → `GET /models` body (serialized) contains NO `C:\`, no `/home/`, no `*_models_dir` key, no `current_llm`/`current_embedding` key, no per-model `path` key. (Mirror `SENSITIVE_MARKERS` from `test_info_disclosure_endpoints.py`.)
   - `test_kb_documents_endpoint_requires_admin` → `GET /kbs/{kb}/documents` in {401, 503}.
   - `test_kb_info_endpoint_requires_admin` → `GET /kbs/{kb}` in {401, 503}.
   - `test_sensitive_config_endpoint_requires_admin` → `GET /config` in {401, 503}.
   - `test_kb_mutation_requires_admin` → `POST /kbs` (or delete) in {401, 503}.
   - `test_model_mutation_requires_admin` → `POST /models/change` in {401, 503}.
   Run → kbs/models 200 cases + redaction case fail (currently gated / still leaking).
2. `knowledge_base.py`: remove router-level `_ADMIN`; re-gate per the enumeration table (7 GETs + all mutations). Leave `GET /kbs` ungated.
3. `models.py`: remove router-level `_ADMIN`; re-gate all but `GET /models`; redact the `GET /models` return body.
4. Add the two `PUBLIC_ALLOWLIST` entries (exactly two).
5. Run `pytest tests/test_public_read_endpoints_contract.py -v` → green.
6. Run `pytest tests/test_auth_route_enumeration.py tests/test_info_disclosure_endpoints.py -v` → green (no sensitive route un-gated; no path leak).

## Todo List
- [x] Confirm approach with user (CONFIRMED 2026-05-30: PUBLIC + REDACT)
- [ ] Write failing contract test (incl. redaction + sensitive-GET-still-gated)
- [ ] knowledge_base.py: remove router-level admin; re-gate 7 sensitive GETs + all mutations
- [ ] models.py: remove router-level admin; re-gate all but GET /models
- [ ] Redact GET /models body (drop all absolute paths)
- [ ] Add EXACTLY 2 entries to PUBLIC_ALLOWLIST
- [ ] Green contract test + auth-enumeration + info-disclosure suites

## Success Criteria
- New contract test passes; `pytest tests/` stays green.
- Exactly two routes public (`GET /kbs`, `GET /models`); `/models` body carries no absolute path.
- The 7 sensitive GETs + all mutations stay admin-gated; `PUBLIC_ALLOWLIST` grew by exactly 2.
- **Accepted UI tradeoff (documented):** the KB-management panels in `static/index.html` (`GET /kbs/{id}` at `:4506`, `/documents` at `:4646`, `/documents/analyze` at `:4848`) remain admin-gated and will 401/503 when the page is opened without a token. These panels are admin-only by design; only the public chat core (`/kbs` list, `/models`, `/ask`) is restored. This is intended, not a regression.

## Risk Assessment
- **Likelihood Med / Impact High:** re-gating per-route is error-prone — missing a route silently leaves it public. Mitigation: the enumeration table above is the checklist; the contract test + `test_auth_route_enumeration.py` (which fails on ANY non-allowlisted route lacking `require_admin`) are the backstop.
- **Allowlist-widening trap (red-team F3):** `test_auth_route_enumeration.py:86-88` failure message invites "add to PUBLIC_ALLOWLIST". An implementer racing to green could paste a sensitive GET (e.g. `/kbs/{kb}/documents`) into the allowlist, sanctioning a leak. HARD CONSTRAINT: the allowlist may gain EXACTLY the two entries above; the PR diff of that set must be called out and reviewed.
- **Redaction completeness:** `/models` has 6 path-bearing sites (`:129,:157,:167,:168,:169,:170`). The redaction test serializes the whole body and asserts no marker — catches any missed site.

## Out of scope (flagged for plan-level note)
- `static/analytics.html` calls 11 endpoints, 10 admin-gated (only `/api/analytics/overview` public). It has no token handling, so it breaks the same way as the KB panels. **Declared admin-only** — out of scope for this phase. If analytics is meant to be public, it needs its own phase (not covered here). See plan.md note.
