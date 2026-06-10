# Phase 01 — Critical Code Defects

## Context Links
- `core/responses.py:59-93` (ErrorCode), `:175-199` (error_response)
- `routes/api_v1.py:532-556` (cache/clear cooldown branch)
- `core/context_pkg/dedup.py:18-59` (deduplicate_by_article_topic)
- `routes/ask_pipeline.py:205-215` (dedup call site, post-RRF)
- `core/rrf_fusion.py:128-133` (RRF key already includes chunk_index)

## Overview
- Priority: P1 (Critical)
- Status: pending
- Two defects: one raises HTTP 500 on a rate-limit path; one silently drops valid split-article sub-chunks.

## Key Insights
- `ErrorCode.RATE_LIMITED` is referenced at `api_v1.py:544` but never defined → `AttributeError` → 500 instead of 429.
- `error_response()` returns a plain dict (HTTP 200) unless `status_code` is passed; the cooldown branch passes none.
- RRF correctly de-dupes on `(source, order, chunk_index)`, but the downstream `deduplicate_by_article_topic`
  collapses purely on article number, so sub-chunks c/d of one long article are dropped after the back-half wins/loses one slot.

## Requirements
- Functional: second `/api/v1/cache/clear` within cooldown returns 429 with the standard error envelope.
- Functional: two passages of the same article with different `chunk_index` both survive dedup; genuine duplicates still collapse.
- Non-functional: no change to `_cache_clear_last_call` semantics on success.

## Related Code Files
- Modify: `core/responses.py` (add `RATE_LIMITED = "RATE_LIMITED"`)
- Modify: `routes/api_v1.py` (pass `status_code=429` in cooldown branch)
- Modify: `core/context_pkg/dedup.py` (extend dedup key with sub-chunk)
- Create: `tests/test_cache_clear_rate_limit_envelope.py`
- Create: `tests/test_dedup_preserves_split_article_subchunks.py`

## Implementation Steps
1. RED — add `tests/test_cache_clear_rate_limit_envelope.py`:
   - `test_cache_clear_rate_limited_returns_429`: call endpoint twice within cooldown; assert 2nd response status 429,
     body `success is False`, `error.code == "RATE_LIMITED"`. Use FastAPI `TestClient` with admin dep overridden.
   - Run → fails (currently 500 / AttributeError).
2. GREEN — add `RATE_LIMITED = "RATE_LIMITED"` to `ErrorCode` (rate-limit 429 group); in `api_v1.py:543-546`
   pass `status_code=429`. Confirm `_cache_clear_last_call` still only updates on successful clear.
3. RED — add `tests/test_dedup_preserves_split_article_subchunks.py`:
   - `test_same_article_different_chunk_index_both_survive`: two items, same article "26", `meta.chunk_index` 0 and 1 →
     assert both retained.
   - `test_true_duplicate_same_chunk_index_collapses`: same article, same `chunk_index` → assert 1 retained.
   - Run → first test fails (both collapse today).
4. GREEN — in `deduplicate_by_article_topic`, build the article group key from `(article_number, sub_chunk)` where
   `sub_chunk = meta.get("chunk_index", meta.get("sub_chunk", 0))`; only collapse when sub-chunk matches.
   Keep existing `article_candidate_score` tiebreak for true duplicates.
5. Blast radius — `pytest tests/ -v`; pay attention to existing dedup/context tests (`test_*context*`, `test_*dedup*`).

## Todo List
- [ ] Add failing rate-limit envelope test
- [ ] Add RATE_LIMITED code + status_code=429
- [ ] Add failing split-article dedup test (both cases)
- [ ] Extend dedup key with sub-chunk
- [ ] Full suite green, no regressions

## Success Criteria
- Both new test files pass; full suite unchanged otherwise.
- Repeated cache-clear returns 429 with clean envelope; split-article sub-chunks preserved.

## Risk Assessment
- Med: dedup change may surface more passages downstream, shifting token-budget behavior — covered again in Phase 07 floor/budget tests.
- Low: ErrorCode addition is additive; no existing consumer breaks.

## Security Considerations
- Rate-limit branch is a DoS guard; keep cooldown bookkeeping intact so the guard is not weakened.

## Next Steps
- Phase 06 reuses the `status_code` pattern for the broader api_v1 error_response audit.
