# Sprint 4 Phase 05 — Full-Suite Regression + KB-Routing Attack Rerun + Verification Gate

**Created:** 2026-05-21
**Status:** pending
**Priority:** Sprint 4 gate
**Depends on:** Phases 01-04

## Context Links

- Sprint 4 overview: `sprint4-kb-routing-calibration-descriptor-precompute-tdd-overview.md`
- Same gate pattern as Sprint 1 P06, Sprint 2 P05, Sprint 3 P07

## Overview

Verify all 4 Medium fixes together; no regression on Sprints 1-3; attack reruns confirm closure.

## Requirements

- All Phase 00-04 unit tests pass (≥37 new — Phase 00 has 2, Phase 01 has 6, Phase 02 has 11, Phase 03 has 12, Phase 04 has 11; sum updated post Validation Session 1 with Phase 00 prep)
- Existing pytest passes (no regression vs. **Sprint 3 baseline**: capture `pytest --collect-only -q | tail -1` against the Sprint-3 merge commit and pin as `_SPRINT3_BASELINE` in this phase before running the gate; replace the previous unsourced "≥653" number)
- 6 attack scenarios reproduced + blocked (was 4 — added HMAC-redaction reversibility, mismatched-queries endpoint leak, single-flight inflight cleanup, model-swap CPU storm; see [[F-SEC-1]], [[F-SEC-3]], [[F-INFLIGHT]], [[F-POOL]])
- Code-review subagent: 0 Critical accept on Sprint 4 diff
- p95 `/ask` latency unchanged (sample size: 500 queries, not 100, so p95 is the 25th-from-top — gate is statistically meaningful)
- Routing analytics endpoint stops leaking raw query text on ALL four endpoints (not just /confidence-timeline)
- `static/analytics.html` smoke test: page renders without `undefined` cells, mode_downgrade rate panel populates ([[F-FMA-03]])

## Architecture

```
Sprint 4 verification
│
├─ Layer 1 — Unit (Phases 01-04 own tests)
├─ Layer 2 — Integration (kb-routing flow end-to-end)
├─ Layer 3 — Attack rerun
│   calibration self-reinforcement, descriptor cold-start,
│   tiebreak silent misroute, routing-event PII leak
├─ Layer 4 — Performance
│   p95 routing decision latency vs Sprint 3 baseline
└─ Layer 5 — Diff review
    code-reviewer subagent on Stages 1-4 diff
```

## Related Code Files

**Create:**
- `tests/attacks/test_sprint4_calibration_does_not_self_reinforce.py`
- `tests/attacks/test_sprint4_descriptor_cold_start_no_first_user_latency.py`
- `tests/attacks/test_sprint4_tiebreak_no_reranker_falls_through_to_disambiguate.py`
- `tests/attacks/test_sprint4_routing_events_no_raw_query_leak.py`
- `tests/attacks/test_sprint4_routing_events_hmac_keyed_redaction.py`  ([[F-SEC-1]])
- `tests/attacks/test_sprint4_mismatched_queries_endpoint_no_leak.py`  ([[F-SEC-3]])
- `tests/attacks/test_sprint4_single_flight_recovers_after_encode_failure.py`  ([[F-INFLIGHT]])
- `tests/attacks/test_sprint4_model_swap_does_not_dos_routing.py`  ([[F-POOL]])
- `plans/260521-1800-sprint4-kb-routing-calibration-and-descriptor-precompute-hardening/reports/sprint4-completion-summary-and-followup-handoff.md`
- `plans/260521-1800-sprint4-kb-routing-calibration-and-descriptor-precompute-hardening/reports/sprint4-performance-comparison-vs-sprint3-baseline.md`
- `plans/260521-1800-sprint4-kb-routing-calibration-and-descriptor-precompute-hardening/reports/sprint4-code-review-stages-1-2-3-4-adjudicated.md`

## Implementation Steps

### Step 1 — Pre-merge env check
1. `git status` clean
2. Sprint 1, 2, 3 already merged (or rebased into Sprint 4 branch)

