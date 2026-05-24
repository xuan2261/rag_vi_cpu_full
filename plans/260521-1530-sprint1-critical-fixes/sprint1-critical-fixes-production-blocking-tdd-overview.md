---
name: sprint1-critical-fixes-production-blocking-tdd-overview
description: Sprint 1 overview — 7 Critical fixes blocking production (rate-limit, SSE, atomic config, session lock, emb cache, KB router hash, info-disclosure)
metadata:
  type: project
  status: pending
  priority: Sprint 1 (Critical, production-blocking)
  blockedBy: []
  blocks: [project:260521-1700-sprint2-data-integrity-and-async-sqlite-sweep]
---

# Sprint 1 — Critical Fixes from Full Codebase Review

**Created:** 2026-05-21
**Methodology:** TDD (write failing test → implement → verify) for every phase
**Source:** Full project code-review (5 parallel reviewers + adjudication)
**Working dir:** `C:\Work\rag_vi_cpu_full`
**blocks:** `[260521-1700-sprint2-data-integrity-and-async-sqlite-sweep]`

## Goal

Close 7 Critical findings that block production. After Sprint 1, the service survives:
- A 200-curl loop on `/ask` from any LAN client
- 4 crafted bad `/ask/stream` requests (no permanent slot leak)
- Process crash mid `app_config.json` write (no silent reset to defaults)
- Concurrent same-session `/ask` writes (no `RuntimeError` mid-conversation)
- Embedding-model swap (router still routes correctly, no NameError)
- Admin-token compromise via `/config` (path injection blocked at sink + source)
- Pipeline error inside semantic router (no exception string leaked to user)

## Verified context (resolved before planning)

- Production runs **single-worker uvicorn** (Dockerfile CMD). Multi-worker concerns deferred.
- `WORKER_INDEX` not set in deploy. OK because single-worker.
- Conversation memory in prod is **legacy in-memory dict** (not SQLite, not JSON). Lock fix is mandatory.
- `try_acquire_rate_limit` exists, tested, **zero callsites** — wire it up.
- `app_config.set_setting` does **not** validate model paths. Confirmed exploitable.
- Startup `index_and_run.py:111-126` trusts `saved_llm_path` after only `Path.exists()` — Critical at restart.
- `KBRouter` built without `current_embedding_model_hash` → drift detection silently disabled.

## Phases

| # | File | Status | Critical # | Blocks |
|---|------|--------|------------|--------|
| 01 | [phase-01-rate-limit-sse-slot-async-loop-fix.md](phase-01-rate-limit-sse-slot-async-loop-fix.md) | pending | 1, 2, 3 | — |
| 02 | [phase-02-app-config-atomic-write-and-model-path-validation.md](phase-02-app-config-atomic-write-and-model-path-validation.md) | pending | 4, path-inj | — |
| 03 | [phase-03-session-conversation-thread-safety-and-emb-cache-reload.md](phase-03-session-conversation-thread-safety-and-emb-cache-reload.md) | pending | 7, 11, 15 | — |
| 04 | [phase-04-kb-router-embedding-hash-drift-detection-and-chitchat-centroid.md](phase-04-kb-router-embedding-hash-drift-detection-and-chitchat-centroid.md) | pending | 12, 13 | — |
| 05 | [phase-05-semantic-router-exception-leak-info-disclosure-fixes.md](phase-05-semantic-router-exception-leak-info-disclosure-fixes.md) | pending | 14 | — |
| 06 | [phase-06-full-suite-regression-attack-rerun-and-concurrency-smoke.md](phase-06-full-suite-regression-attack-rerun-and-concurrency-smoke.md) | pending | regression | 01-05 |

Phases 01-05 are independent (different files, different concerns) → can be parallelised across sessions.
Phase 06 is the gate: full pytest + concurrency smoke + attack rerun + diff review.

## Out of scope (Sprint 2+)

- Async event-loop blocking on stores (Critical 10) — needs sweep across `routes/`, deferred
- Atomic transactions in analytics/cleanup/perf-tracker (Critical 5, 6, 8, 9) — same sweep
- Auth gates on session endpoints (Medium) — Sprint 3
- Pydantic schemas on config endpoints (Medium) — Sprint 3
- KB-routing calibration / tiebreak hardening (Medium) — Sprint 4

