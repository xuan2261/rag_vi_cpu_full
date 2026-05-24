# Phase 04 — KBRouter Embedding-Hash Drift Detection + Chitchat Centroid Rebuild

**Created:** 2026-05-21
**Status:** pending
**Priority:** Critical (production blocker)
**Closes:** Critical-12 (KBRouter built without `current_embedding_model_hash`), Critical-13 (`ChitChatGate` centroid frozen at init)
**TDD:** Yes

**Red Team note (accepted):** Original draft had three scope problems:
1. Step 13 proposed switching the descriptor hash from `md5(config.json)` / `md5(file)` to `sha256(weight_file)`. Verified at `core/kb_descriptor.py:66-91` — current hash is **already content-based** (md5 over `config.json` for ST dirs, md5 over GGUF file for single-file models). Switching algorithm would invalidate **every existing descriptor**; combined with Step 6 fail-closed, every `/ask?kb=auto` would return `DISAMBIGUATE` on first deploy → service-down regression. **Step 13 cut.** Hash format change + descriptor migration is a separate Sprint-3 effort with explicit migration script.
2. New module `core/kb_routing_lifecycle.py` for one ~12-LOC function — module overhead for nothing. Folded into `routes/state.py` next to existing `set_kb_router`.
3. In-flight `/ask` requests holding `state.kb_router=R1` while the swap reassigns to `R2` is dismissed as "GIL-safe single ref reassign" — true for the swap, false for the consequence. Made explicit trade-off below.

## Context Links

- Overview: `sprint1-critical-fixes-production-blocking-tdd-overview.md`
- Defective wire-up: `routes/state.py:451-459` — builds `KBRouter(emb_loader(None), kb_manager)` without hash
- Hash plumbing exists: `core/kb_descriptor.py:66-91` — `compute_embedding_model_hash` uses md5 of `config.json` for directories (sentence-transformer layout), md5 of file for GGUF single-file models, falls back to `name+mtime` only for malformed inputs (which should never occur for live models)
- Drift logic exists: `core/kb_router.py` (`_is_stale_hash` returns False when None — silently disables)
- Chitchat centroid: `core/chitchat_gate.py:83-98` (`_build_centroid` runs once at `__init__`)
- Model swap touches: `core/model_initializer.py::load_emb`, `routes/models.py` `/models/change` endpoint

## Overview

Two coupled defects in the new kb-routing subsystem (3,125 LOC added Phase 1-10):

1. **`KBRouter` is built at startup without an embedding model hash.** `_is_stale_hash()` returns False when current hash is None → drift detection silently disabled. After admin swaps embedding model: query embedding is from new model, KB descriptor vectors are from old model → cosine scores are meaningless → `RoutingMode.SILENT` confidently picks the wrong KB. User sees off-topic answers, no warning.
2. **`ChitChatGate._build_centroid` runs once in `__init__`.** After embedding-model swap, centroid retains stale vectors with possibly mismatched dim → cosine raises (silently caught) or returns garbage → real questions classified as chitchat or vice versa.

Plus: `routes/state.py:458` swallows exceptions with `except Exception: pass` — hides build failures.

**Cut from this phase (deferred to Sprint 3):**
- Hash algorithm change (md5 → sha256 over weight files). Current md5(config.json) for ST dirs is content-based and identifies the model identity adequately. A weights-only fine-tune in place would not change `config.json` and would slip the check, but that's a Sprint-3 hardening with a planned descriptor-migration script — not a Sprint-1 critical-fix. Risk row tracks the gap.

## Key Insights

- `git log -S "current_embedding_model_hash"` shows ONE commit (Phase 4 added the param) but the wire-up at `routes/state.py:455` was never updated. This is a wire-up gap, not a deliberate design decision.
- Both defects have the SAME trigger: embedding-model swap. Solution: a single `rebuild_kb_routing_components()` function in `routes/state.py` (next to existing `set_kb_router`) called from the swap path.
- Hash computation is idempotent and cheap — safe to call eagerly at startup AND on every swap.
- Drift detection should fail CLOSED (refuse to route, force `DISAMBIGUATE`) not fail OPEN (route silently with stale data).
- Current hash format (`md5(config.json)` / `md5(file)`) is preserved — DO NOT change in Sprint 1. Switching algorithm would invalidate every existing descriptor and combine with fail-closed routing to produce a service-down DISAMBIGUATE storm on first deploy.

