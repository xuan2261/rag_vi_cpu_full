---
phase: 07
title: "RAG retrieval quality"
status: complete
priority: P2
effort: 4-5h
dependencies: []
---

# Phase 07 — RAG retrieval quality

Findings: **M1**, **M13**, **M14** (MEDIUM). M1 section **fully rewritten** after red-team flow-trace (original aimed at a dead function).

## Overview
Three retrieval-quality issues:
- **M1 (rewritten):** per-intent fusion `alpha` never reaches the live retrieval path. Verified flow: live `/ask` → `routes/ask_pipeline.py:161` calls `state.hybrid_search(...)` WITHOUT `alpha` → `state.hybrid_search` binds to `core/pipeline_executor.py:120` `hybrid_search`, which ALREADY accepts `alpha=None` → defaults to `_cfg.HYBRID_ALPHA` (`:131-132`) → applies it inline at `:231`. It does NOT call `core/search.py:455 calculate_hybrid_score` (that helper is invoked only by `tests/test_search.py` — DEAD on the retrieval path). ALSO: `_do_retrieval` gets its config from `get_pipeline_config(req.question)` (`ask_pipeline.py:142-143`), and `get_pipeline_config` (`core/query.py:325-338`) returns ONLY `{top_k, max_tokens, use_reranker, complexity}` — there is **no `alpha` key and no per-intent source** in scope. So on the live path the per-intent alpha (legal .7 / tech .8 / def .85) literally does not exist to "thread". Making it work is a small INTEGRATION, not a one-param thread.
- **M13** (`core/kb_router.py:222`): the 1-candidate branch returns `SILENT` with `confidence=top.similarity` and never checks `abs_floor` → a meaningless query still auto-routes confidently.
- **M14** (`core/validation/qa.py:23-33` — verify exact path during impl): canonical questions (CSV) are re-encoded on every request on CPU → wasted compute.

## Requirements
- **M1:** the live `/ask` path applies a per-query `alpha` that actually varies by intent/complexity, demonstrably changing fused retrieval. Concretely: (a) `get_pipeline_config` (`query.py:325-338`) returns an `alpha` key per branch/intent; (b) `_do_retrieval` (`ask_pipeline.py:161`) forwards that `alpha` into `state.hybrid_search(..., alpha=...)`. The existing `pipeline_executor.py:120` already consumes `alpha` — no signature change needed there.
- **M1 (do NOT):** do NOT edit `core/search.py:455 calculate_hybrid_score` for this — it's off the retrieval path; touching it is the "compute-but-never-wire" trap.
- **M13:** the 1-candidate branch applies `abs_floor`: below floor → no confident SILENT route. BUT preserve single-KB usability (see M13 sub-decision below).
- **M14:** canonical-question encodings computed once and cached (keyed on CSV path+mtime), reused across requests.

### M13 sub-decision (red-team F6 — single-KB dead-end) — DECIDED (validate 2026-05-30)
For a deployment with exactly ONE go-live KB, every query has one candidate. **Confirmed handling: when below `abs_floor` AND only one go-live KB exists, still ROUTE to the sole KB** (let downstream "không tìm thấy trong tài liệu" handle off-topic relevance) — do NOT return DISAMBIGUATE and do NOT return a no-candidate result. Preserves the prior answerable behavior for one-KB installs. The test must cover both multi-KB (below floor → not SILENT) and single-KB (below floor → still routes to the sole KB, answerable).

## Architecture
- **M1:** add `alpha` to each return branch of `get_pipeline_config` (`query.py:325-338`) — map complexity/intent to the tuned values (source the per-intent values from `core/semantic_router.py` where they're defined; if the live path only has simple/complex, map those to alpha values and note that true per-intent routing would need semantic_router wired into `_do_retrieval` — call that out, don't fake it). Then in `_do_retrieval` (`ask_pipeline.py:161`), read `pipe_cfg["alpha"]` and pass `alpha=` into `state.hybrid_search`. `pipeline_executor.py:120` already applies it at `:231`.
- **M13:** in `kb_router.py:222`, before returning SILENT for the single candidate, compare `top.similarity` against `self.abs_floor` (the floor used at `:232`); below floor → apply the single-KB-aware handling above.
- **M14:** lazily compute + memoize the canonical-question embedding matrix (module-level cache keyed by CSV path+mtime), reused across requests.

