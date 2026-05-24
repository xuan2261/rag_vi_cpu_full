# Phase 06 — Full-Suite Regression + Attack Rerun + Concurrency Smoke

**Created:** 2026-05-21
**Status:** pending
**Priority:** Sprint 1 gate (must pass before merge)
**Depends on:** Phases 01, 02, 03, 04, 05 all complete
**TDD:** Yes — verification is itself a set of integration tests

**Red Team note (accepted):** Original draft had three scope problems:
1. Step 12 (manual UI smoke with real LLM) and Step 13 (perf baseline) — manual UI smoke is post-deploy, not gating; perf baseline is meaningless without a stored pre-Sprint baseline number. **Both cut.**
2. Step 14 (gate-level adversarial diff review by code-reviewer subagent) — duplicates the per-phase code-reviewer pass mandated by `development-rules.md`. **Cut.** Trust the per-phase reviews.
3. Phase 05 narrowed to Critical-14 only — citation-XSS attack (original Step 10) deferred to Sprint 3. **Cut from this phase.**
4. New: WEB_CONCURRENCY assertion as gating step (Finding 13) — single-worker assumption is the foundation of every Phase 01/03/04 in-process fix. Must fail boot if `WEB_CONCURRENCY > 1`.
5. Original budget "<30 min" was unrealistic for the 14-step gate. New budget: **<60 min total**.

## Context Links

- Overview: `sprint1-critical-fixes-production-blocking-tdd-overview.md`
- All phase files in same directory
- Original review findings: contained in this conversation; sensitive items reproducible from listed file:line

## Overview

Sprint 1 contains 5 independent phases touching different files. Each phase has unit tests proving its individual fix, plus a per-phase code-reviewer pass. Phase 06 is the integration gate that proves:

1. All phase tests pass together (no inter-phase regression)
2. The original 500+ test suite still passes (no broader regression)
3. Hand-run attack reproductions on the unfixed branch all blocked on the fixed branch
4. Service stays responsive under concurrency stress
5. Single-worker assumption is **enforced** at startup (not just documented)

## Key Insights

- Single-worker prod assumption MUST be **enforced** at this stage — if `WEB_CONCURRENCY > 1` slips in, several Critical fixes won't hold. Add a fail-boot assertion, not a comment.
- Concurrency smoke is REQUIRED because async-loop fixes (Phase 01) and lock additions (Phase 03) can deadlock or starve under load — unit tests miss these.
- Attack reruns prove the AVAILABILITY of the fix, not just the unit-test claim.
- Per-phase code-reviewer passes already exist; gate-level diff review is duplication. Trust the per-phase reviews; surface contradictions only if a phase's review missed something obvious during integration.

## Requirements

### Functional
- All Phase 01-05 unit tests pass (target: ≥35 new tests added across phases — revised from ≥48 after Sprint 1 scope cuts)
- Existing 500+ pytest suite passes (no regression)
- 5 attack scenarios reproduced + blocked (was 6 — citation-XSS dropped, follows Phase 05 scope)
- 3 concurrency smoke scenarios pass
- Startup fails fast if `WEB_CONCURRENCY > 1` (or equivalent multi-worker config detected)

### Non-functional
- Total verification runtime < 60 minutes (revised from <30 min per Red Team finding 9)
- All hand-run attacks documented + scripted (so future regressions are detectable)

## Architecture

```
Sprint 1 verification gate
│
├─ Layer 1 — Unit
│   pytest tests/ -v
│   → all pass (existing + new)
│
├─ Layer 2 — Concurrency smoke
│   3 scripts under tests/smoke/
│   → no RuntimeError, no slot leak, no event-loop stall
│
├─ Layer 3 — Attack rerun
│   5 scripts under tests/attacks/
│   → all attacks return safe behaviour (rate-limit, validation, exception sanitization)
│
└─ Layer 4 — Worker-count guardrail
    Startup assertion test: WEB_CONCURRENCY=2 → service refuses to boot with clear error
```

## Related Code Files

**Modify:**
- `index_and_run.py` (add startup assertion: fail boot if multi-worker detected)