## Requirements

### Functional
- `KBRouter` at startup is built with `current_embedding_model_hash` matching the loaded embedding model (computed via existing `compute_embedding_model_hash`)
- After `/models/change` (embedding model swap), `KBRouter` and `ChitChatGate` are rebuilt with new hash and new centroid
- Stale-hash KB descriptors are filtered out of routing pool (`_is_stale_hash` works)
- When all candidates filtered as stale → routing returns `DISAMBIGUATE` mode (fail closed)
- `ChitChatGate.is_chitchat` does not raise on dim-mismatch; returns False (defensive)
- `routes/state.py` build path logs errors (no silent `except: pass`)
- In-flight `/ask` requests at the moment of swap continue serving with the OLD router (atomic ref reassign) — see Risk Assessment for the trade-off accepted

### Non-functional
- Rebuild on swap completes within 2s (hash compute + dict swap)
- Hash computation algorithm **unchanged** in Sprint 1 (keep md5 over `config.json`/file as-is)
- Backward compat: existing tests in `tests/test_kb_router*.py` still pass

## Architecture

```
Startup (index_and_run.py → app_factory → state.py)
    │
    ├─ load embedding model → current_emb_path
    ├─ hash = compute_embedding_model_hash(current_emb_path)   [existing fn, unchanged]
    └─ build KBRouter(emb_loader, kb_manager, current_embedding_model_hash=hash)
        and ChitChatGate(emb_loader, ..., embedding_hash=hash)

Embedding model swap (POST /models/change)
    │
    ├─ load_emb(new_path)               [phase-03 fixed: previous/restore]
    ├─ new_hash = compute_embedding_model_hash(new_path)
    └─ rebuild_kb_routing_components(state, new_hash)   [in routes/state.py — NOT a new module]
        ├─ state.kb_router = KBRouter(...new emb..., new_hash)   ← single ref reassign (GIL-atomic)
        └─ state.chitchat_gate.rebuild_centroid(new emb model)

Query path (no change to API)
    │
    KBRouter.route_kb(query_emb)
        ├─ filter candidates: drop where descriptor.embedding_hash != self.current_hash
        ├─ if pool empty: return DISAMBIGUATE
        └─ else: existing scoring path

In-flight request at moment of swap:
    Request handler captured `state.kb_router=R1` before reassignment.
    R1 holds OLD emb model + OLD hash.
    R1's call to route_kb completes against OLD descriptors (consistent set).
    Result: brief tail of swap-window requests answer correctly against OLD model;
    new requests use R2 with NEW hash.
    No request crosses the boundary — atomic ref reassign + per-request ref capture.
```

## Related Code Files

**Modify:**
- `routes/state.py:451-459` (pass hash; remove `except Exception: pass`; add `rebuild_kb_routing_components` function next to existing `set_kb_router`)
- `core/chitchat_gate.py:83-98` (add `rebuild_centroid()` method)
- `routes/models.py` `/models/change` POST handler (call `rebuild_kb_routing_components` after successful embedding swap)
- `core/kb_router.py` (verify fail-closed when all candidates stale; tighten if needed)

**Cut from this phase:**
- ~~`core/kb_routing_lifecycle.py` (NEW)~~ — fold the ~12-LOC `rebuild_kb_routing_components` function into `routes/state.py` next to `set_kb_router` where state mutation already lives. No new module for one function.
- ~~Hash format change to SHA256 over weight files~~ — Sprint 3 with explicit migration; current md5(config.json) is content-based and adequate identity for ST/GGUF models in Sprint 1.

