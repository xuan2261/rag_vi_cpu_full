---
phase: 4
title: "Cross-KB rerank tiebreaker"
status: pending
priority: P1
effort: "1d"
dependencies: [3]
---

# Phase 4: Cross-KB Rerank Tiebreaker

## Overview

Khi `RoutingMode.RERANK_TIEBREAK` (margin < δ_low): search top-2 KBs song song → RRF merge → reranker chọn → KB của doc top-1 thắng. Replace LLM tiebreaker bằng zero-LLM-cost solution. Tái dùng `rrf_fusion` + `rerank_passages` đã có.

## Requirements

**Functional:**
- Function `resolve_tiebreak(query, top2_kbs) → str (winning_kb)`.
- Search song song top-K (K=5) chunks từ mỗi KB.
- RRF fuse các kết quả.
- Rerank merged set bằng bge-reranker-v2.
- KB của reranker top-1 chunk thắng.

**Non-functional:**
- Latency budget P95 < 1s (acceptable cho rare path).
- Không double-search KB nếu đã có cached results (Phase 9 integration concern).

## Architecture

```
core/kb_router.py — extend với resolve_tiebreak()
  • Input: query, [(kb_a, kb_b), query_emb]
  • Parallel search 2 KBs (use asyncio.gather hoặc concurrent.futures)
  • RRF merge via core/rrf_fusion.py
  • Rerank via existing rerank infra
  • Return: kb_name của reranker top-1
```

## Related Code Files

- **Modify:** `core/kb_router.py` (add `resolve_tiebreak()` + helpers, ~80 LOC)
- **Modify:** `tests/test_kb_router.py` (extend với 8 tests)
- **Create:** `tests/test_kb_router_tiebreak_integration.py` (real search/rerank)

## TDD Implementation Steps

### Step 1 — Write failing tests for parallel KB search
- `test_parallel_search_two_kbs_returns_both_result_sets`
- `test_parallel_search_handles_kb_with_zero_results`
- `test_parallel_search_respects_top_k_per_kb`

### Step 2 — Implement parallel KB search helper
- `_parallel_kb_search(query, query_emb, kbs, top_k=5)`.
- Use `concurrent.futures.ThreadPoolExecutor` (CPU-bound but threadsafe at FAISS level).
- Run tests — pass.

### Step 3 — Write failing tests for cross-KB RRF merge
- `test_rrf_merge_preserves_kb_metadata_per_chunk`
- `test_rrf_merge_with_disjoint_results`
- `test_rrf_merge_handles_empty_input`

### Step 4 — Implement merge wrapper
- Tag each chunk with `_source_kb` field before RRF.
- Reuse `core/rrf_fusion.fuse_with_rrf()`.
- Run tests — pass.

### Step 5 — Write failing tests for reranker decision
- `test_rerank_winner_extracts_kb_from_top1_chunk`
- `test_rerank_winner_breaks_tie_by_higher_top1_score`
- `test_resolve_tiebreak_returns_first_kb_when_rerank_unavailable` (graceful degradation)

### Step 6 — Implement resolve_tiebreak()
- Compose: parallel_search → rrf_merge → rerank → pick winner.
- Run tests — pass.

### Step 7 — Integration test with real components
- `test_kb_router_tiebreak_integration.py`:
  - Setup 2 small in-memory KBs (sample fixtures)
  - Run real bge-m3 + reranker
  - Assert: ambiguous query routes correctly via tiebreak
- Mark `@pytest.mark.slow` (skip in CI fast path).

### Step 8 — Performance budget test
- `test_resolve_tiebreak_latency_under_1s_for_2_kbs` (mocked).

## Success Criteria

- [ ] All ≥11 tests pass
- [ ] Integration test với real models passes
- [ ] Latency P95 < 1s
- [ ] Reuses existing `rrf_fusion` and rerank — zero new dependencies

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Parallel FAISS reads not thread-safe | Verify FAISS index ops thread-safe; fallback sequential nếu cần |
| Reranker cache conflict cross-KB | Reranker is stateless per-call, không vấn đề |
| RRF tỉ lệ chunk không cân giữa KBs | Document expected behavior: KB có doc relevant hơn sẽ chiếm RRF top |
| Tiebreak vẫn không quyết được (top-1 và top-2 cùng score) | Fallback: return KB có top1 absolute similarity cao hơn từ Phase 3 |
