# Phase 07 — RAG Accuracy + Remaining Minors

## Context Links
- Contextual flags: `index_and_run.py:345` (CONTEXTUAL_INDEXING_ENABLED) vs `core/pipeline_executor.py:388` (CONTEXTUAL_RERANKING_ENABLED)
- Citation clamp: `core/text_pkg/clean_response.py:145` (`actions=None`, default num_passages=0 → no-op at `core/text_pkg/internals.py:50`); streaming clamps at `ask_streaming_handler.py:239`
- Token budget: `core/search.py:346` (3 chars/tok) vs `core/context_pkg/formatter.py:28` (4 chars/tok)
- Passage floor: `core/search.py:391` (break with no >=1 floor)
- Raw query log: `routes/ask.py:464`; redact default `core/rag_logger.py:21`

## Overview
- Priority: P1/P2 (Important + many Minors)
- Status: pending
- Largest phase by count; each item gets its own failing test where feasible. Independent of other phases.

## Key Insights
- Contextual indexing enriches chunk text at index time but reranker scores raw text (CONTEXTUAL_RERANKING off) →
  train/serve mismatch. Fix = assert coherence at startup OR derive rerank text from the same decision.
- Sync `/ask` never clamps out-of-range citations because `clean_response_text` calls the normalizer with default
  `num_passages=0`; streaming path clamps correctly. Fix = thread `num_passages=len(ctx_items)` into the sync path.
- Two char/token estimators diverge (3 vs 4) → inconsistent context sizing. Unify to 3.
- `search.py:391` can produce an EMPTY context if the very first item exceeds `max_tokens`. Fix = always keep >=1 passage.

## Requirements (per item)
- Contextual flags: mismatched index/rerank flags rejected or warned at startup.
- Sync citation clamp: sync answer citing `[7]` with 3 sources is clamped.
- Token budget: a single estimator (3 chars/tok) used everywhere.
- Passage floor: a single oversized passage still yields non-empty context.
- Query redaction: raw query not logged plaintext when redaction on; confirm default.

## Related Code Files
- Modify: `index_and_run.py` / `core/pipeline_executor.py` (flag coherence assert/derive)
- Modify: `core/text_pkg/clean_response.py` (pass `num_passages` through; add param `num_passages: int = 0` and thread into normalizer)
- Modify: `routes/ask_pipeline.py` or sync caller (pass `len(ctx_items)`)
- Modify: `core/context_pkg/formatter.py` (3 chars/tok)
- Modify: `core/search.py` (>=1 passage floor)
- Modify: `routes/ask.py` / `core/rag_logger.py` (route query through redaction / confirm default)
- Create per-item test files (see steps)

## Implementation Steps (each: RED → GREEN)
1. Contextual flags — `tests/test_contextual_index_rerank_flag_coherence.py`:
   `test_index_enabled_rerank_disabled_warns_or_rejects`. GREEN: startup coherence check (assert or warn).
2. Sync citation clamp — `tests/test_sync_ask_clamps_out_of_range_citations.py`:
   `test_citation_seven_with_three_sources_clamped`. GREEN: add `num_passages` param to `clean_response_text`, thread to
   `_normalize_placeholder_citations`, and pass `len(ctx_items)` at the sync call site.
3. Token budget — `tests/test_token_estimate_consistent_across_formatters.py`:
   `test_char_per_token_ratio_is_three`. GREEN: change `formatter.py:28` to `// 3` (or shared `estimate_tokens`).
4. Passage floor — `tests/test_context_keeps_at_least_one_passage.py`:
   `test_single_oversized_passage_still_yields_context`. GREEN: in `search.py`, if `i == 1` always keep the first item
   (truncate if needed) before the break.
5. Query redaction — `tests/test_raw_query_not_logged_when_redaction_on.py`:
   `test_query_redacted_in_logs`. GREEN: route `ask.py:464` through redaction; confirm `RAG_LOG_REDACT_QUERIES` default on.

### Batched Minors (each a small scenario test where feasible)
6. Atomic-write duplication — `core/atomic_write.py` vs `core/_atomic_io.py`: consolidate to one module, re-point imports.
   `tests/test_atomic_write_single_module.py::test_atomic_write_module_consolidated`.
7. Pronoun-inherit too permissive — `core/session_kb_state.py:174`: tighten inheritance condition.
   `test_pronoun_inheritance_not_over_applied`.
8. Chitchat keyword budget swallows short real questions — `core/chitchat_gate.py:119-121`.
   `test_short_real_question_not_classified_chitchat`.
9. route() double KB-loop TOCTOU — `core/kb_router.py:279-282`: single-pass / snapshot.
   `test_route_kb_lookup_no_toctou`.
10. Pagination out-of-range clamp — `core/responses.py:202-230`: clamp page to valid range.
    `test_pagination_page_out_of_range_clamped`.
11. Citation false-positive on cross-referenced articles — `core/validation/citation_check.py:52-74`.
    `test_cross_referenced_article_not_false_cited`.
12. crag_lite_filter mutates caller dicts — `core/crag_evaluation.py:196-197`: copy before mutate.
    `test_crag_lite_filter_does_not_mutate_input`.
13. Retry score compares heterogeneous magnitudes (RRF vs rerank) — `routes/ask_pipeline.py:152` + `core/retrieval_retry.py:6-15`:
    compare like-for-like. `test_retry_score_comparison_uses_same_scale`.
14. Envelope shape drift (correlation_id vs timestamp/request_id) — `error_handlers.py` vs `responses.py`: align keys.
    `test_error_envelope_shape_consistent`.
15. is_simple_query length vs docstring — `core/query.py:277`: reconcile code with documented behavior.
    `test_is_simple_query_matches_documented_length`.
16. model_metrics per-insert connection — `core/model_metrics_store.py:43-52`: reuse/pool connection.
    `test_model_metrics_reuses_connection`.
17. Partial multi-key config write — `routes/system_config.py:128-138`: all-or-nothing or report partial clearly
    (coordinate with Phase 04 set_setting 3-state). `test_partial_config_write_reports_failures`.
18. Blast radius — `pytest tests/ -v` after each item; final full-suite green.

## Todo List
- [ ] Contextual flag coherence (test → fix)
- [ ] Sync citation clamp (test → thread num_passages)
- [ ] Token budget unify to 3 (test → fix)
- [ ] >=1 passage floor (test → fix)
- [ ] Query redaction (test → confirm/route)
- [ ] Minors 6–17 each with test → fix
- [ ] Full suite green

## Success Criteria
- All accuracy items + batched minors have a passing scenario test; full suite green; no regressions.

## Risk Assessment
- Med: token-budget unify (3 vs 4) shifts how many passages fit — re-run retrieval/accuracy tests; coordinate with Phase 01 dedup change.
- Med: atomic-write consolidation touches import sites — enumerate all importers before deleting a module.
- Low: most minors are localized; keep each fix + test isolated for clean rollback.

## Security Considerations
- Query redaction protects PII in logs; confirm default-on rather than relying on deployment override.

## Next Steps
- Independent; parallelizable with Phase 05. Item 17 coordinates with Phase 04's set_setting 3-state.
