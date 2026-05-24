# Sprint 4 Phase 03 — KB-Router Rerank Tiebreak: Fail-Closed on Empty Fallback

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (silent misroute)
**Closes:** E-M-6
**TDD:** Yes

## Context Links

- Defect: `core/kb_router_tiebreak.py:168-171` — `if rerank_fn is None or not merged: return kb_names[0]` — silently routes to alphabetical/first KB when reranker missing or merged is empty. Mode was RERANK_TIEBREAK (low margin) — caller already said "I don't trust top1"; falling back to top1 defeats the mode
- Defect (deeper frame): `core/kb_router_tiebreak.py:114, 122-127` — `pick_rerank_winner` itself has `fallback = kb_order[0]`, so even when `resolve_tiebreak` returns winner, the winner can SILENTLY be `kb_order[0]` ([[F-AD-5]])
- Real call site: `core/kb_resolver.py:174-178` — `winner = _maybe_tiebreak(...); kb_name = winner or kb_name` — silently falls back to embedding top1 when winner is None. There is no `routes/ask_routing.py` ([[F-AD-4]]).

## Overview

`RoutingMode.RERANK_TIEBREAK` is set when `delta_low < margin <= delta_low` (very close scores). The contract: cross-KB rerank breaks the tie. If the reranker is missing or returns nothing, the current code silently picks `kb_names[0]` — which is the alphabetical-first candidate, NOT necessarily even the embedding top1.

Two failure modes:

1. **Misconfig:** reranker not loaded → tiebreak mode happens but is a no-op → user gets random-ish KB
2. **Cross-KB no-overlap:** every per-KB search returns 0 results → `merged` empty → same fallback

Fix: explicitly switch to DISAMBIGUATE mode when tiebreak can't produce a winner. UX already handles disambiguate (asks user); just route through the right path.

## Key Insights

- Push fail-closed contract DOWN to `pick_rerank_winner`, not just `resolve_tiebreak` — otherwise alphabetical-first leaks at the deeper frame ([[F-AD-5]])
- `resolve_tiebreak(...)` and `pick_rerank_winner(...)` both return `Optional[str]`; `None` = "fall through to disambiguate"
- Real caller is `core/kb_resolver.py:_maybe_tiebreak` (lines 105-116) and `resolve_kb` (lines 174-178). Plan original guess `routes/ask_routing.py` does NOT exist ([[F-AD-4]])
- Distinguish "reranker absent" (config issue, log WARNING) from "merged empty" (data issue, log INFO)
- Mode-downgrade signal MUST be carried through the `RoutingDecision` / `AutoRoutingOutcome` so `routes/ask_routing.py:71` can pass it into `record_routing_decided` — adding the parameter without threading the field is a dead path ([[F-FMA-03]])
- Tiebreak failure log MUST include candidate KB names (`kb_names`) so oncall can scope blast radius without query replay
- Add structured log event `tiebreak_failed` with reason

## Requirements

### Functional
- `pick_rerank_winner(...)` returns `Optional[str]`: `None` when ranked is empty, when `top_score is None`, or when `_kb_of(...)` cannot identify the source KB. Internal `fallback = kb_order[0]` is **removed** ([[F-AD-5]]).
- `resolve_tiebreak(...)` returns `Optional[str]`
  - `None` when: reranker is None OR merged is empty OR rerank raised OR `pick_rerank_winner` returned None
  - `str` when winner determined
- `_log_tiebreak_failed(reason, kb_names, error=None)` always includes `kb_names=[...]` in the structured log payload (KB names are admin config, not user PII — safe to log raw)
- `core/kb_resolver.py:_maybe_tiebreak` returns a typed sentinel `_DOWNGRADE_TO_DISAMBIGUATE` (or sets a flag on the returned object) that `resolve_kb` interprets as "force DISAMBIGUATE", separate from the existing "no tiebreak attempted" branch ([[F-AD-4]])
- `core/kb_resolver.resolve_kb` (lines 174-178) handles the sentinel: sets `decision.mode = "disambiguate"`, `decision.kb_name = None`, preserves `top3_candidates` for the UI picker
- Add `mode_downgrade: bool = False` to `RoutingDecision` (or to `AutoRoutingOutcome.routing_metadata`); set True when the disambiguate downgrade fires; `routes/ask_routing.py:71` reads the flag and passes it through to `record_routing_decided(..., mode_downgrade=...)` ([[F-FMA-03]])
- Routing event recorder gets a `mode_downgrade` parameter

