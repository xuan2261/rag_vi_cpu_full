---
name: sprint4-kb-routing-hardening-tdd-overview
description: Sprint 4 overview — KB-router calibration validation, descriptor pre-compute, tiebreak fail-closed, routing-event PII redaction (5 phases, TDD)
metadata:
  type: project
  status: pending
  priority: Sprint 4 (Medium-severity routing finish)
  blockedBy: [project:260521-1730-sprint3-auth-and-validation-and-prompt-delimiter-hardening]
  blocks: []
---

# Sprint 4 — KB-Routing Hardening: Calibration, Descriptor Pre-compute, Tiebreak, PII

**Created:** 2026-05-21
**Mode:** `--deep --tdd`
**Predecessor:** Sprint 3
**Status:** pending

## Why this sprint exists

The kb-auto-routing feature shipped in `plans/260519-2145-kb-auto-routing/` (Phases 1-10 complete). Five Medium-severity findings remain on its margins:

| ID | Finding | File:Line |
|---|---|---|
| E-M-2 | `descriptor_vector` lazy-computed on first route → first user pays embed latency; if user query happens BEFORE first warm-up, route stalls. Also: no signal whether descriptor is up-to-date with the live embedding model. | `core/kb_router.py:97-127` |
| E-M-3 | Calibration uses the SAME labeled set for fitting AND scoring (`sample_queries` from go_live KBs); no held-out validation; percentile choices (80/20) are arbitrary. Self-reinforces existing bias. | `core/kb_router_calibration.py:69-102` |
| E-M-6 | `resolve_tiebreak` falls back to `kb_names[0]` when reranker missing OR `merged` empty — silent no-op routes to alphabetical first KB, masks misconfig. | `core/kb_router_tiebreak.py:168-171` |
| E-M-7 | `record_routing_decided` and friends store full `query` text + session_id in 5000-event in-memory deque; admin endpoints expose verbatim. PII / search-query leak. | `core/routing_events.py:31-51` |
| E-M-8 | `KBRouter.__init__` accepts `current_embedding_model_hash` but `routes/state.py:451-459` constructs `KBRouter(emb_loader(None), kb_manager)` WITHOUT it → stale-hash filter never trips → already covered by Sprint 1 Phase 4. NOT in scope here. |

This sprint closes E-M-2, E-M-3, E-M-6, E-M-7. E-M-8 lives in Sprint 1.

## Scope

| # | Phase | Files | Severity | TDD |
|---|---|---|---|---|
| 0 | Atomic IO helper prep (`core/_atomic_io._write_text_atomic`) | `core/_atomic_io.py` | prep | Yes |
| 1 | KB-router calibration percentile bias + held-out validation | `core/kb_router_calibration.py` | E-M-3 | Yes |
| 2 | Descriptor eager pre-compute at go-live + single-flight lazy fallback | `core/kb_descriptor.py`, `core/kb_router.py`, `routes/knowledge_base.py` | E-M-2 | Yes |
| 3 | Rerank-tiebreak fail-closed on empty fallback | `core/kb_router_tiebreak.py`, `core/kb_router.py` | E-M-6 | Yes |
| 4 | Routing-events PII redaction + hash-truncation by default + frontend dashboard update | `core/routing_events.py`, `routes/analytics_routing.py`, `static/analytics.html` | E-M-7 | Yes |
| 5 | Full-suite regression + routing attack rerun + verification gate | `tests/attacks/test_sprint4_*` | gate | — |

## Verified context

Each phase opens with grep / line-citation evidence. Findings hand-walked, not auto-translated from review.

**Verified:**

- `core/kb_router_calibration.py:82-83` — `np.percentile(correct_margins, 80)` for delta_high, `np.percentile(correct_margins, 20)` for delta_low. Same dataset for fit and evaluate, no split.
- `core/kb_router.py:104-127` — `_ensure_descriptor_vector` lazily computes `self.embedding.encode(descriptor_text)` on first call per KB; persists via `set_descriptor_vector` but original write is non-atomic and silently swallowed (`except Exception: pass`).
- `core/kb_router_tiebreak.py:168-171` — `if rerank_fn is None or not merged: return kb_names[0]` — falls back to alphabetical/first candidate even when rerank explicitly fails.
- `core/routing_events.py:39-51` — `query` field stored verbatim; no truncation, no hashing, no scrubbing.

## Cross-sprint dependency

**Blocks on:** Sprint 3 complete (no overlap, but ordering keeps PR queue linear).
**Blocks:** none.

## Success criteria (sprint-level)