## Acceptance for Sprint 1

- All 7 Critical findings have a passing regression test asserting attack no longer works
- Existing 500+ tests still pass (no regression)
- New tests added: ≥ 25 (after Red Team scope cuts; original target was 49)
- Hand-run attack reproductions in phase-06 all return safe behaviour
- Per-phase code-review pass on each phase's diff (Phase-06 gate-level review CUT — duplicate of per-phase pass)

## Red Team Review

### Session — 2026-05-21
**Findings:** 19 + 5 cascading mediums (24 total) — 17 accepted, 2 partial-accept, 0 rejected
**Severity breakdown:** 6 Critical, 9 High, 4 Medium (+ 5 cascading)
**Reviewers:** Security Adversary, Failure Mode Analyst (empty return), Assumption Destroyer, Scope & Complexity Critic
**Reports:** `reports/from-code-reviewer-to-planner-red-team-{security-adversary,assumption-destroyer,scope-complexity-critic}-plan-review-report.md`

| # | Finding | Severity | Disposition | Applied To |
|---|---------|----------|-------------|------------|
| 1 | `try_acquire_rate_limit` kwargs-only signature; positional `now` raises TypeError | Critical | Accept | Phase 01 Step 2 |
| 2 | `add_exchange` lock scope mismatch — `_lock` lives on Manager, not Session dataclass | Critical | Accept | Phase 03 Steps 3-4 |
| 3 | Phase 04 Step 13 hash format change → invalidates every descriptor → DISAMBIGUATE storm | Critical | Accept (cut Step 13) | Phase 04 Step 13 |
| 4 | Phase 05 ships 3 Sprint-3 Mediums (A-M-6, A-M-7, D-M-3) under Critical-14 banner | Critical | Accept (scope cut) | Phase 05 entire |
| 5 | `_load_sessions` cap already implemented at `core/conversation_memory.py:272`; Steps 7-8 redundant | Critical | Accept (cut Steps) | Phase 03 Steps 7-8 |
| 6 | `set_setting` validator whitelist omits `reranker_model_path` (third path field) | Critical | Accept | Phase 02 Step 5-6 |
| 7 | `RATE_LIMIT_ASK_MAX_PER_WINDOW=1` config key for unimplemented future primitive | High | Accept | Phase 01 Step 2 |
| 8 | Phase 02 lock-through-save reverses deliberate "outside-lock to prevent deadlock" comment | High | Accept (RLock makes safe; document) | Phase 02 Step 6 |
| 9 | Phase 02 startup validator rejects but `index_and_run.py:122-126` doesn't self-heal poisoned entry | High | Accept | Phase 02 Step 8 |
| 10 | Phase 01 rate-limit gate runs sync SQLite inside async handler → blocks event loop | High | Accept | Phase 01 Step 2 |
| 11 | Phase 02 bundles atomic-write + backup + path_safety move + lock-through-write — 4 concerns in 1 phase | High | Accept (cut backup + move) | Phase 02 entire |
| 12 | Phase 04 in-flight router swap — atomic ref reassign is GIL-safe, consequence is not | High | Accept (document trade-off) | Phase 04 Risk Assessment |
| 13 | Single-worker assumption not enforced; future ops scaling silently regresses | High | Accept | Phase 06 Step 11 |
| 14 | TestClient cannot vary `request.client.host`; plan body has no None-guard | High | Accept | Phase 01 Step 2; Phase 06 Step 6 |
| 15 | Phase 06 < 30 min budget unrealistic for 14-step gate | High | Accept (cut Steps 12-14, raise to <60 min) | Phase 06 entire |
| 16 | Phase 03 `get()` defensive copy is gold-plating, not Critical-7 root cause | Medium | Accept (cut Steps 3-4) | Phase 03 Steps 3-4 |
| 17 | Phase 04 `core/kb_routing_lifecycle.py` (NEW) for one 12-LOC function | Medium | Accept (fold into routes/state.py) | Phase 04 Step 10 |
| 18 | Phase 06 Step 14 adversarial diff review duplicates per-phase code-reviewer passes | Medium | Accept (cut Step 14) | Phase 06 Step 14 |
| 19 | `RAGConfig().LLM_MODELS_DIR` vs `routes.models` module global drift risk | Medium | Accept | Phase 02 Step 6 |
| C1 | Phase 05 cascade: backup non-atomicity (Sec F5) | Medium | Accept (cascade cut) | Phase 02 |
| C2 | Phase 05 cascade: `strip_html_for_envelope` duplicates `sanitize_answer` (Sco F8) | Medium | Accept (cascade cut) | Phase 05 |
| C3 | Phase 05 cascade: citation source/title/article XSS broader than text (Sec F4) | Medium | Defer to Sprint 3 | Phase 05 |
| C4 | Phase 05 cascade: public-health basename fingerprint (Sec F10) | Medium | Defer to Sprint 3 | Phase 05 |
| C5 | Phase 05 cascade: `/api/v1/status` schema undefined (Asm F7) | Medium | Defer to Sprint 3 | Phase 05 |