**Create:**
- `tests/smoke/test_concurrent_ask_stream_no_slot_leak_smoke.py`
- `tests/smoke/test_event_loop_responsive_under_load_smoke.py`
- `tests/smoke/test_session_kb_store_stress_smoke.py`
- `tests/attacks/test_attack_200_curl_loop_blocked_by_rate_limit.py`
- `tests/attacks/test_attack_4_bad_stream_requests_no_permanent_slot_exhaustion.py`
- `tests/attacks/test_attack_corrupted_app_config_does_not_reset.py`
- `tests/attacks/test_attack_path_injection_via_config_endpoint_blocked.py`
- `tests/attacks/test_attack_semantic_router_failure_no_internal_leak.py`
- `tests/test_startup_rejects_multi_worker_config.py`
- `tests/conftest_smoke.py` (smoke-specific fixtures: real httpx clients, ephemeral state)

**Cut from this phase (per Red Team note):**
- ~~`tests/attacks/test_attack_xss_via_citation_chunk_neutralized.py`~~ — Phase 05 scope cut to Critical-14 only; citation XSS deferred to Sprint 3.
- ~~Step 12 manual UI smoke~~ — post-deploy concern, not gating.
- ~~Step 13 perf baseline~~ — no stored pre-Sprint baseline; "no metric regressed by > 10%" claim is meaningless without reference numbers.
- ~~Step 14 adversarial diff review~~ — per-phase code-reviewer passes already mandated; gate-level duplication.

## Implementation Steps (TDD-style verification)

### Step 1 — Pre-merge environment check
1. Bash:
   - `git status` — clean working tree (only Sprint 1 changes)
   - `git diff main...HEAD --stat` — ensure scope matches phases
   - Confirm `Dockerfile` CMD still single-process; `docker-compose.yml` workers count unchanged
2. If any drift detected: STOP, escalate before continuing

### Step 2 — Full test suite
1. `pytest tests/ -v --tb=short -x` (stop on first fail)
2. Expected: ≥535 tests pass (500 existing + ~35 new minimum)
3. If fails: route back to phase that introduced the regression

### Step 3 — Concurrency smoke 1: SSE slot leak under load
1. `tests/smoke/test_concurrent_ask_stream_no_slot_leak_smoke.py`:
```python
import httpx, asyncio, time

async def stress():
    async with httpx.AsyncClient(timeout=10) as client:
        # 100 mixed requests: 50 valid streams, 50 crafted-fail streams
        tasks = []
        for i in range(50):
            tasks.append(client.post("/ask/stream", json={"question":"normal","kb":"default"}))
            tasks.append(client.post("/ask/stream", json={"question":"x"*50000,"kb":"<bogus>"}))  # validation fail
        await asyncio.gather(*tasks, return_exceptions=True)

    # After all complete, slot counter must be zero
    from core.sse_concurrency import get_active_slots
    assert get_active_slots() == 0, f"slot leak: {get_active_slots()} still held"

def test_no_slot_leak_after_mixed_load():
    asyncio.run(stress())
```
2. Run → MUST pass

### Step 4 — Concurrency smoke 2: event-loop responsiveness
1. `tests/smoke/test_event_loop_responsive_under_load_smoke.py`:
   - Fire 20 slow `/ask/stream` requests (each retrieval mocked to take 2s)
   - Concurrently poll `/api/v1/health/live` 50x at 50ms intervals
   - Assert: every `/health/live` returns within 200ms; p95 < 100ms