## Related Code Files
**Modify:**
- `core/query.py:325-338` (`get_pipeline_config`) — add an `alpha` key to each returned dict.
- `routes/ask_pipeline.py:142-143,161` (`_do_retrieval`) — read `pipe_cfg["alpha"]`, forward `alpha=` into `state.hybrid_search`.
- `pipelines/base_pipeline.py:57` — secondary path: pass the already-read `alpha` (`:44`) into its `state.hybrid_search` call (for consistency; this is the non-live `pipelines/` path).
- `core/kb_router.py:222` — apply `abs_floor` to the 1-candidate branch with single-KB-aware handling.
- `core/validation/qa.py:23-33` — cache canonical-question encodings (verify exact path during impl).
**Do NOT modify:**
- `core/search.py:455 calculate_hybrid_score` — dead on retrieval path; not the M1 target.
- `core/pipeline_executor.py:120` signature — already accepts `alpha`; only the CALLER needs to pass it.
**Read for context:**
- `core/semantic_router.py` (where per-intent alpha .7/.8/.85 is defined — the value source).
- `core/pipeline_executor.py:120-132,231` (confirms `alpha` already consumed inline).
**Create:**
- `tests/test_intent_alpha_reaches_live_retrieval.py`
- `tests/test_kb_router_single_candidate_floor.py`
- `tests/test_canonical_question_encoding_cached.py`

## Implementation Steps
1. **(TDD first — must FAIL on current code via the LIVE path, not the dead helper):**
   - `test_intent_alpha_reaches_live_retrieval.py::test_pipeline_config_includes_alpha` — `get_pipeline_config(q)` returns a dict WITH an `alpha` key (currently absent → FAILS now).
   - `::test_do_retrieval_forwards_alpha_to_hybrid_search` — patch `state.hybrid_search` to capture kwargs; drive `_do_retrieval`; assert it was called with a non-None `alpha` matching `pipe_cfg["alpha"]` (currently called WITHOUT alpha → FAILS now). This pins the live path, not `calculate_hybrid_score`.
   - `test_kb_router_single_candidate_floor.py::test_below_floor_multi_kb_not_silent` — 1 candidate < `abs_floor`, multi-KB context → decision NOT SILENT.
   - `::test_below_floor_single_kb_still_answerable` — 1 candidate < floor, exactly one go-live KB → NOT a disambiguate dead-end (still routes or returns clear no-candidate).
   - `::test_relevant_single_candidate_still_routes` — 1 candidate ≥ floor → SILENT route (no regression).
   - `test_canonical_question_encoding_cached.py::test_encoder_called_once_across_requests` — patch/count the encoder; two lookups → encoded once.
   Run → M1 + router tests FAIL on current code.
2. Implement: add `alpha` to `get_pipeline_config`; forward in `_do_retrieval`; apply `abs_floor` (single-KB-aware) in `kb_router`; memoize encodings.
3. Run the three files + existing retrieval/router/qa regression tests → green.

## Todo List
- [ ] Write fail-first tests on the LIVE path (alpha forwarded at call site, NOT calculate_hybrid_score)
- [ ] Add alpha key to get_pipeline_config branches (M1a)
- [ ] Forward alpha from _do_retrieval into state.hybrid_search (M1b)
- [ ] Pass alpha on the secondary base_pipeline path (consistency)
- [ ] Apply abs_floor to kb_router 1-candidate branch with single-KB-aware handling (M13 + F6)
- [ ] Cache canonical-question encodings (M14)
- [ ] Green tests + regression
- [ ] (NOT doing: edit calculate_hybrid_score — dead path)

## Success Criteria
- A captured `state.hybrid_search` call on the live `/ask` path receives a per-query `alpha` (fail-first test now red, green after); `get_pipeline_config` carries `alpha`; below-floor single candidates no longer confidently SILENT-route in multi-KB AND single-KB installs stay answerable; encoder runs once; full suite green.

## Risk Assessment
- **Likelihood Med / Impact Med (the recurring trap):** if the implementer follows the OLD instinct and edits `calculate_hybrid_score`, the unit test passes but the live path is unchanged ("passes CI, no-ops in prod"). Mitigation: the mandatory test asserts the kwargs of the `state.hybrid_search` CALL on the live path — it cannot be satisfied by editing the dead helper.
- **Likelihood Med / Impact Med (M1 scope):** if true per-intent alpha (legal/tech/def) is wanted, `get_pipeline_config` (simple/complex only) is not the intent source — that needs `semantic_router` wired into `_do_retrieval`, a larger integration. Decide during impl: ship complexity→alpha mapping now (closes the no-op), and flag full per-intent wiring as a follow-up. Do NOT pretend per-intent works if only complexity is mapped.
- **Likelihood Med / Impact Med (M13/F6):** single-go-live-KB installs could regress to a disambiguate dead-end. Mitigation: the `test_below_floor_single_kb_still_answerable` test; if the desired off-topic behavior is unclear, flag for user confirmation.
- **M14:** cache must invalidate on CSV change (key on path+mtime) to avoid stale canonical questions.
