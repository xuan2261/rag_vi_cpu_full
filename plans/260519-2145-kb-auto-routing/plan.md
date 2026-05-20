---
title: "KB Auto-Routing — Embedding Router + 3-Zone Confidence + CRAG Fallback"
description: ""
status: complete
priority: P2
branch: "master"
tags: []
blockedBy: []
blocks: []
created: "2026-05-19T14:58:54.192Z"
createdBy: "ck:plan"
source: skill
---

# KB Auto-Routing — Embedding Router + 3-Zone Confidence + CRAG Fallback

## Overview

End-user không biết câu hỏi thuộc KB nào → bot tự chọn. Embedding-based router (bge-m3) + 3-zone confidence (margin top1-top2) + cross-KB rerank tiebreaker + CRAG-style post-validation + LLM-assisted sample generation + auto-calibration. Two-tier UI: end-user hide KB, admin full control + analytics.

**Mode:** TDD per phase (tests-first, regression-safe vì routing chạm mọi /ask query).

**Source brainstorm:** [brainstorm-summary.md](./brainstorm-summary.md)
**Research report:** [../reports/researcher-multi-kb-routing.md](../reports/researcher-multi-kb-routing.md)

## Key Decisions Locked

- **Approach:** C v2 — embedding router + 3-zone + cross-KB rerank tiebreaker (replaces LLM tiebreaker)
- **CRAG fallback:** included in MVP (max_rerank<0.25 → retry KB-2)
- **Sample generation:** LLM-assisted offline + admin approval (min 8 samples → `go_live=true`)
- **Calibration:** auto-calibrate percentile-based on labeled sample_queries
- **Out of scope (Phase 2+):** federated multi-KB search, 2-level taxonomy, admin shadow-test page, dynamic per-KB threshold

## Critical Path

Phase 1 unblocks all. Phase 3 unblocks 4-7. Phase 9 = integration gate. Phase 10 last (UI).

## Phases

| # | Phase | Priority | Effort | Deps | Status |
|---|---|---|---|---|---|
| 1 | [Descriptor schema](./phase-01-descriptor-schema.md) | P1 | 1d | — | Complete |
| 2 | [Sample generator (LLM-assisted)](./phase-02-sample-generator.md) | P2 | 1d | 1 | Complete |
| 3 | [Core router (3-zone confidence)](./phase-03-core-router.md) | P1 | 2d | 1 | Complete |
| 4 | [Cross-KB rerank tiebreaker](./phase-04-cross-kb-rerank-tiebreaker.md) | P1 | 1d | 3 | Complete |
| 5 | [Chitchat bypass (Stage 1)](./phase-05-chitchat-bypass.md) | P2 | 0.5d | 3 | Complete |
| 6 | [Session-lock (Stage 2)](./phase-06-session-lock.md) | P2 | 1d | 3 | Complete |
| 7 | [CRAG post-validation (Stage 5)](./phase-07-crag-post-validation.md) | P2 | 0.5d | 3 | Complete |
| 8 | [Auto-calibration](./phase-08-auto-calibration.md) | P2 | 1d | 1, 3 | Complete (CLI + admin endpoint deferred) |
| 9 | [Integration into /ask](./phase-09-integration-into-ask.md) | P1 | 1.5d | 3, 4, 5, 6, 7 | Complete |
| 10 | [UI two-tier + analytics](./phase-10-ui-two-tier-and-analytics.md) | P2 | 1.5d | 9 | Complete (backend); frontend deferred |

**Total estimated effort:** ~11d sequential. Phase 4-7 can run in parallel after Phase 3 → critical path ~7-8d.

## Validation Log

### Verification Results (2026-05-19)
- Claims checked: 12
- Verified: 8 | Failed: 2 | Resolved via interview: 2
- Tier: Full

**Failed claims (corrected):**
- `core/embedding_migration_routes.py` → actual path is `routes/embedding_migration_routes.py`. Phase 1, 5 updated.
- "500+ existing tests" understate → actual collected: **1146 tests**. Phase 1, 9 updated.

**Verified (key):**
- `core/app_factory.py:124 register_routers()` ✓
- `core/auth.py:57 require_admin()` ✓
- `core/rrf_fusion.py:102 fuse_with_rrf()` ✓ (function name corrected vs Phase 4 prose)
- `core/pipeline_executor.py:357 rerank_passages()` ✓
- `core/app_config.py:128 AppConfigManager` ✓

### Interview Decisions (2026-05-19)

| Topic | Decision | Rationale |
|---|---|---|
| Vietnamese tokenizer | **Skip BM25 short-query fallback.** Use embedding-only for all queries. Phase 5 chitchat reuses `unicodedata` strip-diacritic (search.py:68). | No `pyvi`/`underthesea` in codebase; existing BM25 tokenizer is internal to indexing layer. New dep cost > marginal accuracy gain on rare short-query path. |
| uvicorn workers | **Single-worker assumption confirmed** (`index_and_run.py:512` no `workers=`). Phase 6 SessionKBStore in-memory acceptable. Document limitation; multi-worker deferred Phase 2+. | No multi-worker config detected; matches CPU-bound deployment pattern. |
| `kb='default'` backward-compat | **Loose: 'default' = 'auto' redirect.** Existing tests using `kb='default'` need fixture update. | User confirmed; matches existing semantic ('default' is a placeholder, not a real KB name). |
| LLM for sample generation | **Reuse local LLM offline** (Gemma/Vistral via existing llm_loader). 60s/KB acceptable. | Maintains offline constraint; no new dep. |

### Phase Updates Propagated
- Phase 1: dropped `core/embedding_migration_routes.py` reference; corrected to `routes/embedding_migration_routes.py`. Test count "500+" → "1146".
- Phase 3: removed BM25 short-query fallback step. Test count adjusted (~17 tests, was ~20).
- Phase 4: corrected `rrf_fuse()` → `fuse_with_rrf()`.
- Phase 5: kept keyword-based chitchat detection; removed dependency on `pyvi`. Diacritic-strip via `unicodedata` (existing helper).
- Phase 6: added explicit single-worker constraint + Phase 2+ note for multi-worker shared state.
- Phase 9: clarified `kb='default'` → maps to auto-route; added test fixture migration note. Test count "500+" → "1146".

### Whole-Plan Consistency Sweep (2026-05-19)
- Re-read `plan.md` + 10 phase files post-propagation.
- No stale terms remaining.
- No contradictory references between phases.
- Result: ✅ Zero unresolved contradictions. Plan eligible for `/ck:cook`.

## Dependencies

<!-- Cross-plan dependencies -->
