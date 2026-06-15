# Phase 5 CRAG Spike — No-Wire Decision

**Date:** 2026-06-12

## Decision

Do not wire `crag_lite_filter` into the live `_do_retrieval` path in this phase.

## Evidence

- `core/crag_evaluation.py::crag_lite_filter` grades retrieved docs through `grade_relevance_batch()`.
- `grade_relevance_batch()` calls `llm.create_chat_completion()` once per batch.
- If all docs fail threshold, `crag_lite_filter()` calls `rewrite_query()`, which is another LLM call.
- Current live latency baseline is already generation-dominated:
  - retrieval p95: `7.2162s`
  - generation p95: `82.3209s`
  - total p95: `88.4319s`
- Current production `.env` has `RETRIEVAL_RETRY_ENABLED=false` and `SELECTIVE_QUERY_EXPANSION_ENABLED=false`, so there is no retry/expansion branch latency sample proving that an extra LLM grading call would pay for itself.

## Outcome

CRAG remains as standalone evaluation module/tests. Phase 5 keeps only the bounded validator retry-cost reduction that removes an LLM retry in the proven-safe missing-citations + strong-context case.

## Unresolved

- A future CRAG A/B should use an explicit flag and measure answer quality + latency on retry-enabled or low-confidence workloads before wiring production.