**Tests (NEW):**
- `tests/test_kb_router_built_with_embedding_hash_at_startup.py`
- `tests/test_kb_router_drift_detection_filters_stale_descriptors.py`
- `tests/test_kb_router_fail_closed_when_all_candidates_stale.py`
- `tests/test_chitchat_gate_rebuild_centroid_after_model_swap.py`
- `tests/test_models_change_endpoint_rebuilds_kb_routing.py`
- `tests/test_state_kb_router_build_logs_errors_not_silent.py`

**Read for context:**
- `tests/test_kb_router.py`, `tests/test_kb_router_integration.py` (existing patterns)
- `core/kb_descriptor.py:66-91` (verify hash format unchanged; do NOT modify)

## Implementation Steps (TDD)

### Step 1 — Failing test: KBRouter built with hash at startup
1. Write `tests/test_kb_router_built_with_embedding_hash_at_startup.py::test_router_has_non_none_hash_after_init`
   - Initialize `AppState` via `init_app_state(...)` with a real embedding loader
   - Assert `state.kb_router.current_embedding_model_hash is not None`
   - Assert hash matches `DescriptorBuilder.compute_embedding_model_hash(state.current_emb_path)`
2. Run → MUST fail (current code passes None)

### Step 2 — Wire hash into startup build
1. In `routes/state.py:451-459`:
```python
if emb_loader and kb_manager and state.kb_router is None:
    try:
        from core.kb_router import KBRouter, set_kb_router
        from core.kb_descriptor import DescriptorBuilder
        emb_path = state.current_emb_path
        emb_hash = DescriptorBuilder.compute_embedding_model_hash(emb_path)
        built = KBRouter(
            emb_loader(None),
            kb_manager,
            current_embedding_model_hash=emb_hash,
        )
        state.set_kb_router(built)
        set_kb_router(built)
    except Exception as e:
        rag_logger.error("STATE", f"KBRouter build failed: {e}", exc_info=True)
        # do NOT swallow silently — but also do NOT crash startup
        # router stays None; routing endpoints fall back to DISAMBIGUATE
```
2. Run test → MUST pass

### Step 3 — Failing test: drift detection filters stale descriptors
1. Write `tests/test_kb_router_drift_detection_filters_stale_descriptors.py::test_route_kb_drops_descriptors_with_old_hash`
   - Build `KBRouter(emb_model, mgr, current_embedding_model_hash="HASH_NEW")`
   - Mgr returns 3 KBs: 2 with `embedding_hash="HASH_NEW"`, 1 with `"HASH_OLD"`
   - `route_kb(query)` → only the 2 fresh KBs are scored; `RoutingDecision.candidates` excludes stale
2. Add `test_route_kb_logs_filtered_count_for_observability`
3. Run → may already pass if `_is_stale_hash` works when hash is non-None — verify

### Step 4 — Verify and tighten `_is_stale_hash`
1. Read `core/kb_router.py::_is_stale_hash`. Confirm:
   - Returns True when `descriptor.embedding_hash != self.current_embedding_model_hash`
   - Returns False otherwise
2. If hash is None on either side → currently False. Tighten: if `self.current_embedding_model_hash is None`, log warning ONCE and treat all as stale.
3. Run tests → MUST pass

### Step 5 — Failing test: fail-closed when all stale
1. Write `tests/test_kb_router_fail_closed_when_all_candidates_stale.py::test_returns_disambiguate_when_pool_empty_after_drift_filter`
   - Mgr has 3 KBs, all with `HASH_OLD`; router has `HASH_NEW`
   - `route_kb(query)` returns `RoutingDecision(mode=DISAMBIGUATE, kb_name=None)` with reason "all_candidates_stale"
2. Run → likely fails (current code raises `NoLiveKBCandidates`, but caller behavior may be fail-open)

### Step 6 — Wire fail-closed
1. In `KBRouter.route_kb`, when filtered pool is empty AND original pool was non-empty:
   - Return `RoutingDecision(mode=RoutingMode.DISAMBIGUATE, kb_name=None, confidence=0.0, top1_sim=0.0, ...)` with `reason="embedding_drift_all_candidates_stale"`
   - Do NOT raise (caller already handles DISAMBIGUATE)
2. Run test → MUST pass

