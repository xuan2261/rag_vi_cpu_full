# Sprint 4 Plan — Red-Team Assumption Destroyer Review

**Reviewer:** code-reviewer (hostile lens)
**Plan:** `plans/260521-1800-sprint4-kb-routing-calibration-and-descriptor-precompute-hardening/`
**Date:** 2026-05-21
**Verdict:** 4 Critical assumptions, 3 High, 1 Medium. Phase 02 + Phase 03 both have load-bearing claims that do not survive grep.

---

## F-AD-1 — Phase 02 references a Sprint-1-P2 atomic-write helper that is module-private

- **ID:** F-AD-1
- **Lens:** AssumptionDestroyer
- **Severity:** Critical
- **Phase:** Phase 02 (and Phase 01 step 9)
- **Evidence:**
  - Plan claim: `phase-02-kb-descriptor-eager-precompute-and-single-flight-lazy.md:28` — "Atomic persist: descriptor_vector + hash written together (Sprint 1 Phase 2 atomic write helper)"
  - Plan claim: `phase-02-...md:43` — "Atomic write: tmp + os.replace + fsync via Sprint 1 helper"
  - Plan claim: `phase-01-...calibration...md:145` — "Write report to ... (atomic write per Sprint 1 Phase 2 helper)"
  - Source contradicts: `plans/260521-1530-sprint1-critical-fixes/phase-02-app-config-atomic-write-and-model-path-validation.md:41` — "Atomic write pattern is small (~15 LOC) — keep helpers private inside `core/app_config.py`. No need for a new `core/atomic_write.py` module for this sprint."
  - Source contradicts: same plan line 117 — "~~`core/atomic_write.py` (NEW)~~ — keep helpers private in `core/app_config.py`"
  - Source contradicts: same plan line 341 — "`_write_text_atomic` helper added (private to `core/app_config.py`)"

- **Unverified assumption / failure mode:** Sprint 4 Phase 01 and Phase 02 both call out a "Sprint 1 P2 atomic write helper" as if it were a public utility. Sprint 1 P2 explicitly states the helper is private (leading underscore, in-file). Two Sprint-4 phases either (a) cannot import it without a SOLID-violating reach into `core/app_config._write_text_atomic`, (b) require Sprint-1-P2 to be re-scoped (a scope reversal Sprint 1 already adjudicated), or (c) silently duplicate the ~15 LOC pattern in two more places — exactly the situation Sprint 1 P2's red-team note rejected.

- **Suggested fix:** Either (1) extract `_write_text_atomic` into `core/atomic_write.py` as an explicit Phase-0 task in Sprint 4 (and update Sprint 1 P2 retro), or (2) drop the "via Sprint 1 helper" claim and inline the ~15 LOC in both call sites with a TODO to consolidate later. Pick one and amend both phase docs.

---

## F-AD-2 — Phase 02 references a "Sprint 1 P4 model-swap event" that does not exist

- **ID:** F-AD-2
- **Lens:** AssumptionDestroyer
- **Severity:** Critical
- **Phase:** Phase 02
- **Evidence:**
  - Plan claim: `phase-02-...md:38` — "Background `kb_manager.recompute_stale_descriptors(current_hash)` triggered after model swap (Sprint 1 Phase 4 sets the swap event)"
  - Plan claim: `phase-02-...md:77-80` — "on model_swap_event (Sprint 1 Phase 4): for kb in kb_manager.list_go_live_kbs(): ..."
  - Plan claim: `phase-02-...md:90` — "`routes/state.py` — wire model-swap event to background recompute (uses Sprint 1 P4 hash signal)"
  - Source contradicts: `plans/260521-1530-sprint1-critical-fixes/phase-04-...md:38` — "Solution: a single `rebuild_kb_routing_components()` function in `routes/state.py` ... called from the swap path."
  - Source contradicts: same plan lines 73, 96, 102, 208-211, 259 — Sprint 1 P4 architecture is a **direct function call** from `/models/change` POST handler, NOT a publish/subscribe or event hook. No event API, no listener registry.
  - Source contradicts: grep `event|swap_event|publish|subscribe|model_swap` in Sprint 1 P4 phase plan returns only `tests/test_chitchat_gate_rebuild_centroid_after_model_swap.py` and `_after_model_swap` test name suffixes — no event-API plumbing.

- **Unverified assumption / failure mode:** Phase 02's recompute-on-swap design is wired to an event API the predecessor sprint never builds. Implementer hits the work and either (a) invents an event bus mid-sprint (unscoped scope creep, breaks the "fold into state.py" decision in Sprint 1 P4 line 102), or (b) adds a hard call from `rebuild_kb_routing_components` into `kb_manager.recompute_stale_descriptors` — which means Phase 02 must edit Sprint-1-P4-touched code and the dependency goes from "Sprint 1 finishes first" to "Sprint 4 must coordinate edits inside the same function". Risk row mentions none of this.

