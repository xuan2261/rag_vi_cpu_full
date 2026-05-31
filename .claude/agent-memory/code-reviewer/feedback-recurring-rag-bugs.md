---
name: feedback-recurring-rag-bugs
description: Recurring defect patterns found in the rag_vi_cpu_full RAG pipeline — check these first on future reviews
metadata:
  type: feedback
---

Three defect *shapes* recur in this codebase; grep for them on any RAG-pipeline review.

1. **Config param extracted then dropped.** `base_pipeline.py` reads `alpha`/`use_rerank` from search_config but never forwards `alpha` to `hybrid_search`; langchain_adapter stores `hybrid_alpha` and never forwards it. The per-pipeline tuning is dead.
2. **Dedup key too coarse → silent content loss.** `(source, order)` collides for sub-chunks of the same split article (chunking assigns one `order` per article, sub_chunk only in a side field). RRF merge + multi_hop `seen` set drop the extras.
3. **Computed signal exported/tested but never wired into the decision.** `assess_hallucination_score` (groundedness) is calibrated + tested but `ResponseValidator.validate` only runs the hedge-phrase counter. `adaptive_passage_selection` defined but not called by base pipeline.

**Why:** these are "passes CI, breaks/no-ops in prod" defects — the kind that don't throw, so tests on the helper pass while the integration is inert.
**How to apply:** on any review here, (a) trace each search_config/Field value to the actual call site, (b) check every dedup/merge key against the chunking metadata that feeds it, (c) confirm exported validation/selection helpers are actually invoked in the live decision path. Related: [[project-rag-pipeline]].
