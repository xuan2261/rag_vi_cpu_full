---
title: "RAG Accuracy Evaluation and Contextual Retrieval Upgrade"
description: "TDD plan to improve RAG accuracy by adding deterministic evals, contextual indexing, confidence retry, and selective advanced retrieval while preserving CPU-only offline constraints."
status: complete
priority: P1
effort: 7-11d
branch: master
tags: [rag, retrieval, evaluation, tdd, cpu-offline]
blockedBy: []
blocks: []
created: 2026-05-31
---

# RAG Accuracy Evaluation and Contextual Retrieval Upgrade

## Overview

Improve RAG accuracy without over-engineering. First measure retrieval/answer
quality, then add contextual indexing and selective retry paths. Keep offline
CPU-only. No external services. No full GraphRAG unless pilot metrics justify it.

## Cross-Plan Dependencies

| Relationship | Plan | Status | Notes |
|---|---|---|---|
| Related | [Answer Quality Render Polish Hardening](../260429-2115-answer-quality-render-polish-hardening/plan.md) | in-progress | Phase 6 docs/e2e overlaps validation only; no blocker. |
| Builds on | [Full-Project Code Review Remediation](../260530-1944-full-project-code-review-remediation/plan.md) | complete | Uses completed retrieval fixes as baseline. |

## Source Context

- Research summary: [RAG Accuracy Upgrade Research Summary](./research/research-summary-rag-accuracy-upgrade.md)
- Architecture: [system-architecture.md](../../docs/system-architecture.md)
- Standards: [code-standards.md](../../docs/code-standards.md)
- Existing golden baseline: [answer baseline README](../../tests/_golden/answer_baseline/README.md)

## Phases

| Phase | Name | Status | Tests |
|---|---|---|---|
| 1 | [Golden Eval Dataset and Schema](./phase-01-golden-eval-dataset-and-schema.md) | Complete | schema + catalog tests |
| 2 | [Offline Eval Runner and Metrics](./phase-02-offline-eval-runner-and-metrics.md) | Complete | runner + metrics tests |
| 3 | [Contextual Indexing Metadata Enrichment](./phase-03-contextual-indexing-metadata-enrichment.md) | Complete | chunk/index compatibility tests + eval comparison |
| 4 | [Confidence-Based Retrieval Retry](./phase-04-confidence-based-retrieval-retry.md) | Complete | low-confidence retry tests + ask regression |
| 5 | [Selective Query Expansion and HyDE Lite](./phase-05-selective-query-expansion-and-hyde-lite.md) | Complete | expansion/cache/safety tests + RRF/search regression |
| 6 | [CRAG Lite and Validator Feedback Loop](./phase-06-crag-lite-and-validator-feedback-loop.md) | Complete | validator/retry/fallback tests |
| 7 | [LightRAG Pilot Gate](./phase-07-lightrag-pilot-gate.md) | Complete | experiment-gate tests |
| 8 | [Regression, Rollout, and Documentation](./phase-08-regression-rollout-and-documentation.md) | Complete | full regression + docs checks |

## Execution Strategy

Sequential TDD. Phases 1-2 create measurement foundation. Phases 3-6 improve
pipeline behind flags. Phase 7 is optional gated experiment. Phase 8 finalizes.

## Success Criteria

- Golden eval runner reports retrieval top-k hit, article hit, citation validity,
  answer groundedness, latency.
- Contextual indexing improves or preserves baseline on golden set.
- Low-confidence queries retry safely; off-topic returns not-found.
- No full-suite regression; no external service dependency.
- Docs/roadmap/changelog updated after implementation.

## Cook Handoff

Use after plan review:

```bash
/ck:cook C:\Work\rag_vi_cpu_full\plans\260531-1826-rag-accuracy-evaluation-contextual-retrieval\plan.md
```