### Whole-Plan Consistency Sweep

After applying accepted findings, re-read all phase files and reconcile cross-references. Decision delta and search results below.

**Decision deltas (terms / scope / contracts that must NOT survive elsewhere):**
- ❌ `RATE_LIMIT_ASK_MAX_PER_WINDOW` — config key dropped from Phase 01
- ❌ `_check_ask_rate_limit` — renamed to `_acquire_rate_limit_sync` / `_acquire_rate_limit_async` (Phase 01)
- ❌ `app_config.json.last-known-good` — backup logic cut from Phase 02
- ❌ `_save_last_known_good`, "Backup logic" — cut from Phase 02
- ❌ `core/atomic_write.py` (NEW module) — kept private to `core/app_config.py` instead
- ❌ Move `_validate_model_path` to `core/path_safety.py` + import shim — cut; import directly from `routes.models`
- ❌ `tests/test_session_kb_store_get_returns_immutable_snapshot.py` — cut from Phase 03 (gold-plating)
- ❌ `tests/test_load_sessions_enforces_max_sessions_cap.py` — cut from Phase 03 (already implemented)
- ❌ `_load_sessions` cap enforcement — cut from Phase 03 (already at `core/conversation_memory.py:272`)
- ❌ `core/kb_routing_lifecycle.py` (NEW module) — folded into `routes/state.py` in Phase 04
- ❌ Hash format change md5→sha256 over weight files — cut from Phase 04 Step 13
- ❌ `tests/test_compute_embedding_model_hash_uses_weight_digest.py` — cut from Phase 04
- ❌ Phase 05 sweep targets `error_handlers.py:99-105`, `ask_streaming_handler.py:209-213`, `api_v1.py:67-118` — cut, deferred to Sprint 3
- ❌ `tests/test_error_envelope_strips_html_from_user_input.py` — cut from Phase 05
- ❌ `tests/test_sse_citation_text_sanitized_for_xss.py` — cut from Phase 05
- ❌ `tests/test_public_health_does_not_leak_model_paths.py` — cut from Phase 05
- ❌ `tests/test_admin_status_endpoint_includes_full_details.py` — cut from Phase 05
- ❌ `strip_html_for_envelope` helper — cut, reuse `sanitize_answer` (already exists)
- ❌ `tests/attacks/test_attack_xss_via_citation_chunk_neutralized.py` — cut from Phase 06 (follows Phase 05 cut)
- ❌ Phase 06 Step 12 manual UI smoke + Step 13 perf baseline + Step 14 diff review — cut
- ❌ `reports/manual-ui-smoke-results-tdd-sprint1.md`, `reports/performance-baseline-comparison-tdd-sprint1.md`, `reports/sprint1-code-review-stage1-stage2-stage3-adjudicated.md` — no longer expected outputs