### Non-functional
- No new latency (failure path was already failing silently)
- No new dependencies

## Architecture

```
BEFORE
─────
def pick_rerank_winner(..., kb_order) -> str:
    fallback = kb_order[0] if kb_order else None
    if not passages: return fallback
    ...
    return winner or fallback   # <-- silent kb_order[0]

def resolve_tiebreak(..., rerank_fn) -> str:
    ...
    if rerank_fn is None or not merged:
        return kb_names[0]
    winner = pick_rerank_winner(...)
    return winner or kb_names[0]

# core/kb_resolver.py:174-178
if mode == "rerank_tiebreak":
    winner = _maybe_tiebreak(...)
    kb_name = winner or kb_name   # <-- silent fallback to embedding top-1

AFTER
─────
def pick_rerank_winner(...) -> Optional[str]:
    if not passages:
        return None
    try:
        ranked = rerank_fn(query, passages, len(passages)) or []
    except Exception:
        return None
    if not ranked:
        return None
    top_score = ranked[0].get("rerank_score")
    if top_score is None:
        return None  # ranked but unscored is not a valid winner
    tied = [p for p in ranked if p.get("rerank_score") == top_score]
    winner = (tied[0] if len(tied) == 1
              else max(tied, key=lambda p: p.get("score", 0.0)))
    return _kb_of(winner)  # may still be None if untaggable

def resolve_tiebreak(...) -> Optional[str]:
    ...
    if rerank_fn is None:
        log_tiebreak_failed("no_reranker", kb_names)
        return None
    if not merged:
        log_tiebreak_failed("empty_merged", kb_names)
        return None
    try:
        winner = pick_rerank_winner(query, merged, rerank_fn, kb_names)
    except Exception as exc:
        log_tiebreak_failed("rerank_exception", kb_names, error=type(exc).__name__)
        return None
    if winner is None:
        log_tiebreak_failed("rerank_no_winner", kb_names)
    return winner

# core/kb_resolver.py: _maybe_tiebreak + resolve_kb
_DOWNGRADE_TO_DISAMBIGUATE = object()   # sentinel — distinct from None

def _maybe_tiebreak(...):
    try:
        winner = kb_router.resolve_tiebreak(...)
    except Exception as exc:
        log_tiebreak_failed("resolver_exception", kb_names, error=type(exc).__name__)
        return _DOWNGRADE_TO_DISAMBIGUATE
    if winner is None:
        return _DOWNGRADE_TO_DISAMBIGUATE
    return winner

def resolve_kb(...):
    if mode == "rerank_tiebreak":
        outcome = _maybe_tiebreak(...)
        if outcome is _DOWNGRADE_TO_DISAMBIGUATE:
            decision.mode = "disambiguate"
            decision.kb_name = None
            decision.mode_downgrade = True
            # top3_candidates already populated; UI picker uses them
        else:
            decision.kb_name = outcome
            decision.mode = "silent"  # or BADGE; tiebreak resolved

# routes/ask_routing.py:71 — caller threads the flag
record_routing_decided(
    ...,
    mode_downgrade=decision.mode_downgrade,
)
```

## Related Code Files

**Modify:**
- `core/kb_router_tiebreak.py:107-134` (`pick_rerank_winner`) — drop the `fallback = kb_order[0]` pattern; return `Optional[str]`; ranked-empty / `top_score is None` paths return None ([[F-AD-5]])
- `core/kb_router_tiebreak.py:145-171` (`resolve_tiebreak`) — return Optional[str], add structured logging with `kb_names`
- `core/kb_router.py:226-237` — `KBRouter.resolve_tiebreak` delegate signature returns `Optional[str]`
- `core/kb_router.py:39-52` — `RoutingDecision` dataclass adds `mode_downgrade: bool = False`
- `core/kb_resolver.py:105-116` (`_maybe_tiebreak`) — return `_DOWNGRADE_TO_DISAMBIGUATE` sentinel, distinct from `None` (existing "no tiebreak attempted")
- `core/kb_resolver.py:174-178` (`resolve_kb`) — handle sentinel: set `decision.mode = "disambiguate"`, `decision.kb_name = None`, `decision.mode_downgrade = True`
- `routes/ask_routing.py:60-81` — pass `mode_downgrade=decision.mode_downgrade` into `record_routing_decided`
- `core/routing_events.py:31-51` — `record_routing_decided` accepts `mode_downgrade: bool = False` kwarg