### Step 2 — Full pytest
1. Capture Sprint-3 baseline test count BEFORE merge: `git checkout <sprint3-merge> && pytest --collect-only -q | tail -1` → record as `_SPRINT3_BASELINE` in this phase doc (replaces the unsourced "653" used previously per [[F-AD-8]] discussion)
2. `pytest tests/ -v --tb=short -x`
3. Expected ≥ `_SPRINT3_BASELINE + 37` collected; 0 failures
4. If any flake: rerun targeted; document

### Step 3 — Attack 1: calibration self-reinforcement
1. `test_calibration_does_not_self_reinforce`:
   - Build dataset where train suggests aggressive thresholds, holdout fails Wilson lower-bound check
   - Run calibrator → asserts NOT persisted; report shows `accept=False` with `reject_reason` set
2. Run → MUST pass

### Step 4 — Attack 2: descriptor cold start
1. `test_descriptor_cold_start_no_first_user_latency`:
   - Bring KB go-live via API (returns 202; poll status URL until done)
   - Measure latency of first `/ask` against that KB
   - Assert: route latency comparable to subsequent routes (no first-call embed hit)
2. Run → MUST pass

### Step 5 — Attack 3: tiebreak no-reranker fallthrough
1. `test_tiebreak_no_reranker_falls_through_to_disambiguate`:
   - Construct routing scenario with low margin (RERANK_TIEBREAK)
   - Patch reranker to None
   - Call route flow through `core/kb_resolver.resolve_kb` → asserts `ResolverDecision.mode == "disambiguate"`, `kb_name is None`, `mode_downgrade is True`
   - Recorded routing event has `mode_downgrade=True` (verifies the end-to-end plumbing per [[F-FMA-03]])
2. Run → MUST pass

### Step 6 — Attack 4: routing events no raw leak (all 4 endpoints)
1. `test_routing_events_no_raw_query_leak`:
   - With `ROUTING_EVENTS_STORE_RAW_QUERIES` unset
   - Send 5 `/ask` queries with sensitive content
   - Admin GET each of `/api/analytics/routing/{distribution,confidence-timeline,override-rate,mismatched-queries}` → no raw text in any response body
   - Admin GET full event list → query field is `query_redacted` dict, not raw text
2. Run → MUST pass

### Step 6.5 — Attack 5: HMAC-keyed redaction is not rainbow-tableable ([[F-SEC-1]])
1. `test_routing_events_hmac_keyed_redaction`:
   - Compute `bare = hashlib.sha256(b"common query").hexdigest()[:16]`
   - Record event with query="common query"
   - Read event → assert `query_redacted.sha256_16 != bare` (proves keyed)
   - Reload module → record same query → assert digest changes (proves per-process secret rotates)
2. Run → MUST pass

### Step 6.6 — Attack 6: mismatched-queries endpoint pairs on hash, not raw query ([[F-SEC-3]])
1. `test_sprint4_mismatched_queries_endpoint_no_leak`:
   - Drive enough events to populate `/api/analytics/routing/mismatched-queries`
   - Hit the endpoint as admin → response has `query_redacted` field, NO raw `query` field
   - Pair logic still groups events correctly (same redacted hash → same group)
2. Run → MUST pass

### Step 6.7 — Attack 7: single-flight recovers after encode failure ([[F-INFLIGHT]])
1. `test_sprint4_single_flight_recovers_after_encode_failure`:
   - Patch embedding.encode to raise on first call, succeed on second
   - First request → encode raises, future fires set_exception, _inflight key popped
   - Second request → encode invoked again (key absent), succeeds
   - Assert: no permanent jam; second route returns valid descriptor
2. Run → MUST pass

### Step 6.8 — Attack 8: model swap does not DOS routing ([[F-POOL]])
1. `test_sprint4_model_swap_does_not_dos_routing`:
   - 50 fake go_live KBs flagged stale
   - Call `rebuild_kb_routing_components(state, new_path)` with mock encode taking 50ms each
   - Concurrently issue 10 `/ask` requests
   - Assert: `/ask` p95 latency during recompute < 2× steady-state baseline (not pegged at 100% CPU)
   - Assert: bounded executor at most 2 concurrent encodes
2. Run → MUST pass

