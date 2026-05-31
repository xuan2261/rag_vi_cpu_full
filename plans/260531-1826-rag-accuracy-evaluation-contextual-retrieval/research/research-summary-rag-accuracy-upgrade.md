---
title: "RAG Accuracy Upgrade Research Summary"
status: complete
created: 2026-05-31
tags: [rag, retrieval, evaluation, cpu-offline]
---

# RAG Accuracy Upgrade Research Summary

## Summary

Khuyến nghị: **evaluation-first + contextual retrieval nhẹ**. Không nhảy thẳng
GraphRAG/LightRAG full. Repo đã có hybrid FAISS/BM25, reranker, adaptive select,
validator, low-confidence guard. Rủi ro hiện tại là thiếu metric ổn định để biết
đổi pipeline có tốt hơn thật không.

## Codebase Findings

- Live path: `routes/ask_pipeline.py` -> `core/pipeline_executor.py` ->
  `core/search.py` -> filter/dedup/context formatting -> prompt/LLM.
- Existing quality gates: role/rank boost, intent filter, article dedup,
  adaptive passage selection, low-confidence guard, citation/groundedness validator.
- Existing tests: retrieval/filtering, context dedup, response validator,
  golden answer baseline fixtures.
- Constraints: offline CPU-only, Vietnamese legal/education docs, no external service.
- Recent retrieval quality work completed in
  `plans/260530-1944-full-project-code-review-remediation/phase-07-rag-retrieval-quality.md`.

## External References

| Technique | Relevance | Reference |
|---|---|---|
| Contextual Retrieval | Add surrounding doc context to chunks before search | https://www.anthropic.com/research/contextual-retrieval |
| HyDE | Use hypothetical document/query to improve dense retrieval | https://arxiv.org/abs/2212.10496 |
| CRAG | Correct/redo retrieval when context quality weak | https://arxiv.org/abs/2401.15884 |
| Self-RAG | Retrieve/generate/critique loop; use lite ideas only | https://arxiv.org/abs/2310.11511 |
| LightRAG | Lightweight graph RAG; pilot only after eval shows relation failures | https://arxiv.org/abs/2410.05779 |

## Recommended Approach

1. Build deterministic RAG eval harness first.
2. Add contextual indexing using existing metadata; preserve raw chunk for LLM.
3. Add confidence-based retrieval retry; only slow path on low confidence.
4. Add selective query expansion/HyDE; cache and cap variants.
5. Harden CRAG/validator loop; fail closed with not-found.
6. Pilot LightRAG only on one KB if eval proves graph need.

## Rejected For MVP

- Full GraphRAG: too heavy for CPU/offline, high indexing complexity.
- Replacing embedding/reranker first: no baseline to prove value.
- Global HyDE for every query: latency hit, can inject wrong assumptions.

## Unresolved Questions

- None for planning. Implementation should still confirm target KB and golden
  question catalog with product owner before Phase 1 lock.