**New deltas added (must appear consistently):**
- ✅ `_acquire_rate_limit_sync` / `_acquire_rate_limit_async` helpers (Phase 01)
- ✅ None-guard on `request.client` with `"unknown"` fallback (Phase 01)
- ✅ `RATE_LIMIT_ASK_WINDOW_SEC` only (Phase 01)
- ✅ `reranker_model_path` in `_VALIDATORS` dispatch (Phase 02)
- ✅ Default-deny branch for unknown `*_path` keys (Phase 02)
- ✅ Self-heal on startup-validation reject (Phase 02 Step 8)
- ✅ Three model kinds at startup: llm + embedding + reranker (Phase 02)
- ✅ `tests/test_model_dir_consistency_assertion.py` — RAGConfig vs routes.models drift (Phase 02)
- ✅ Lock route — `manager.save_exchange` holds `_lock`, not `session.add_exchange` (Phase 03)
- ✅ Audit callers of `session.add_exchange` (`routes/ask.py:589`) → re-route through manager (Phase 03)
- ✅ `tests/test_conversation_manager_save_exchange_concurrent_safe.py` (renamed from legacy_add_exchange) (Phase 03)
- ✅ `rebuild_kb_routing_components` in `routes/state.py` (NOT new module) (Phase 04)
- ✅ Hash format unchanged at md5(config.json)/md5(file) — Sprint 3 will introduce versioned format + migration (Phase 04)
- ✅ In-flight router swap trade-off documented in Phase 04 Risk Assessment
- ✅ Phase 05 trimmed to single sink: `core/semantic_router.py:185-192` only
- ✅ Phase 06 Step 11 (NEW): worker-count guardrail (`WEB_CONCURRENCY > 1` → fail boot)
- ✅ Phase 06 budget raised to <60 min total
- ✅ Phase 06 attack count: 5 reruns (was 6 — citation XSS dropped per Phase 05 cut)

**Cross-reference search results:**
- `grep -r "MAX_PER_WINDOW"` across phase files → only mentions are explicit "DO NOT add" / "cut" / "NO max-per-window key". No stale references.
- `grep -r "last-known-good"` → only "cut", "deferred to Sprint 3", "do NOT add" mentions remain.
- `grep -r "kb_routing_lifecycle"` → only "cut", "fold into routes/state.py", "NOT a new module" mentions remain.
- `grep -r "Step 13"` → Phase 04 Step 13 is now an explicit "(CUT — see Red Team note)" stub with rationale.
- `grep -r "manual UI smoke"` → only "cut" / "deferred" mentions remain in Phase 06 (no Step 12 implementation).
- `grep -r "perf baseline"` → only "cut" / "no stored pre-Sprint baseline" mentions remain.
- `grep -r "Stage 1.*Stage 2.*Stage 3"` → no live references; gate-level diff review removed.
- `grep -r "_check_ask_rate_limit"` → only the original-draft snippet that was edited; current Phase 01 references the new helper names.
- Phase 02 acceptance criteria revised: "≥14 new tests" (was 12).
- Phase 03 acceptance criteria revised: "≥6 new tests across 3 files" (was 9 across 5).
- Phase 04 acceptance criteria revised: "≥9 new tests across 6+ files" (was 10).
- Phase 05 acceptance criteria revised: "≥3 new tests in 1 file" (was 12 across 5).
- Phase 06 acceptance criteria revised: "11 step gates, ≥535 tests floor" (was "14 layer/step gates, ≥548 tests").
- Sprint 1 overview "≥25 tests" floor recomputed: Phase 01 ≥6 + Phase 02 ≥14 + Phase 03 ≥6 + Phase 04 ≥9 + Phase 05 ≥3 + Phase 06 attacks/smokes ≥9 = ≥47 total. Comfortably above the ≥25 floor.

**Unresolved contradictions:** none.

**Status:** plan ready for `/ck:cook` after user approval.

## Validation Log

### Session 1 — 2026-05-21