- All 4 Medium fixes verified with TDD
- ≥42 new tests added (Phase 00 has 2, Phase 01 has 6, Phase 02 has 11, Phase 03 has 12, Phase 04 has 11; sum updated post Validation Session 1 with Phase 00 prep)
- Full pytest passes (≥ `_SPRINT3_BASELINE + 37` — baseline pinned in Phase 05 Step 2 against the Sprint-3 merge commit; replaces the previous unsourced "≥653" number)
- All four `/api/analytics/routing/*` endpoints no longer leak raw queries (not just `/confidence-timeline`)
- `static/analytics.html` reads `query_redacted.sha256_16` (not `query`); mode_downgrade rate panel renders
- Calibration on degenerate datasets refuses to overwrite thresholds
- Descriptor pre-compute happens AT go-live transition (executor-submitted task on shared bounded ThreadPoolExecutor), not first user request
- Tiebreak fail-closed on empty merged AND on missing reranker AND on rerank-no-winner
- p95 `/ask` latency unchanged (500-query bench, not 100)

## Risk Assessment (sprint-level)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Held-out split shrinks training set below floor for small fleets | Medium | Medium | Floor raised to 80 (from 40); skip if total < 80; Wilson lower bound replaces raw point estimate ([[F-FMA-04]]) |
| Descriptor eager compute blocks go-live transition longer than UI timeout | Low | Medium | Submit to bounded `state.kb_descriptor_executor` (max_workers=2); flip `go_live=true` only after encode completes; return 202 + status URL backed by `state.kb_precompute_status[name]` Future ([[F-FMA-06]], Validation Q3) |
| PII redaction breaks existing analytics dashboard | Low | Low | Keep optional `?include_query_hashes=true` admin param; all four analytics endpoints audited ([[F-SEC-3]]) |
| Tiebreak fail-closed surfaces previously-hidden DISAMBIGUATE cases | Medium | Low | Document; UX still asks user, no breakage |
| Single-flight inflight dict leaks under encode failure | High (without cleanup) | High | Mandatory `finally: _inflight.pop(key, None)` ([[F-INFLIGHT]]) |
| Recompute storm fleet-wide on model swap | High at 50+ KBs | High | Bounded `ThreadPoolExecutor(max_workers=2)`; backlog cap=4 ([[F-POOL]]) |
| HMAC redaction's per-process secret breaks long-range correlation | Acceptable | Low | Documented; analytics within-process only |

## Phase order

0. → 1. → 2. → 3. → 4. (Phase 0 unblocks atomic-write helper for Phases 1 + 2; remaining fixes are independent and could parallelise but linear PR keeps review small)
5. (after 0-4)

## Red Team Review

**Date:** 2026-05-21
**Reviewers:** code-reviewer × 3 hostile lenses (Assumption Destroyer, Security Adversary, Failure Mode Analyst)
**Total findings collected:** 24 — deduplicated and capped at 15.
**Disposition:** 15 Accept, 9 Rejected (no `file:line` evidence OR redundant with accepted finding).

### Reports
- `reports/from-code-reviewer-to-planner-red-team-assumption-destroyer-plan-review-report.md`
- `reports/from-code-reviewer-to-planner-red-team-security-adversary-plan-review-report.md`
- `reports/from-code-reviewer-to-planner-red-team-failure-mode-analyst-plan-review-report.md`

### Accepted findings (15)

