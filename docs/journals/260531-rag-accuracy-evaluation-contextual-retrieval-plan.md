---
title: "RAG Accuracy Evaluation Contextual Retrieval Plan"
created: 2026-05-31
tags: [rag, planning, evaluation]
---

# RAG Accuracy Evaluation Contextual Retrieval Plan

## Context

User requested `ck:plan --deep --tdd` for a comprehensive RAG pipeline
accuracy upgrade plan based on prior brainstorm/research.

## What Happened

Created plan:
`plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/plan.md`

Plan has 8 TDD phases:

1. Golden eval dataset and schema.
2. Offline eval runner and metrics.
3. Contextual indexing metadata enrichment.
4. Confidence-based retrieval retry.
5. Selective query expansion and HyDE lite.
6. CRAG lite and validator feedback loop.
7. LightRAG pilot gate.
8. Regression, rollout, documentation.

## Decisions

- Evaluation-first. No pipeline changes before measurable baseline.
- Contextual Retrieval nhẹ before GraphRAG/LightRAG.
- HyDE/query expansion selective only, not global.
- LightRAG is gated experiment, not default production path.
- Keep offline CPU-only and no external service.

## Next

Review plan, then implement with:

```bash
/ck:cook C:\Work\rag_vi_cpu_full\plans\260531-1826-rag-accuracy-evaluation-contextual-retrieval\plan.md
```

## Unresolved Questions

None.
