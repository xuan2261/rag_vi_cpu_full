---
name: project-rag-pipeline
description: Where RAG retrieval/generation logic lives in rag_vi_cpu_full and the load-bearing invariants when reviewing it
metadata:
  type: project
---

Vietnamese offline CPU RAG ("HVHQ"). FastAPI + FAISS(semantic) + BM25(keyword) hybrid w/ RRF, BGE reranker, semantic intent router → 5 pipelines.

**Where things actually live (non-obvious):**
- `hybrid_search`, `rerank_passages`, `adaptive_passage_selection`, `retrieval_with_fusion` live in **core/pipeline_executor.py**, NOT core/search.py. core/search.py holds only context-formatting + scoring *helpers* (normalize_scores, calculate_hybrid_score, format_context_with_token_limit, multi_hop_context).
- `core/context.py` and `core/response_validator.py` are thin facades re-exporting from `core/context_pkg/*` and `core/validation/*`. Read the submodules.
- Pipelines (`pipelines/*_pipeline.py`) are 1-call wrappers over `pipelines/base_pipeline.execute_rag_pipeline`; the only difference is their default `search_config` dict.

**Invariants to check on review:**
- RRF/multi-hop dedup key = `(meta.source, meta.order)`. Sub-chunks of split articles share `order` → collision risk (see recurring-bugs memo).
- `rerank_passages` copies passage dicts before mutating (race-safe); `crag_lite_filter` does NOT.
- KB router fails *closed*: stale/unknown embedding hash → treated stale; zero-norm query vec → NoLiveKBCandidates.

**Why:** lets a reviewer jump straight to real logic instead of the facade modules.
**How to apply:** when asked to review "search.py" or "response_validator", also open pipeline_executor.py / the *_pkg submodules — that's where bugs hide. Related: [[feedback-recurring-rag-bugs]].