| ID | Sev | Phase | Headline | Disposition |
|---|---|---|---|---|
| F-AD-1 | Critical | 01,02 | Sprint 1 P2 atomic-write helper is module-private to `core/app_config.py`; cannot be imported. | Accept — Phase 02 ships local helper; Phase 01 reuses it |
| F-AD-2 | Critical | 02 | "Sprint 1 P4 model-swap event API" doesn't exist; P4 is a direct function call. | Accept — Phase 02 extends `rebuild_kb_routing_components` directly |
| F-AD-3 | High | 02 | `set_descriptor_vector(name, vec, hash=…)` extension breaks lazy fallback at `core/kb_router.py:124`. | Accept — `hash` and `expected_go_live` are kwargs with safe defaults; lazy caller updated |
| F-AD-4 | Critical | 03 | `routes/ask_routing.py` does not exist; real caller is `core/kb_resolver.py:174-178`; defect E-M-6 not closed by drafted fix. | Accept — Phase 03 retargets `kb_resolver._maybe_tiebreak`; uses `_DOWNGRADE_TO_DISAMBIGUATE` sentinel |
| F-AD-5 | High | 03 | Happy-path test cannot distinguish rerank-winner from `pick_rerank_winner` internal `fallback = kb_order[0]`. | Accept — fail-closed contract pushed into `pick_rerank_winner`; `kb_order` fallback removed |
| F-SEC-1 | Critical | 04 | `sha256(query)[:16]` is unkeyed; Vietnamese-legal corpus rainbow-tableable in minutes. | Accept — switched to `HMAC-SHA256(_PROCESS_SECRET, query)[:16]`; secret rotates per process |
| F-SEC-2 | High | 04 | `kb` name verbatim + `session_id_hash[:16]` → full session-to-topic correlation. | Accept — `ROUTING_EVENTS_REDACT_KB=1` flag; multi-tenant deployments must enable |
| F-SEC-3 | High | 04 | `/api/analytics/routing/mismatched-queries:110` returns `e.get("query")` raw; only `/confidence-timeline` redacted. | Accept — endpoint added to Modify list; pairing key changed to redacted hash |
| F-INFLIGHT | Critical | 02 | Single-flight `_inflight` has no exception/timeout cleanup → permanent jam. | Accept — mandatory `finally: _inflight.pop(key, None)`; `set_exception` on raise; tests cover both paths |
| F-POOL | High | 02 | `recompute_stale_descriptors` thread pool unbounded; 50-KB swap → 25 CPU-sec storm. | Accept — `state.kb_descriptor_executor = ThreadPoolExecutor(max_workers=2)`; backlog cap=4 + WARN |
| F-FMA-03 | High | 03 | `mode_downgrade` flag on `record_routing_decided` not threaded → analytics rate stuck at zero. | Accept — `mode_downgrade` carried in `RoutingDecision`/`ResolverDecision`; threaded through `routes/ask_routing.py:71` |
| F-FMA-04 | High | 01 | Holdout=8 → stderr ≈ 0.18; 5% slack gate is statistical noise. | Accept — floor raised to 80; gate uses Wilson 95% lower bound |
| F-EVICTION | Medium | 04 | `_events[0].get("epoch", now) < cutoff` defaults to `now` → legacy events never evict. | Accept — default to `0`; on-import scrub stamps legacy entries |
| F-FMA-06 | Medium | 02 | Eager precompute synchronous in admin HTTP thread; BGE-M3 first-call (5-30s) blows request budget. Diagram contradicts Risk row. | Accept — committed to executor-submitted task on `state.kb_descriptor_executor` + 202 + status URL backed by `state.kb_precompute_status` Future (Validation Q3 picked executor over BackgroundTasks/asyncio.create_task); contradiction resolved |
| F8-SEC | Medium | 02 | TOCTOU: descriptor written for KB whose `go_live` flipped mid-encode. | Accept — `set_descriptor_vector(expected_go_live=True)` guard + re-fetch under lock |

### Rejected findings (9)
- **F-AD-6** (timestamp/epoch dual-format) — superseded by F-EVICTION fix (default-0 + on-import scrub).
- **F-AD-7** (7-day eviction is no-op @ 5000-cap) — design redundancy, not correctness; documented as accepted policy.
- **F-AD-8** (≥653 unsourced gate) — addressed inline in Phase 05 (`_SPRINT3_BASELINE` capture); kept as design note, not a Critical/High finding.
- **F-FMA-05** (tiebreak log lacks KB names) — already mandated in Phase 03 Step 7 update; no new finding required.
- **F-FMA-08** (`set_store_raw_queries` xdist race) — kept as Phase 04 implementation note (`_set_store_raw_queries` private; autouse reset fixture).
- **F7-SEC** (env flag truthy spelling) — nice-to-have hardening; deferred to backlog.
- Three findings rejected for missing `file:line` evidence (per Step 5.5 evidence filter).

### Whole-Plan Consistency Sweep

Sweep performed after edits applied. Decision delta and reconciliation results below.

**Decision delta from accepted findings:**
- "Sprint 1 P2 atomic write helper" → local helper inside Phase 02; Phase 01 also references the local helper, NOT the Sprint 1 helper.
- "Sprint 1 P4 model-swap event" → direct call from `rebuild_kb_routing_components`; no event API.
- `routes/ask_routing.py` is a real file (caller for `record_routing_decided`); the *tiebreak* downgrade now lives in `core/kb_resolver.py`, not in any phantom routing module.
- `set_descriptor_vector` signature: `(kb_name, vec, *, hash: Optional[str] = None, expected_go_live: bool = True) → bool`.
- `pick_rerank_winner` returns `Optional[str]` with no `kb_order` fallback.
- `RoutingDecision` / `ResolverDecision` carries `mode_downgrade: bool`.
- Calibration floor raised to 80; gate uses Wilson lower bound.
- Routing-events redaction is HMAC-keyed; `ROUTING_EVENTS_REDACT_KB` flag added.
- Eviction `epoch` default = 0 (not `now`).
- `state.kb_descriptor_executor` is a new bounded executor.

