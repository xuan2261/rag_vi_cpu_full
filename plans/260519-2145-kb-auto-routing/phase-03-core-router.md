---
phase: 3
title: "Core router"
status: pending
priority: P1
effort: "2d"
dependencies: [1]
---

# Phase 3: Core KB Router

## Overview

Module `core/kb_router.py` — heart của solution. Embedding-based scoring + 3-zone confidence decision (silent / badge / disambiguate / cross-KB rerank). Đây là Stage 3 trong architecture diagram.

## Requirements

**Functional:**
- Function `route_kb(query: str, candidates: list[KBMetadata]) → RoutingDecision`.
- `RoutingDecision`: `kb_name`, `mode` (silent/badge/disambiguate/rerank-tiebreak), `confidence`, `top1_sim`, `margin`, `top3_candidates` (cho admin debug).
- Short query (<4 tokens) → ~~BM25 over descriptor keywords (fallback path)~~ **embedding-only** (BM25 fallback dropped per Validation Session 1).
- Use bge-m3 embedding (đã load).
- Skip KB có `go_live=false`.

**Non-functional:**
- Routing overhead P95 < 50ms (silent path) — chỉ thêm cosine ops sau query embed (đã trả tiền).
- Thread-safe (cùng pattern với existing search).

## Architecture

```
core/kb_router.py
  ├── RoutingMode enum: SILENT | BADGE | DISAMBIGUATE | RERANK_TIEBREAK
  ├── @dataclass RoutingDecision
  ├── KBRouter class
  │     • __init__(embedding_loader, kb_manager, thresholds)
  │     • route(query) → RoutingDecision
  │     • _score_candidates(query_emb) → list[(kb, sim)]
  │     • _short_query_bm25_fallback(query) → list[(kb, score)]
  │     • _decide(scored) → RoutingDecision
  └── get_kb_router() singleton

Threshold defaults (tuneable, persist trong app_config.json):
  delta_high = 0.15
  delta_low = 0.05
  abs_floor = 0.30
  short_query_token_threshold = 4
```

## Related Code Files

- **Create:** `core/kb_router.py` (~250 LOC)
- **Modify:** `core/app_config.py` (add `kb_router_thresholds` config section)
- **Create:** `tests/test_kb_router.py` (~20 tests)
- **Modify:** `routes/state.py` (add `kb_router` field)
- **Modify:** `core/app_factory.py` (init kb_router on startup)

## TDD Implementation Steps

### Step 1 — Write failing tests for scoring
- `test_kb_router.py`:
  - `test_score_candidates_returns_sorted_by_similarity`
  - `test_score_candidates_skips_go_live_false_kbs`
  - `test_score_candidates_uses_descriptor_vector_when_present`
  - `test_score_candidates_recomputes_when_descriptor_vector_missing`

### Step 2 — Implement scoring
- Cosine similarity vs descriptor_vectors (numpy dot product, vectors L2-normalized at storage).
- Run tests — pass.

### Step 3 — Write failing tests for 3-zone decision logic
- `test_decide_returns_silent_when_margin_above_delta_high`
- `test_decide_returns_badge_when_margin_between_delta_low_and_high`
- `test_decide_returns_disambiguate_when_top1_below_abs_floor`
- `test_decide_returns_rerank_tiebreak_when_margin_below_delta_low`
- `test_decide_with_only_one_candidate` (degenerate case → silent)
- `test_decide_with_zero_candidates` (no go_live KBs → raises)

### Step 4 — Implement decision logic
- Pure function, ~30 LOC.
- Run tests — pass.

### Step 5 — [REMOVED via Validation Session 1] Short-query BM25 fallback
**Decision:** dropped. No `pyvi`/`underthesea` in codebase; existing BM25 tokenizer not cleanly exposed for descriptor BM25. Trade-off: short query (<4 tokens) accuracy ~5-10% lower → acceptable as rare path. Embedding-only for all queries.

### Step 6 — [renumbered, was Step 7] Write failing tests for full route() flow
- `test_route_full_pipeline_high_confidence_returns_silent`
- `test_route_full_pipeline_ambiguous_returns_disambiguate`
- `test_route_returns_top3_candidates_for_admin_debug`
- `test_route_handles_no_go_live_kbs_gracefully`
- `test_route_uses_cached_query_embed_when_provided` (perf optimization for /ask integration)
- `test_route_short_query_uses_embedding_only` (verify no BM25 path triggered)

### Step 7 — [renumbered] Implement route() + singleton
- ~80 LOC for route() + helpers.
- Run tests — pass.

### Step 8 — [renumbered] Performance test
- `test_route_latency_under_50ms_for_n_20_kbs` (synthetic 20 descriptors, mocked embedding).

## Success Criteria

- [ ] All ≥20 tests pass
- [ ] No regression in existing 500+ tests
- [ ] Routing accuracy ≥85% on 30 hand-labeled queries (run after Phase 2 produces samples)
- [ ] Latency P95 <50ms for N=20 KBs
- [ ] Threshold values persisted via `app_config.json`, hot-changeable

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Descriptor vector stale (KB updated, vector not recomputed) | `embedding_model_hash` check on init; flag stale KB in admin dashboard |
| Numerical instability in cosine | Pre-normalize vectors at storage time |
| BM25 corpus too short for short queries | Acceptable — short query routing inherently lossy; document limitation |
| Test flakiness from shared singleton | Tests use isolated KBRouter instances, not singleton |