- **Suggested fix:** Re-architect Phase 02 to extend `rebuild_kb_routing_components(state, new_emb_path)` (Sprint 1 P4) with a post-rebuild hook call: `state.kb_manager.recompute_stale_descriptors(new_hash)`. Document the cross-sprint coupling as an explicit blocked-by note. Drop "event"/"event signal" wording — the plumbing is a function call.

---

## F-AD-3 — `set_descriptor_vector` signature extension breaks the lazy fallback path

- **ID:** F-AD-3
- **Lens:** AssumptionDestroyer
- **Severity:** High
- **Phase:** Phase 02
- **Evidence:**
  - Plan claim: `phase-02-...md:113` — "Persist atomically via `kb_manager.set_descriptor_vector(name, vec, hash=current_hash)` (extend signature)"
  - Plan claim: `phase-02-...md:56` — architecture diagram shows `kb_manager.set_descriptor_vector(name, vec, hash=current_hash)` as the only persist call.
  - Source contradicts: `core/kb_pkg/descriptor_crud.py:64` — `def set_descriptor_vector(self, kb_name: str, vector: List[float]) -> bool:` (2 positional args, no hash).
  - Source contradicts: `core/kb_router.py:124` — existing caller in lazy fallback: `self.kb_manager.set_descriptor_vector(kb_name, new_vec)` — wrapped in `try: ... except Exception: pass` (line 125-126).

- **Unverified assumption / failure mode:** Plan extends the signature but never specifies whether `hash` is required or optional. If required (positional or required-kwarg), the existing lazy-fallback caller at `kb_router.py:124` silently fails (broad `except`), descriptor never persists, every subsequent `_ensure_descriptor_vector` re-encodes — turning a lazy fallback into a permanent encode storm. If `hash` is optional, descriptors written via the lazy path carry NO hash, and Phase 02's `descriptor_status() → hash_matches_current` always reports False for KBs that ever fell through the lazy path. Either way, the contract is unstated.

- **Suggested fix:** Phase 02 step 2 must explicitly say "`hash: Optional[str] = None`" AND update `core/kb_router.py:124` lazy-fallback caller in the same step to pass `current_embedding_model_hash` so descriptors are never written hashless. Add a test: `test_lazy_fallback_persists_with_current_hash`.

---

## F-AD-4 — Phase 03 caller location is wrong AND the existing caller already swallows the failure mode the plan tries to surface

- **ID:** F-AD-4
- **Lens:** AssumptionDestroyer
- **Severity:** Critical
- **Phase:** Phase 03
- **Evidence:**
  - Plan claim: `phase-03-...md:92` — "`routes/ask_routing.py` (or wherever route resolves before search) — propagate downgrade"
  - Plan claim: `phase-03-...md:135` — "Find call site (likely `routes/ask_routing.py` or new helper in `kb_router.py`)"
  - Source contradicts: `routes/ask_routing.py` does not exist (Glob `routes/ask_routing.py` returns no match).
  - Source contradicts: real caller is `core/kb_resolver.py:105-116` (`_maybe_tiebreak`) invoked at `core/kb_resolver.py:174-178`:
    ```
    if mode == "rerank_tiebreak":
        winner = _maybe_tiebreak(...)
        kb_name = winner or kb_name   # ← line 178
    ```
  - Source contradicts: `core/kb_resolver.py:115-116` — `_maybe_tiebreak` already wraps `kb_router.resolve_tiebreak(...)` in `try: ... except Exception: return None`. Returning None from `resolve_tiebreak` is INDISTINGUISHABLE from the existing exception path.
  - Source contradicts: `core/kb_resolver.py:178` does `kb_name = winner or kb_name` — when `winner is None`, falls back to `routed.kb_name` (the embedding top-1). This is NOT a downgrade to DISAMBIGUATE; it's a silent fallback to the value Phase 03 explicitly says the caller doesn't trust.

- **Unverified assumption / failure mode:** The fix as drafted does not achieve its stated goal. Even after `resolve_tiebreak` correctly returns `Optional[str]` and `None` on failure, the actual call site at `core/kb_resolver.py:174-178` continues to `kb_name = winner or kb_name` → silently routes to embedding top-1 → user sees no DISAMBIGUATE picker → the "silent misroute" defect E-M-6 is NOT closed by Phase 03. Worse: the plan's Step 5 caller-downgrade test passes against a hypothetical caller in a non-existent file, while the production caller in `kb_resolver.py` is unmodified.

- **Suggested fix:** Rewrite Phase 03 to target `core/kb_resolver.py:174-178`. Mutate `ResolverDecision.mode` to `"disambiguate"` (matches `kb_resolver.py:181-189`) when `_maybe_tiebreak` returns None. Add a test that exercises `resolve_kb` end-to-end with `rerank_fn=None` and asserts the returned `ResolverDecision.mode == "disambiguate"` and `kb_name is None`. Remove all references to `routes/ask_routing.py`.