**Tests (NEW):**
- `tests/test_kb_router_tiebreak_returns_none_when_reranker_missing.py`
- `tests/test_kb_router_tiebreak_returns_none_when_merged_empty.py`
- `tests/test_kb_router_tiebreak_returns_none_when_rerank_raises.py`
- `tests/test_kb_router_tiebreak_returns_none_when_pick_rerank_winner_returns_none.py`
- `tests/test_pick_rerank_winner_returns_none_on_unscored_ranked_output.py`  ([[F-AD-5]])
- `tests/test_pick_rerank_winner_no_kb_order_fallback.py`  ([[F-AD-5]])
- `tests/test_kb_resolver_downgrades_to_disambiguate_when_tiebreak_returns_none.py`
- `tests/test_kb_resolver_distinguishes_no_tiebreak_attempted_from_downgrade.py`
- `tests/test_routing_decision_carries_mode_downgrade_flag.py`  ([[F-FMA-03]])
- `tests/test_ask_routing_records_mode_downgrade_when_disambiguate.py`  ([[F-FMA-03]])
- `tests/test_kb_router_tiebreak_logs_structured_failure_reason_with_kb_names.py`
- `tests/test_kb_router_tiebreak_returns_winner_on_happy_path.py` (regression — uses distinct rerank_score per passage so winner is unambiguously the rerank pick, not kb_order[0])

## Implementation Steps (TDD)

### Step 1 — Failing test: None on missing reranker
1. `test_resolve_tiebreak_returns_none_when_reranker_missing`:
   - Two-KB candidates; `rerank_fn=None`; mock search_fn returns docs
   - Assert: returns `None` (current returns `kb_names[0]`)
2. Run → MUST fail

### Step 2 — Failing test: None on empty merged
1. `test_resolve_tiebreak_returns_none_when_merged_empty`:
   - search_fn returns [] for both KBs; reranker present
   - Assert returns `None`
2. Run → MUST fail

### Step 3 — Failing test: None on rerank exception
1. `test_resolve_tiebreak_returns_none_when_rerank_raises`:
   - search_fn returns docs; rerank_fn raises RuntimeError
   - Assert returns `None`; no exception propagated
2. Run → MUST fail

### Step 3.5 — Failing tests: pick_rerank_winner has no kb_order fallback ([[F-AD-5]])
1. `test_pick_rerank_winner_returns_none_on_unscored_ranked_output`:
   - rerank_fn returns ranked passages with `rerank_score=None`
   - Assert pick_rerank_winner returns None (currently returns `_kb_of(ranked[0]) or fallback`)
2. `test_pick_rerank_winner_no_kb_order_fallback`:
   - rerank_fn returns []; pass kb_order=["a","b"]
   - Assert returns None (currently returns "a")
3. Run → MUST fail

### Step 4 — Implement Optional return + remove kb_order fallback
1. Update `pick_rerank_winner` per architecture diagram: drop `fallback`, return None on empty/scoreless paths
2. Update `resolve_tiebreak` per architecture diagram
3. Add `from typing import Optional`
4. Run Steps 1-3.5 tests → MUST pass

### Step 5 — Failing test: kb_resolver downgrade
1. `test_kb_resolver_downgrades_to_disambiguate_when_tiebreak_returns_none`:
   - Build resolver state with mode="rerank_tiebreak", patch `kb_router.resolve_tiebreak` to return None
   - Call `resolve_kb(...)` → assert returned `ResolverDecision.mode == "disambiguate"`, `kb_name is None`, `mode_downgrade is True`, `top3_candidates` preserved
2. `test_kb_resolver_distinguishes_no_tiebreak_attempted_from_downgrade`:
   - Mode != "rerank_tiebreak"; `_maybe_tiebreak` is never called → resulting decision keeps original mode and `mode_downgrade=False`
3. Run → MUST fail

### Step 6 — Implement kb_resolver downgrade ([[F-AD-4]])
1. Modify `core/kb_resolver.py:_maybe_tiebreak`: return `_DOWNGRADE_TO_DISAMBIGUATE` sentinel on None / exception (distinct from existing None semantic)
2. Modify `core/kb_resolver.py:resolve_kb` (lines 174-178): on sentinel → `decision.mode = "disambiguate"`, `kb_name = None`, `mode_downgrade = True`
3. Add `mode_downgrade: bool = False` to `ResolverDecision` (or `RoutingDecision` per dataclass location)
4. Run → MUST pass