**Reconciled across plan files:**
- Overview's Verified-context line about `core/kb_router_tiebreak.py:168-171` remains accurate. Added cross-reference to F-AD-5 ([[]] link) below.
- Overview's Risk Assessment row "Held-out split shrinks training set below `_MIN_DATASET_SIZE` for small fleets" remains directionally correct, but the floor moved 40 → 80.
- Overview "≥653 tests" replaced with `_SPRINT3_BASELINE + 35` in Phase 05; this overview now reflects the same.

**Outstanding contradictions:** none — all phase files reconciled with the accepted findings.

## Validation Log

### Session 1 — 2026-05-21
**Trigger:** `/ck:plan validate` invocation. `## Red Team Review` already present with verification evidence, so Verification Pass (Step 2.5) limited to scanning for `[UNVERIFIED]` tags (none found). Interview ran on remaining genuine open decisions.
**Questions asked:** 4

#### Questions & Answers

1. **[Architecture]** Phase 01 Step 9 says it "uses the local atomic-write helper described in Phase 02 Step 1.5", but phases run in order 01 → 02 → 03 → 04. Phase 01 cannot consume a helper that doesn't exist yet. How should this be resolved?
   - Options: Pull helper into a Phase 0 prep step (Recommended) | Reorder: Phase 02 ships before Phase 01 | Phase 01 inlines its own copy of the helper
   - **Answer:** Pull helper into a Phase 0 prep step (Recommended)
   - **Rationale:** Eliminates phase-ordering contradiction; both phases import a single shared module (`core/_atomic_io._write_text_atomic`); preserves smaller/simpler PR sequence; matches existing Phase 02 wording "or core/_atomic_io.py if more shared use is anticipated".

2. **[Assumptions]** Phase 04 ships `ROUTING_EVENTS_REDACT_KB=1` as opt-in (default OFF). Multi-tenant deployments must remember to flip it; if they forget, `kb` + `session_id_hash` correlation leaks session-to-topic mapping. F-SEC-2 accepted this default but flagged the risk. Confirm or flip?
   - Options: Keep default OFF; document flag in INSTALLATION.md (Recommended) | Flip default ON; add opt-OUT for single-tenant | Auto-detect on go-live KB count
   - **Answer:** Keep default OFF; document flag in INSTALLATION.md (Recommended)
   - **Rationale:** This codebase is predominantly single-tenant per CLAUDE.md context; flipping the default would break analytics dashboards on the majority of installs. Documentation in INSTALLATION.md is sufficient signal for multi-tenant operators. Confirms F-SEC-2 disposition.

3. **[Architecture]** Phase 02 says go-live precompute runs as "FastAPI BackgroundTasks or asyncio.create_task". Status URL needs to find the task. Which primitive?
   - Options: Bounded ThreadPoolExecutor on AppState + status dict (Recommended) | FastAPI BackgroundTasks | asyncio.create_task
   - **Answer:** Bounded ThreadPoolExecutor on AppState + status dict (Recommended)
   - **Rationale:** Reuses `state.kb_descriptor_executor` already mandated by F-POOL for stale-recompute. One concurrency model for both eager and stale paths. Future is naturally pollable for the status endpoint via `state.kb_precompute_status` dict. BackgroundTasks does not expose Future for polling; create_task on the event loop is wrong for CPU-bound BGE-M3 encode.

4. **[Scope]** Phase 04 changes `query` → `query_redacted.sha256_16` across all 4 routing-analytics endpoints. `static/analytics.html` is listed in Modify but no concrete UI change is specified. In or out of Sprint 4?
   - Options: In Sprint 4: update analytics.html in Phase 04 (Recommended) | Out of scope: ship backend now, frontend in follow-up plan | Out of scope AND keep backwards-compat alias `e.query = ''`
   - **Answer:** In Sprint 4: update analytics.html in Phase 04 (Recommended)
   - **Rationale:** Backend ship without frontend ship breaks the dashboard for ~1 day of broken UX. ~30 LOC of HTML/JS is small enough to land in the same PR. Phase 04 Step 13 added; Phase 05 Step 9 adds smoke-test to verify rendered page.