---

## F-AD-5 — Phase 03 happy-path test cannot distinguish "rerank winner" from "pick_rerank_winner internal fallback"

- **ID:** F-AD-5
- **Lens:** AssumptionDestroyer
- **Severity:** High
- **Phase:** Phase 03
- **Evidence:**
  - Plan claim: `phase-03-...md:151-154` — "Two KBs, reranker present, merged populated → returns specific KB name (not None, not fallback)"
  - Source contradicts: `core/kb_router_tiebreak.py:114` — `fallback = kb_order[0] if kb_order else None`
  - Source contradicts: `core/kb_router_tiebreak.py:122-127` — when `ranked` is empty OR `top_score is None`, `pick_rerank_winner` returns `_kb_of(ranked[0]) or fallback` — i.e. silently uses `kb_order[0]` exactly when the rerank signal is absent.
  - Source contradicts: `core/kb_router_tiebreak.py:170-171` — `winner = pick_rerank_winner(...); return winner or kb_names[0]` — under the new contract `resolve_tiebreak` returns `winner` (no outer `or`), but if `pick_rerank_winner` itself fell back to `kb_order[0]`, the caller cannot tell.

- **Unverified assumption / failure mode:** A regression test asserting "returns a specific KB name, not None, not fallback" cannot tell apart (a) reranker actually picked the winner, vs (b) reranker returned ranked[0] with `rerank_score=None`, vs (c) `pick_rerank_winner` internal fallback to `kb_order[0]`. The plan's contract change at the `resolve_tiebreak` level does not propagate into `pick_rerank_winner`'s internal `fallback`. End result: the new contract leaks back to alphabetical-first whenever the rerank model returns scores without a `rerank_score` field — same defect, one frame deeper in the stack.

- **Suggested fix:** Push the fail-closed contract into `pick_rerank_winner` too: change `fallback` to `None`, return `None` when ranked empty / `top_score is None`. Update happy-path test to mock the rerank function to return distinct `rerank_score` per passage, and assert the winner is the KB whose passage has the highest `rerank_score` (not just "non-None and not kb_order[0]"). Add a separate test that asserts None is returned when rerank returns scoreless ranked output.

---

## F-AD-6 — Phase 04 timestamp/epoch dual-format leaves legacy events permanently un-evictable

- **ID:** F-AD-6
- **Lens:** AssumptionDestroyer
- **Severity:** Medium
- **Phase:** Phase 04
- **Evidence:**
  - Plan claim: `phase-04-...md:80-83` — `_evict_stale` reads `_events[0].get("epoch", now) < cutoff` (defaults missing epoch to current time)
  - Plan claim: `phase-04-...md:168-170` — Step 8: "`epoch` field added to every event"
  - Source contradicts: `core/routing_events.py:22-23` — current events store `"timestamp": _now_iso()` (ISO string, NOT float epoch)
  - Source contradicts: `core/routing_events.py:43` — `_push` writes `"timestamp": _now_iso()` only

- **Unverified assumption / failure mode:** Existing in-memory events at module-reload boundary (or after migration if events are persisted somewhere else later) carry only `timestamp` (string), not `epoch`. The `_evict_stale` default `now` means any legacy event will compare `now < cutoff` — never true — so legacy events are **immortal until the deque maxlen=5000 evicts them**. Plan never states this is the intended migration path. Worse: Phase 04 step 12 says "session_id_hash is correlatable across events; do not log unhashed session_id elsewhere" but the immortal legacy events still carry RAW `session_id` and RAW `query` — the very PII leak Phase 04 claims to close.

- **Suggested fix:** On module init or first `_push`, scrub legacy events: replace raw `query`/`session_id` with redacted forms, add synthetic `epoch` from `timestamp` (parse ISO) so eviction works. Or simpler: clear the deque at module-version bump. Document migration explicitly. Add a test: `test_legacy_events_in_buffer_get_redacted_on_module_reload`.

---

## F-AD-7 — 7-day eviction is a no-op at typical write rates given the 5000-cap

- **ID:** F-AD-7
- **Lens:** AssumptionDestroyer
- **Severity:** Medium
- **Phase:** Phase 04
- **Evidence:**
  - Plan claim: `phase-04-...md:28` — "Time-bound: drop events older than 7 days even if deque has space (telemetry-fade)"
  - Plan claim: `phase-04-...md:213` ("Risk Assessment") — "7-day eviction loses data needed for trend analysis"
  - Source: `core/routing_events.py:16-19` — `ROUTING_EVENTS_MAX = 5000`, `deque(maxlen=ROUTING_EVENTS_MAX)`
  - Math: 5000 events / 7 days = ~715 events/day. At >715 routing events/day, `maxlen=5000` evicts before the 7-day window expires. At <715/day, 7-day cutoff dominates.