### Step 7 — Performance baseline
1. Run kb-routing latency benchmark (synthetic 500 queries — was 100; raised so p95 = 25th-from-top is statistically meaningful)
2. Compare p50/p95 vs Sprint 3 baseline; assert delta within 5%
3. Document in `reports/sprint4-performance-comparison-vs-sprint3-baseline.md`

### Step 8 — Diff review
1. Spawn code-reviewer subagent on Sprint 4 diff (Phases 01-04)
2. Adjudicate findings; document in `reports/sprint4-code-review-stages-1-2-3-4-adjudicated.md`
3. Critical findings: fix before gate passes

### Step 9 — Cross-sprint smoke + analytics dashboard smoke
1. Re-run a representative subset from Sprint 1-3 attack tests:
   - rate-limit (Sprint 1)
   - app_config atomic (Sprint 1)
   - SessionKBStore lock (Sprint 1)
   - SQLite atomic (Sprint 2)
   - session-endpoint auth (Sprint 3)
   - prompt-delimiter (Sprint 3)
2. All must still pass
3. **Frontend smoke** (Validation Q4): start the server, send 5 `/ask` queries, open `/static/analytics.html`:
   - Routing dashboard renders (no `undefined` cells)
   - Hash badges display where raw queries used to render
   - mode_downgrade rate panel populates (zero is fine; presence of panel proves wiring)
   - Capture screenshot into `reports/sprint4-analytics-smoke.png`

### Step 10 — Final acceptance + handoff
1. All layers green
2. Mark phases completed
3. Generate `reports/sprint4-completion-summary-and-followup-handoff.md` listing:
   - 4 Medium fixes shipped
   - 15 red-team findings closed (Critical: F-AD-1, F-AD-2, F-AD-4, F-SEC-1, F-INFLIGHT; High: F-AD-3, F-AD-5, F-SEC-2, F-SEC-3, F-POOL, F-FMA-03, F-FMA-04; Medium: F-EVICTION, F-FMA-06, F8-SEC)
   - Open Low/Info findings deferred to backlog (with IDs)
   - Performance comparison link
   - Code-review adjudication link
4. Recommend follow-up backlog items (e.g. multi-worker shared rate-limit when scaling beyond 1 worker)

## Todo List

- [ ] Pre-merge env check
- [ ] _SPRINT3_BASELINE pinned (collected count from Sprint-3 merge commit)
- [ ] Full pytest passes (≥ baseline + 37)
- [ ] Attack 1-4 pass (original)
- [ ] Attack 5 (HMAC keyed redaction) pass
- [ ] Attack 6 (mismatched-queries no leak) pass
- [ ] Attack 7 (single-flight recovers from failure) pass
- [ ] Attack 8 (model swap does not DOS) pass
- [ ] Performance comparison documented (500-query bench, not 100)
- [ ] Diff review zero Critical
- [ ] Cross-sprint smoke pass
- [ ] `static/analytics.html` smoke (renders redacted dashboard; mode_downgrade panel populates)
- [ ] Phases marked completed
- [ ] Sprint 4 completion + follow-up handoff doc enumerates 15 closed red-team findings

<!-- Updated: Validation Session 1 - Phase 00 added; test counts +2 (35→37); analytics.html smoke added to Step 9 -->


## Success Criteria

- All 10 steps green
- Sprint 4 PR ready
- All Sprint 1-4 fixes verified end-to-end

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Calibration tests too slow on CI (uses real embedding) | Medium | Low | Mock embedding; keep real-model run as nightly |
| Descriptor pre-compute timing flaky on CI | Medium | Low | Use coarse threshold (e.g. < 500ms); not strict timing |
| Tiebreak flow integration test needs full app state | Low | Medium | Use existing `app_factory` test fixture |
| Frontend reads `query` field; redaction breaks dashboard | Medium | Medium | Coordinate frontend update; smoke test analytics page |

## Security Considerations

- Final defence-in-depth layer for kb-routing
- Sprint 4 close marks all 20 Medium findings + 16 accepted Critical findings shipped (Sprint 1-4 = full review closure)

## Next Steps

- Backlog: low-severity findings, multi-worker shared state, prompt-injection LLM-side filtering
- 1-week canary period before declaring full triage complete