#### Confirmed Decisions
- **Phase 0 prep:** Ship `core/_atomic_io._write_text_atomic` as Phase 00 before Phase 01. Phase 01 Step 9 + Phase 02 Step 1.5 both import this shared module. ([[Q1]])
- **KB redaction default:** OFF. Documented as opt-in for multi-tenant in INSTALLATION.md. F-SEC-2 disposition confirmed. ([[Q2]])
- **BG primitive:** `state.kb_descriptor_executor: ThreadPoolExecutor(max_workers=2)` shared by eager precompute AND stale recompute. `state.kb_precompute_status: dict[str, tuple[Future, float]]` for status URL. ([[Q3]])
- **Frontend in scope:** Phase 04 Step 13 ships `static/analytics.html` updates; Phase 05 Step 9 smoke-tests rendered page. ([[Q4]])

#### Action Items
- [x] Created `phase-00-atomic-io-helper-prep.md` — 2 tests, ~25 LOC helper
- [x] Phase 01 Step 9 + Todo updated to import from Phase 00
- [x] Phase 02 Step 1.5 + Architecture diagram + Todo + Risks + Modify list updated for executor primitive + shared executor
- [x] Phase 04 Step 13 added (frontend); Modify list adds `static/analytics.html`; Todo adds dashboard task; Risk row resolved
- [x] Phase 05 Step 9 adds frontend smoke test; test count 35 → 37; Requirements + Todo updated
- [x] Overview Scope table adds Phase 0 row; Phase order line includes 0; success criteria updated; sprint-level test count 40 → 42

#### Impact on Phases
- **Phase 00 (NEW):** Ships shared `core/_atomic_io._write_text_atomic` helper.
- **Phase 01:** Step 9 now imports from Phase 00 instead of forward-referencing Phase 02.
- **Phase 02:** Step 1.5 now an import-verification step, not helper creation; Architecture diagram replaces "background_task" with `state.kb_descriptor_executor.submit(...)` and adds `state.kb_precompute_status` Future-polling sketch; Modify list explicit on `kb_precompute_status`; Risk row added for executor contention between eager + stale; resolved Risks updated for Phase 00 prep + executor decision.
- **Phase 03:** No change — already independent.
- **Phase 04:** Step 13 added (frontend); Modify list explicit on `static/analytics.html`; Todo, Risk row, Success Criteria updated.
- **Phase 05:** Step 9 cross-sprint smoke now includes frontend smoke; test count `+35` → `+37`.
- **Overview:** Scope table adds Phase 0; phase order `1→2→3→4` → `0→1→2→3→4`; sprint-level test counts updated; success criteria mention executor primitive + frontend redaction.

### Whole-Plan Consistency Sweep

**Files reread:** `sprint4-kb-routing-calibration-descriptor-precompute-tdd-overview.md`, `phase-00-atomic-io-helper-prep.md`, `phase-01-kb-router-calibration-percentile-bias-and-held-out-validation.md`, `phase-02-kb-descriptor-eager-precompute-at-go-live-and-single-flight-lazy.md`, `phase-03-kb-router-rerank-tiebreak-fail-closed-on-empty-fallback.md`, `phase-04-routing-events-pii-redaction-and-hash-truncation-by-default.md`, `phase-05-full-suite-regression-kb-routing-attack-rerun-verification.md`.

**Decision deltas checked:** 4 (atomic-helper origin, KB redact default, BG primitive, frontend scope).

**Reconciled stale references:**
- "local atomic-write helper" / "Phase 02 Step 1.5 helper" → `core/_atomic_io._write_text_atomic` from Phase 00 across Phase 01 Step 9, Phase 02 Step 1.5 + Architecture, Phase 02 Modify list, Phase 02 Risks.
- "background task" / "BackgroundTasks or asyncio.create_task" → `state.kb_descriptor_executor.submit(...)` across Phase 02 Key Insights, Architecture diagram, Step 1, Modify list, Todo, Risk Assessment.
- Test counts: Phase 01 (6) + Phase 02 (11) + Phase 03 (12) + Phase 04 (11) + Phase 00 (2) = 42 new; +37 over Sprint-3 baseline (Phase 05 attack tests are subset of phase tests). Overview success criteria + Phase 05 Requirements/Todo aligned.
- Phase order `1→2→3→4`, `5 (after 1-4)` → `0→1→2→3→4`, `5 (after 0-4)`.
- Phase 04 frontend scope: Step 13 added; `static/analytics.html` upgraded from grep mention to explicit Modify item; Phase 05 Step 9 smoke renamed and extended.

**Outstanding contradictions:** 0.

**Recommendation:** proceed to implementation. Run `/clear`, then `/ck:cook {plan_dir}/plan.md`.