- **Unverified assumption / failure mode:** The two limits do not compose cleanly. Below ~715 events/day, the 7-day rule trims data the admin may want. Above, the 5000-cap silently retains <7-day data. Plan's "even if deque has space" framing implies the 7-day rule is the dominant constraint — but on a moderately busy install (10 queries/min ≈ 14400/day) the deque cycles every ~8 hours, so the 7-day rule never fires. Eviction-by-age is dead code in production unless someone bumps `ROUTING_EVENTS_MAX`.

- **Suggested fix:** Either (a) raise `ROUTING_EVENTS_MAX` so 7d×expected-rate < cap (e.g. 50_000 for 1000 q/h fleets), or (b) drop the 7-day rule and document "bounded-buffer with maxlen=5000 is the only retention policy", or (c) make `ROUTING_EVENTS_MAX` env-configurable and have the docs prescribe sizing for expected query rate. Pick one; do not ship two policies that mask each other.

---

## F-AD-8 — "≥653 tests" success-criteria number is unsourced; no Sprint 3 baseline cited

- **ID:** F-AD-8
- **Lens:** AssumptionDestroyer
- **Severity:** Medium
- **Phase:** Overview + Phase 05
- **Evidence:**
  - Plan claim: `sprint4-kb-routing-...overview.md:63` — "Full pytest passes (≥653 tests = Sprint 3 + Sprint 4)"
  - Plan claim: `phase-05-...md:20` — "Existing pytest passes (≥653 tests = Sprint 3 + Sprint 4)"
  - Plan claim: `phase-05-...md:60-62` — "Expected ≥653 tests; 0 failures"
  - Source contradicts: current repo has 118 test files (`find tests -name "*.py" | wc -l` = 118). No Sprint-3 completion report cited; no `pytest --collect-only` baseline pinned in any predecessor sprint phase doc that a grep can find.

- **Unverified assumption / failure mode:** The verification gate uses an absolute integer that has no traceable provenance. If pytest collects 651, does the gate fail? If 700, does the gate ignore the surplus and miss a regression? Either the number was guessed, or it was computed against a now-stale Sprint 3 state. Phase 05 step 2 will fail loudly on CI for non-deterministic reasons (e.g. parametric test count drift, conditional skips in the `streaming-render` env-skip patch from `a0f4894`).

- **Suggested fix:** Replace `≥653` with `≥(Sprint-3-baseline-collected-count) + 20`. Capture the Sprint-3 baseline by running `pytest --collect-only -q | tail -1` against the Sprint-3 merge commit and pin that integer in the overview as `_SPRINT3_BASELINE = N`. Phase 05 step 2 then asserts `>= _SPRINT3_BASELINE + 20`.

---

## Summary table

| ID | Severity | Phase | Blocking? |
|----|----------|-------|-----------|
| F-AD-1 | Critical | 01, 02 | Yes — atomic-write helper does not exist as cross-module API |
| F-AD-2 | Critical | 02 | Yes — model-swap event API is fictional; redesign needed |
| F-AD-3 | High | 02 | Yes — silent encode storm if signature is required-arg |
| F-AD-4 | Critical | 03 | Yes — fix as drafted does not close E-M-6 |
| F-AD-5 | High | 03 | Yes — happy-path test cannot detect regression |
| F-AD-6 | Medium | 04 | No — degrades but does not break |
| F-AD-7 | Medium | 04 | No — design redundancy; pick one policy |
| F-AD-8 | Medium | 05 | No — gate flake risk |

## Out of scope for this review (flagged but not findings)

- Phase 02 success criterion "first user route < 100ms" (`phase-02-...md:178`) vs Phase 05 attack 2 "comparable to subsequent routes" (`phase-05-...md:74`) — softer wording in the gate than in the phase doc; minor misalignment, not load-bearing.
- Phase 01 "validation_report" returned by `compute_thresholds` overlaps with existing `generate_report` (`core/kb_router_calibration.py:123`). Two report shapes will coexist; not a defect, but worth a deprecation note.

## Unresolved questions

1. Is Sprint 1 P2 going to be amended to expose `_write_text_atomic` publicly, or does Sprint 4 inline the pattern? (Resolution required before Phase 01 step 9 and Phase 02 step 2 can land.)
2. Does Sprint 1 P4 plan to grow a callback registry in `routes/state.py`, or will Sprint 4 P02 directly extend `rebuild_kb_routing_components`? (Resolution required before Phase 02 step 8.)
3. Is the descriptor `hash` parameter in the new `set_descriptor_vector` signature required or optional? (Resolution required before lazy-fallback semantics are nailed down.)
