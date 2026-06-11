---
name: feedback-recurring-rag-bugs
description: Recurring defect patterns found in the rag_vi_cpu_full RAG pipeline — check these first on future reviews
metadata:
  type: feedback
---

Three defect *shapes* recur in this codebase; grep for them on any RAG-pipeline review.

1. **Config param extracted then dropped.** `base_pipeline.py` reads `alpha`/`use_rerank` from search_config but never forwards `alpha` to `hybrid_search`; langchain_adapter stores `hybrid_alpha` and never forwards it. The per-pipeline tuning is dead.
2. **Dedup key too coarse → silent content loss.** `(source, order)` collides for sub-chunks of the same split article (chunking assigns one `order` per article, sub_chunk only in a side field). RRF merge + multi_hop `seen` set drop the extras.
3. **Computed signal exported/tested but never wired into the decision.** `assess_hallucination_score` (groundedness) is calibrated + tested but `ResponseValidator.validate` only runs the hedge-phrase counter. `adaptive_passage_selection` defined but not called by base pipeline. (Update 2026-06-08: groundedness IS now wired into retry_orchestrator `is_ungrounded`, but it now mis-fires on terse/paraphrased valid answers → can replace a good answer with a raw context dump fallback.)
   - 2026-06-08 KB-auto-routing review: this pattern recurred HARD across the whole feature. `kb_router_crag.validate_retrieval` (CRAG retry) — fully tested, never called in `routes/ask.py`. `record_routing_overridden` / `record_disambiguation_resolved` / `record_crag_retry` — only callers are tests; the analytics endpoints (`/override-rate`, `/crag-retry-rate`, `/mismatched-queries`) therefore always return 0 → false "router is perfect" signal. Entire `kb_router_calibration.py` has no non-test caller (plan marked CLI/admin "deferred"). Lesson: on this repo, grep every Phase-N helper for a NON-test, NON-plan caller before trusting it ships.

4. **`error_response()` called WITHOUT `status_code=` → HTTP 200 with `success:false` body.** `core/responses.py:error_response` only returns a JSONResponse (real status) when `status_code` is passed; otherwise a plain dict (FastAPI serializes 200). routes/api_v1.py does this for KB_NOT_FOUND / SERVICE_UNAVAILABLE / INTERNAL_ERROR — clients see 200 OK on errors. routes/models.py passes status_code correctly. Grep `error_response(` and check every call has status_code.

5. **Streaming /ask/stream emits content tokens BEFORE response validation runs.** `ask_streaming_handler` streams each LLM delta as a `content` SSE event live (lines ~166-220); `validate_response_with_feedback` runs only after the stream finishes, and the corrected answer ships in the final `complete` event. A client rendering `content` events shows the unvalidated (echo/hallucinated/ungrounded) text before the corrected one arrives. The sync /ask path validates before returning, so the two paths disagree.

6. **Envelope drift across error sources.** error_handlers.py envelope has `correlation_id` no `timestamp`; responses.error_response has `timestamp`+`request_id` no `correlation_id`; APIError flowing through the global StarletteHTTPException handler gets `code="HTTP_400"` and `message=str(detail-dict)` (structured code/field lost). Three shapes for the same conceptual error.

**Why:** these are "passes CI, breaks/no-ops in prod" defects — the kind that don't throw, so tests on the helper pass while the integration is inert.
**How to apply:** on any review here, (a) trace each search_config/Field value to the actual call site, (b) check every dedup/merge key against the chunking metadata that feeds it, (c) confirm exported validation/selection helpers are actually invoked in the live decision path. Related: [[project-rag-pipeline]].