### Step 7 — Failing test: ChitChatGate rebuild after swap
1. Write `tests/test_chitchat_gate_rebuild_centroid_after_model_swap.py`:
   - `test_centroid_is_rebuilt_when_embedding_model_dim_changes`:
     - Build `gate1` with embedding model A (dim=384)
     - Call `gate1.rebuild_centroid(emb_model_b_dim_768)`
     - Assert `gate1.centroid.shape[-1] == 768`
   - `test_is_chitchat_does_not_raise_on_stale_centroid_dim_mismatch`:
     - Build gate, then bypass rebuild, feed query embedding of different dim
     - `gate.is_chitchat(query_emb)` returns False (defensive), no exception
2. Run → MUST fail

### Step 8 — Implement `rebuild_centroid` and dim-mismatch guard
1. In `core/chitchat_gate.py`, extract `_build_centroid` body into `def rebuild_centroid(self, embedding_model)`
2. `__init__` calls `self.rebuild_centroid(embedding_model)`
3. In `_centroid_distance` (or wherever cosine is computed), guard:
```python
if query_emb.shape[-1] != self.centroid.shape[-1]:
    rag_logger.warning("CHITCHAT", "embedding dim mismatch — gate disabled until rebuild")
    return float("inf")  # treat as not-chitchat
```
4. Run tests → MUST pass

### Step 9 — Failing test: `/models/change` rebuilds KB routing
1. Write `tests/test_models_change_endpoint_rebuilds_kb_routing.py`:
   - `test_swap_embedding_model_rebuilds_kb_router_with_new_hash`
     - Pre-build state with hash H1
     - Mock embedding swap path
     - POST `/models/change` (with admin token) for embedding model
     - Assert `state.kb_router.current_embedding_model_hash != H1`
     - Assert `state.chitchat_gate.centroid` rebuilt (mock check)
2. Run → MUST fail

### Step 10 — Implement `rebuild_kb_routing_components` in `routes/state.py`
1. Add to `routes/state.py` (next to existing `set_kb_router`, NOT a new module):
```python
def rebuild_kb_routing_components(state: AppState, new_emb_path: str) -> None:
    """Idempotent rebuild after embedding-model swap. Lives next to set_kb_router."""
    from core.kb_descriptor import DescriptorBuilder
    from core.kb_router import KBRouter, set_kb_router
    new_hash = DescriptorBuilder.compute_embedding_model_hash(new_emb_path)
    new_emb = state.get_emb()  # already swapped
    new_router = KBRouter(new_emb, state.kb_manager, current_embedding_model_hash=new_hash)
    state.set_kb_router(new_router)
    set_kb_router(new_router)
    if state.chitchat_gate is not None:
        state.chitchat_gate.rebuild_centroid(new_emb)
```
2. Call from `routes/models.py` after successful embedding swap (find the `/models/change` POST handler)
3. Run tests → MUST pass

**Red Team note (accepted):** Original draft created `core/kb_routing_lifecycle.py` for this single 12-LOC function. Module overhead for one function is YAGNI — folded into `routes/state.py` where state mutation already lives.

### Step 11 — Failing test: state build logs errors (not silent)
1. Write `tests/test_state_kb_router_build_logs_errors_not_silent.py::test_kb_router_build_failure_logged_with_traceback`
   - Patch `KBRouter.__init__` to raise
   - Init state → no crash, but `rag_logger.error` was called with `exc_info=True`
2. Run → MUST fail (current `except: pass`)

### Step 12 — Replace silent except
1. Already in Step 2 — verify the `except` block calls `rag_logger.error(..., exc_info=True)`
2. Run test → MUST pass

### Step 13 — (CUT — see Red Team note at top of phase)

Original draft proposed switching `compute_embedding_model_hash` from md5(config.json)/md5(file) to chunked SHA256 over weight files. **Cut.** Reasons:

- `core/kb_descriptor.py:66-91` already content-hashes via md5; the `name+mtime` fallback fires only for malformed inputs.
- Switching algorithm invalidates **every** existing descriptor → combined with Step 6 fail-closed routing, every `/ask?kb=auto` returns DISAMBIGUATE on first deploy → service-down regression.
- Hash format change requires a coordinated descriptor migration script that is out of Sprint-1 scope.

