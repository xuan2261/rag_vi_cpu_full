---
phase: 12
title: "Chunk dedup order collision"
status: complete
priority: P2
effort: 2-3h
dependencies: []
---

# Phase 12 — Chunk dedup order collision

Finding: **M7 (MEDIUM)**. **DECIDED (validate 2026-05-30): FIX NOW with backward-compatible default** (no forced re-index). This is a REAL fix, not scope creep.

## Overview
RRF fusion dedups documents by the key `(meta["source"], meta["order"])` (`core/rrf_fusion.py:127`). Chunking assigns `order` per-article via `enumerate(articles)` (`core/chunking.py:111`), then **splits oversized articles into sub-chunks** at `core/chunking.py:131-134` (`sub_texts = _split_article_if_needed(article_text, max_chars); for sub_idx, sub_text in enumerate(sub_texts):`). The sub-chunks of one long Điều share the SAME per-article `order` (the outer-loop variable) while `sub_idx` is a separate inner variable not folded into the dedup key → the dedup key collides → the 2nd+ sub-chunks of a long article are silently dropped from fused results, losing retrievable content.

## Decision (validate 2026-05-30) — fix now + backward default
Confirmed by user: **fix now** — add `chunk_index` to the dedup key with `meta.get("chunk_index", 0)` backward default, so existing indexes keep working WITHOUT a forced re-index (a fresh re-index simply improves long-article recall). Branch (B) "intentional non-split" is dead (sub-split verified at `chunking.py:131-134`). Proceed directly; no longer gated.

## Requirements (the fix — branch (A), now the only live option)
- The dedup key uniquely identifies each sub-chunk (include a sub-chunk index alongside `order`, or a stable per-chunk id).
- No sub-chunk of a multi-part article is dropped during fusion.
- Single-chunk articles continue to dedup correctly across the two retrieval lists (semantic + BM25) — the SAME chunk in both lists must still collapse to one (accumulate RRF score), not duplicate.
- Backward compatibility: old indexes without the new meta field default to `chunk_index=0` so they keep working without a forced re-index.

## Architecture
Data flow: chunker emits chunks with `meta["source"]`, `meta["order"]` (+ now a sub-chunk index) → indexed → semantic + BM25 retrieval each return ranked lists → `rrf_fusion` keys dedup on `(source, order, chunk_index)`. The sub-chunk index is set at `chunking.py:131-134` from `sub_idx`. Critical: the SAME physical chunk retrieved by both semantic and BM25 must yield identical key components so it still merges rather than duplicating.

## Related Code Files
**Modify:**
- `core/chunking.py:131-134` — fold `sub_idx` into each emitted sub-chunk's meta (e.g. `meta["chunk_index"] = sub_idx`); single-chunk articles get `chunk_index=0`.
- `core/rrf_fusion.py:127` — include the sub-chunk index in the dedup key, with `meta.get("chunk_index", 0)` for backward compat.
**Read for context:**
- `core/chunking.py:107-134` (article enumerate + `_split_article_if_needed` split loop).
- `core/rrf_fusion.py:118-140` (the full dedup/accumulate loop) to preserve cross-list merging.
**Create:**
- `tests/test_rrf_subchunk_dedup_key.py`

## Implementation Steps
1. **Decision recorded (validate 2026-05-30): fix now + backward default** (see Decision section above). Sub-split is verified at `chunking.py:131-134` — proceed.
2. **(TDD first)** Write `tests/test_rrf_subchunk_dedup_key.py`:
   - `test_subchunks_of_same_article_both_survive_fusion` — two sub-chunks sharing `order` but differing in `chunk_index` → both present in fused output.
   - `test_same_chunk_in_both_lists_merges_once` — identical chunk in semantic + BM25 lists → appears once with accumulated score (cross-list-merge regression guard).
   - `test_legacy_chunk_without_index_defaults_zero` — a chunk meta lacking `chunk_index` → treated as `chunk_index=0`, dedups as before (backward-compat guard).
   Run → fail.
3. Add `chunk_index` to chunk meta at the split loop + dedup key (`meta.get("chunk_index", 0)`). Verify cross-list merge still works.
4. Run the new test + retrieval/fusion regression suite → green.

## Todo List
- [x] Decision recorded (validate 2026-05-30): fix now + backward default (no forced re-index)
- [ ] Write failing sub-chunk dedup tests (+ cross-list merge + legacy-default guards)
- [ ] Fold sub_idx into chunk meta at chunking.py:131-134
- [ ] Include chunk_index in dedup key with .get(...,0) backward default (rrf_fusion.py)
- [ ] Green tests + retrieval regression

## Success Criteria
- Multi-part articles retain all sub-chunks through fusion; identical chunks still merge once; legacy indexes without `chunk_index` still dedup correctly; full suite green.

## Risk Assessment
- **Likelihood Med / Impact Med:** a careless key change could BREAK the legitimate cross-list merge (same chunk from semantic + BM25 would stop accumulating and appear twice). Mitigation: the cross-list-merge test is mandatory; the sub-chunk index must derive from the chunk's own identity, identical regardless of which retrieval list surfaced it.
- **Re-index implication:** existing indexes built before the change won't carry `chunk_index`. Mitigation: `meta.get("chunk_index", 0)` backward default (guarded by `test_legacy_chunk_without_index_defaults_zero`) so no forced re-index; a fresh re-index simply improves long-article recall.