2. Run → MUST pass (proves Phase 01's `to_thread` wrapper works)

### Step 5 — Concurrency smoke 3: SessionKBStore stress
1. `tests/smoke/test_session_kb_store_stress_smoke.py`:
   - 50 threads × 5s alternating `update("s%d" % rand(0,10), ...)` and `cleanup_expired()`
   - Assert: zero exceptions; final `_sessions` size sane (≤10)
2. Run → MUST pass (proves Phase 03 lock works under load)

### Step 6 — Attack rerun 1: 200-curl loop
1. `tests/attacks/test_attack_200_curl_loop_blocked_by_rate_limit.py`:
   - 200 sequential `/ask` from same `request.client.host` mock
   - Assert: 1 returns 200, 199 return 503; service still serves OTHER mocked IPs concurrently

   **Red Team note (accepted):** TestClient hardcodes `request.client.host = "testclient"`. To exercise IP variance, monkey-patch ASGI scope or use `httpx.AsyncClient` against a real socket bound to localhost with custom headers. Document the test mechanism explicitly so future maintainers don't think the test exercises real-network IP differentiation.

   <!-- Updated: Validation Session 1 - pin test mechanism (Q3=A) -->

   **Validation Session 1 (Q3=A):** ASGI scope monkey-patch is the chosen mechanism. Add a fixture in `tests/conftest_smoke.py`:
   ```python
   @pytest.fixture
   def asgi_client_with_ip(app):
       """Wraps app so each request's scope['client'] = (configurable_ip, port)."""
       def _make(ip: str) -> AsyncClient:
           class _IPMiddleware:
               def __init__(self, app): self.app = app
               async def __call__(self, scope, receive, send):
                   if scope.get("type") == "http":
                       scope = {**scope, "client": (ip, 12345)}
                   return await self.app(scope, receive, send)
           transport = ASGITransport(app=_IPMiddleware(app))
           return AsyncClient(transport=transport, base_url="http://test")
       return _make
   ```
   Tests use `client_ip_a = asgi_client_with_ip("10.0.0.1")` and `client_ip_b = asgi_client_with_ip("10.0.0.2")` to prove independent rate-limit buckets. Do NOT use `httpx.AsyncClient` with `X-Forwarded-For` — Phase 01 README explicitly disables proxy-header trust on LAN deploy, so an XFF-based test would exercise code that prod doesn't run.
2. Run → MUST pass (proves Phase 01 rate-limit + None-guard on `request.client`)

### Step 7 — Attack rerun 2: SSE leak via crafted bad request
1. `tests/attacks/test_attack_4_bad_stream_requests_no_permanent_slot_exhaustion.py`:
   - Patch `state.get_emb` to raise once
   - Send 4 `/ask/stream` triggering the failure
   - Send 5th legitimate `/ask/stream` → MUST get a slot
2. Run → MUST pass (proves Phase 01 slot leak fix)

### Step 8 — Attack rerun 3: corrupted config does not reset
1. `tests/attacks/test_attack_corrupted_app_config_does_not_reset.py`:
   - Pre-populate `app_config.json` with valid `{"kb_router_thresholds": {...}, "llm_model_path": "valid_path"}`
   - Corrupt main file to garbage
   - Restart `AppConfigManager`
   - Assert: `ConfigCorruptedError` raised; main file NOT defaulted (still garbage on disk for admin to inspect/restore)
2. Run → MUST pass (proves Phase 02 atomic + no auto-reset)

### Step 9 — Attack rerun 4: path injection blocked (all three model kinds)
1. `tests/attacks/test_attack_path_injection_via_config_endpoint_blocked.py`:
   - For each kind in (`llm`, `embedding`, `reranker`):
     - With admin token, POST `/config -d '{f"{kind}_model_path": "C:/Windows/foo.gguf"}'`
     - Assert: 200 with reject log OR 400; persisted config UNCHANGED for that key
   - Test default-deny: POST `/config -d '{"new_path": "/tmp/x"}'` → rejected
   - Restart simulated → startup loads original env-default for all three kinds; if a poisoned entry was already on disk, startup self-heals (overwrites with env default)
2. Run → MUST pass (proves Phase 02 sink + source validation across all model kinds + self-heal)

### Step 10 — Attack rerun 5: internal exception not leaked
1. `tests/attacks/test_attack_semantic_router_failure_no_internal_leak.py`:
   - Patch a pipeline to raise `RuntimeError("/srv/secrets/db.sqlite locked, version 3.41.2")`
   - Call `/ask` (or direct `semantic_router.route`)
   - Assert: response does NOT contain `/srv/secrets`, `db.sqlite`, `3.41.2`, `RuntimeError`
   - Assert: log contains all those + correlation_id
   - Assert: `result.metadata["correlation_id"]` is a 12-char hex string
2. Run → MUST pass (proves Phase 05 leak fix)

### Step 11 — Worker-count guardrail (NEW per Red Team finding 13)

<!-- Updated: Validation Session 1 - pin guardrail location (Q4=A) -->

**Validation Session 1 (Q4=A):** Place the assertion at the **top of `index_and_run.py`**, before any model imports / GPU init / FAISS load. Mirrors Phase 02's saved-path validation that already lives there. `core/app_factory.py` is too late — the heavy startup work would already have run by the time the guard fires.

1. Add to `index_and_run.py`, immediately after the `import os` block at the top of the file (before `from core.config_values import RAGConfig` and any model-loading work):
```python
import os
_workers = int(os.environ.get("WEB_CONCURRENCY", "1"))
if _workers > 1:
    raise SystemExit(
        f"FATAL: Sprint 1 fixes assume single-worker uvicorn. "
        f"WEB_CONCURRENCY={_workers} detected. "
        f"SSE slot counter, conversation memory, KB router, embedding cache "
        f"are per-process and will desynchronise across workers. "
        f"Run with WEB_CONCURRENCY=1 or wait for Sprint 2 multi-worker rework."
    )
```
2. Add `tests/test_startup_rejects_multi_worker_config.py`:
   - `test_startup_rejects_web_concurrency_gt_1` — set env var, import startup, assert SystemExit raised with the explanatory message
   - `test_startup_accepts_web_concurrency_1` — default config, no exit
   - `test_startup_accepts_unset_web_concurrency` — env unset, no exit
3. Run → MUST pass

## Todo List

- [ ] Pre-merge env check passes
- [ ] Full pytest passes (≥535 tests)
- [ ] Concurrency smoke 1 (SSE leak under load) passes
- [ ] Concurrency smoke 2 (event-loop responsiveness) passes
- [ ] Concurrency smoke 3 (SessionKBStore stress) passes
- [ ] Attack rerun 1 (200-curl) passes
- [ ] Attack rerun 2 (4-bad-stream) passes
- [ ] Attack rerun 3 (corrupted config) passes
- [ ] Attack rerun 4 (path injection — all three kinds + default-deny + self-heal) passes
- [ ] Attack rerun 5 (router exception leak) passes
- [ ] Worker-count guardrail asserted at startup; test passes
- [ ] `plan.md` overview updated; phases marked completed
- [ ] Completion summary written

## Success Criteria

- All 11 step gates green
- Verification report committed to `reports/`
- Sprint 1 PR ready: title `Sprint 1 — close 7 Critical findings from full codebase review`, body links to overview and each phase
- Production deploy unblocked

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Smoke tests flaky on slow CI | Medium | Medium | Tag as `@pytest.mark.smoke`, separate runner; retry once |
| TestClient cannot vary `request.client.host`; rate-limit test theatre | Medium | High | Use `httpx.AsyncClient` against real localhost socket OR ASGI scope monkey-patch; document mechanism in test |
| Per-phase code-reviewer pass missed something only visible at integration | Medium | Medium | If integration smoke or attack rerun fails, route back to the phase whose code was implicated; do NOT spawn a gate-level review (cut per Red Team) |
| Adversarial finding surfaces during smoke that needs Critical fix | Medium | High | Sprint 1 budget allows 1 fix cycle; if 2+ Critical found, escalate to user |
| Test isolation: smoke leaks state across tests | Medium | High | Use `httpx` AsyncClient with fresh app instance per smoke test; `pytest-asyncio` fixtures |
| Worker-count guardrail blocks legitimate ops scaling | Low | Low | Guardrail is explicit + documented; ops contact dev to lift in Sprint 2 |

## Security Considerations

- All attack scripts must be reproducible AND tagged so a regression in Sprint 2+ that re-opens the hole gets caught immediately
- Logs from attack tests must NOT leak details to stdout (CI logs are publishable artefacts)
- Worker-count guardrail is a defence-in-depth assertion: documents the assumption that all in-process state (SSE, conversation, KB router) is single-worker. Future ops who try to scale silently get a clear error instead of a slow-burn data-fragmentation regression.

## Next Steps

After Sprint 1 ships:
- Sprint 2 plan: async sweep across `routes/` (Critical 10 + Medium store-blocking) + multi-worker rework (move SSE counter, conversation memory, KB router into shared store so worker-count guardrail can be lifted)
- Sprint 3 plan: error-envelope HTML strip (A-M-6), citation sanitization across all fields (A-M-7), public-health path-leak removal (D-M-3), prompt-delimiter expansion, Pydantic schemas, auth on session endpoints, descriptor-hash format change with migration script (Phase-04 Step-13 cut item)
- Sprint 4 plan: kb-routing calibration hardening, tiebreak fail-closed, descriptor eager precompute

Document open questions for team (from review):
- Will deploy ever switch to multi-worker? Drives Sprint 2 priority on `model_state_store` race + lifting worker-count guardrail
- Should conversation memory persist across restart? (Currently in-memory thuần, lost on every deploy)
- Frontend UI dependency on `/health` `path` field? Decides whether `/api/v1/status` migration breaks UI (Sprint 3 D-M-3 work)