**Verification Results**
- Claims checked: 9 (file paths + symbols across all 5 phases + overview)
- Verified: 6 | Failed: 3 | Unverified: 0
- Tier: skipped (red-team Whole-Plan Consistency Sweep already present per validate-workflow.md guard); limited to interview-driven failure resolution
- Failures (all surfaced as interview questions):
  - `RAGConfig().RERANKER_MODELS_DIR` referenced by Phase 02 Step 6/8 — does not exist in `core/config_values.py:74`. Only `RERANKER_PATH` (the model itself) is declared. Validator dispatch would `AttributeError`.
  - `RERANKER_MODEL_PATH` / `EMBEDDING_MODEL_PATH` / `_current_reranker_path` identifiers referenced by Phase 02 Step 8 — actual identifiers in `index_and_run.py:99-106` are `EMB_MODEL_NAME`, `RERANKER_PATH`; no `_current_reranker_path` global. Loop would `NameError`.
  - `routes/models.py:165-168` `/models/change` branches only on `llm` and `embedding`. Reranker validator + startup self-heal would be unreachable from production HTTP, leaving the third path-injection sink open.

**Decisions confirmed (4 questions, 4 answers)**
- **Q1=A** — Add `RERANKER_MODELS_DIR = MODELS_DIR / "reranker"` to `RAGConfig`, relocate reranker model under it, mirror LLM/EMB layout. Add `_current_reranker_path = RERANKER_PATH` global to `index_and_run.py`.
- **Q2=A** — Add `elif req.model_type == "reranker":` branch to `/models/change` so the validator + startup self-heal close the loop end-to-end. +2 tests.
- **Q3=A** — Phase 06 IP-varying rate-limit test uses ASGI-scope monkey-patch (`scope["client"] = (ip, port)` middleware). Reject `httpx.AsyncClient` + XFF — would test code prod doesn't run (LAN deploy disables proxy-header trust).
- **Q4=A** — Worker-count guardrail goes at top of `index_and_run.py`, before any model imports / GPU init. Fail-fast before heavy startup work.

**Phase propagation**
- Phase 02: added Step 11 (reranker `/models/change` branch); modified Modify list (config_values.py, routes/models.py); modified Step 8 globals to use real identifiers (`GGUF_PATH`, `EMB_MODEL_NAME`, `RERANKER_PATH`); test floor bumped from ≥14 to ≥16; new test file `tests/test_models_change_endpoint_accepts_reranker.py`
- Phase 06 Step 6: pinned ASGI-scope monkey-patch fixture in `tests/conftest_smoke.py`
- Phase 06 Step 11: pinned guardrail location at top of `index_and_run.py`

### Whole-Plan Consistency Sweep

After validation propagation, re-read all phase files. Cross-reference checks:

- `grep -r "RERANKER_MODELS_DIR"` → now appears in Phase 02 (declaration + dispatch + `/models/change`) and red-team report; consistent across plan after propagation. Production code change required (added to Phase 02 Modify list).
- `grep -r "RERANKER_MODEL_PATH"` → no remaining references; replaced everywhere with `RERANKER_PATH` (the actual identifier in `core/config_values.py:75` and `index_and_run.py:101`).
- `grep -r "EMBEDDING_MODEL_PATH"` → no remaining references; replaced with `EMB_MODEL_NAME` (the actual identifier).
- `grep -r "_current_reranker_path"` → declared in Phase 02 Step 8 + Step 11 prereq; consumed by validator dispatch loop; consistent.
- `grep -r "X-Forwarded-For"` → only in Phase 01 Security Considerations (negative — "trust requires proxy") and Phase 06 Step 6 (negative — "do NOT use XFF"); no contradictions.
- Phase 03 lock route, Phase 04 routing rebuild, Phase 05 single-sink scope — unaffected by validation decisions.
- Sprint 1 test floor recomputed: Phase 01 ≥6 + Phase 02 ≥16 (was ≥14) + Phase 03 ≥6 + Phase 04 ≥9 + Phase 05 ≥3 + Phase 06 ≥9 = **≥49 total** (was ≥47). Comfortably above the ≥25 floor.
- Phase header counts: Phase 02 acceptance criteria updated; Phase 02 Modify list updated; Phase 06 Step 6 + Step 11 updated. No stale references.

**Unresolved contradictions:** none.

**Recommendation:** proceed to `/ck:cook` with absolute path `C:\Work\rag_vi_cpu_full\plans\260521-1530-sprint1-critical-fixes\sprint1-critical-fixes-production-blocking-tdd-overview.md`. Failed: 0 after propagation; plan eligible for implementation.