### Step 7 — Failing test: structured log includes kb_names
1. `test_tiebreak_failure_logs_structured_reason_with_kb_names`:
   - Capture logger; trigger no-reranker path with `kb_names=["alpha","beta"]`
   - Assert log payload contains `reason=no_reranker`, `kb_count=2`, AND `kb_names=["alpha","beta"]`
2. Run → MUST fail

### Step 8 — Add structured log helper
1. New `_log_tiebreak_failed(reason, kb_names, error=None)` using `rag_logger.warning`
2. Call from each None branch with explicit `kb_names` payload
3. Run → MUST pass

### Step 9 — Happy-path regression test (distinguishes rerank-winner from any silent fallback)
1. `test_resolve_tiebreak_returns_winner_on_happy_path`:
   - Two KBs: "alpha", "beta"
   - Mock rerank to return passages with `rerank_score = {alpha: 0.5, beta: 0.9}`
   - Assert returns "beta" (the rerank pick), NOT "alpha" (alphabetical first)
2. Run → MUST pass without further changes

### Step 10 — mode_downgrade plumbed end-to-end
1. `test_routing_decision_carries_mode_downgrade_flag`:
   - Construct decision with mode="disambiguate"; assert `mode_downgrade` field exists
2. `test_ask_routing_records_mode_downgrade_when_disambiguate`:
   - Drive `/ask` with `kb=auto`, low-margin candidates, no reranker
   - Assert recorded routing event has `mode_downgrade=True`
3. Implement: `routes/ask_routing.py:71` reads `decision.mode_downgrade`, passes through to `record_routing_decided(..., mode_downgrade=...)`
4. `core/routing_events.py:31-51` accepts `mode_downgrade: bool = False`
5. Run → MUST pass

## Todo List

- [ ] resolve_tiebreak returns Optional[str]
- [ ] pick_rerank_winner returns Optional[str] (no kb_order fallback)
- [ ] No-reranker path returns None
- [ ] Empty-merged path returns None
- [ ] Rerank-exception path returns None
- [ ] Unscored-ranked path returns None
- [ ] kb_resolver._maybe_tiebreak returns _DOWNGRADE_TO_DISAMBIGUATE sentinel
- [ ] kb_resolver.resolve_kb honors sentinel → mode=disambiguate, kb_name=None
- [ ] mode_downgrade field added to RoutingDecision/ResolverDecision
- [ ] routes/ask_routing.py threads mode_downgrade to record_routing_decided
- [ ] core/routing_events.py accepts mode_downgrade kwarg
- [ ] Structured log on each failure reason includes kb_names
- [ ] All 12 tests pass
- [ ] Existing tiebreak tests pass (and any patching `resolve_tiebreak` in `tests/test_kb_resolver.py:65,248-253` updated to use the sentinel where they assert downgrade behaviour)

## Success Criteria

- 6 new tests pass
- Hand-run: shutdown reranker, send tied-margin query → UI shows DISAMBIGUATE picker (not silent route)
- Routing analytics dashboard shows mode_downgrade rate

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Existing callers depend on `str` return from resolve_tiebreak | Low | Medium | Real production caller is `core/kb_resolver.py:_maybe_tiebreak`; updated in this phase. Tests at `tests/test_kb_resolver.py:65,248-253` patch `resolve_tiebreak` directly — audit and update assertions ([[F-AD-4]]) |
| Existing callers of `pick_rerank_winner` rely on `kb_order[0]` fallback | Medium | Medium | Removed entirely; tests updated to mock distinct rerank_scores so happy-path assertions test the actual pick, not the fallback ([[F-AD-5]]) |
| User-facing disambiguate suddenly more frequent | Medium | Low | Tiebreak failures were silent misroutes; surfacing them is the goal |
| `mode_downgrade` flag added to record_routing_decided but not threaded → analytics rate stuck at zero | Eliminated | — | RoutingDecision/ResolverDecision now carries the field; `routes/ask_routing.py:71` reads and forwards; integration test asserts `mode_downgrade=True` on /ask ([[F-FMA-03]]) |
| Tests with mock reranker break | Medium | Low | Audit existing tiebreak tests; update assertions to match new contract |

## Security Considerations

- No new attack surface; closes a silent-misconfiguration vector
- Failure-mode logging helps operators detect reranker outages

## Next Steps

- Phase 04 PII redaction