Sprint 3 will: (a) introduce a versioned hash format (`md5:abc...` vs `sha256:abc...`), (b) add a one-shot migration that recomputes every descriptor's hash, (c) accept either format during the transition window, (d) flip the algorithm.

For Sprint 1, the only descriptor-hash gap acknowledged is: an in-place weights-only fine-tune that does not modify `config.json` would slip the drift check. Tracked as Risk Assessment row "in-place weight-only fine-tune evades hash". Operators are notified that fine-tuning a model in place without bumping `config.json` (e.g., changing `_name_or_path`) is unsupported until Sprint 3 lands.

## Todo List

- [ ] Test `test_router_has_non_none_hash_after_init` written, failing
- [ ] `routes/state.py` passes hash + logs errors (no `except: pass`)
- [ ] Hash test passes
- [ ] Drift filter tests written + pass (Steps 3-4)
- [ ] Fail-closed test + impl (Steps 5-6)
- [ ] ChitChatGate rebuild + dim-guard tests + impl (Steps 7-8)
- [ ] `/models/change` rebuild test (Step 9)
- [ ] `rebuild_kb_routing_components` added to `routes/state.py` (NOT a new module) (Step 10)
- [ ] State build error logging test + impl (Steps 11-12)
- [ ] ~~Step 13 hash digest fix~~ — CUT, deferred to Sprint 3 with descriptor migration
- [ ] Full pytest pass — `test_kb_router*.py` all green

## Success Criteria

- ≥9 new tests across 6+ files (was ≥10 before Step 13 cut)
- Hand-run: swap embedding model via `/models/change` → next `/ask?kb=auto` queries route correctly using new model (verify by logging routing decisions before/after)
- Hand-run: poison a KB descriptor with old hash → that KB does NOT appear in routing for new-model queries (returns DISAMBIGUATE)
- Hand-run: corrupt centroid (delete weight file mid-run, swap to new model) → service does not crash; ChitChatGate falls back gracefully

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| In-place weights-only fine-tune evades drift check | Low | Medium | Sprint 3 introduces versioned hash format + sha256 migration; until then, document as unsupported workflow for operators |
| Hash compute slow on large config.json (extreme edge case) | Low | Low | md5 of typical ST `config.json` (~1KB) is sub-millisecond |
| In-flight `/ask` request holds `kb_router=R1` while swap reassigns to R2 | Medium | Low | **Trade-off accepted:** atomic ref reassign means in-flight requests complete against R1's old emb model + old hash (consistent set, correct answer for that user). New requests use R2. No request crosses the boundary. Alternative (quiesce on slot drain) adds latency to swap; alternative (generation-counter retry) adds complexity. Sprint 1 accepts brief consistency window. |
| All KBs flagged stale at first run after upgrade | Low | High | Hash format unchanged in Sprint 1 → existing descriptors remain valid. Step 13 cut precisely to avoid this. |
| `compute_embedding_model_hash` falls back to `name+mtime` on malformed model | Low | Medium | Falls back only if both file-hash + config.json-hash paths fail; raises in Sprint 3 cleanup. For Sprint 1, log warning when fallback fires so operators see it. |
| Logging full embedding path leaks info | Low | Low | Log `Path.name`, not full path |

## Security Considerations

- Drift detection is now fail-closed: stale descriptors → `DISAMBIGUATE`, never silently route to wrong KB. This is a security improvement (prevents answer-poisoning by stale KB after model swap).
- Removing `except Exception: pass` reveals init errors to logs (where admins look) but not to HTTP responses (Phase 05 covers HTTP info disclosure for the semantic_router sink only; broader sweep deferred to Sprint 3).
- Rebuild-on-swap path is admin-gated (already at `/models/change`); no new attack surface.
- Hash algorithm preserved at md5; cryptographic strength is not the threat model here (drift detection is integrity-of-pairing, not collision-resistance against attacker control).

## Next Steps

- Phase 05 runs in parallel
- Phase 06 verification: model-swap end-to-end with KB-routing observability
