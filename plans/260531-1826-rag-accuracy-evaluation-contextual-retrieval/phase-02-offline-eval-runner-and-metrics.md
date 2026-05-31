---
phase: 02
title: "Offline Eval Runner and Metrics"
status: complete
priority: P1
effort: 1.5-2d
dependencies: [phase-01]
---

# Offline Eval Runner and Metrics

## Context Links

- Eval catalog: `tests/_golden/rag_accuracy/catalog.json`
- Live retrieval: `routes/ask_pipeline.py`, `core/pipeline_executor.py`
- Existing script style: `scripts/run_live_10_query_regression.py`

## Overview

Create an offline runner that measures retrieval and answer quality. The runner
is the gate for every later phase.

## Key Insights

- Retrieval can be tested with loaded indexes and stubbed LLM.
- Answer metrics can be optional/integration because local LLM is slow.
- Reports must be machine-readable JSON and readable Markdown.

## Requirements

- Functional:
  - CLI runs golden cases by tag/kb/id.
  - Retrieval mode: search/rerank/context only, no LLM.
  - Answer mode: full `/ask` or direct pipeline, optional integration marker.
  - Metrics: top1_source_hit, top3_source_hit, article_hit, citation_valid,
    must_contain_pass, must_not_contain_pass, not_found_pass, latency.
- Non-functional:
  - CPU-only friendly.
  - Does not rebuild index.
  - Does not mutate app state except normal caches.

## Architecture

```text
scripts/run_rag_accuracy_eval.py
  load catalog
  for case:
    run retrieval
    score evidence
    optionally run answer
  write reports/rag-accuracy-eval-{timestamp}.json.md
```

Use existing `RAGContext`/`AppState` where possible. Keep scoring logic in a
small module if tests need import.

## Related Code Files

- Create: `scripts/run-rag-accuracy-eval.py` or `scripts/run_rag_accuracy_eval.py`
  (follow existing script naming; prefer minimal disruption).
- Create: `core/rag_eval.py` if scoring grows beyond script.
- Create: `tests/test_rag_accuracy_eval_runner.py`
- Create: `plans/.../reports/baseline-rag-accuracy-eval.md` after first run.
- Read: `routes/ask_pipeline.py`, `core/pipeline_executor.py`, `core/search.py`

## Implementation Steps

1. Red test: scorer returns fail when expected article missing.
2. Red test: CLI dry-run validates catalog and writes no report.
3. Implement scoring helpers for source/article/facts.
4. Implement retrieval runner using existing state and `use_reranker`.
5. Add report writer JSON + Markdown summary.
6. Add `--mode retrieval|answer|both`, `--tag`, `--case-id`, `--output-dir`.
7. Capture baseline report before Phase 3 changes.

## Todo List

- [x] Red tests for scorer.
- [x] Red tests for CLI args and dry-run.
- [x] Implement scoring helpers.
- [x] Implement retrieval-only runner.
- [x] Add integration answer mode behind `pytest.mark.integration`.
- [x] Generate baseline report.

## Tests

```bash
pytest tests/test_rag_accuracy_eval_runner.py -v
pytest tests/test_rag_accuracy_golden_schema.py -v
```

Manual/integration:

```bash
python scripts/run_rag_accuracy_eval.py --mode retrieval --output-dir plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports
```

## Success Criteria

- Baseline report exists and includes pass/fail per case.
- Later phases can compare against baseline.
- Retrieval-only mode runs without LLM generation.

## Risk Assessment

- Runner may load heavy models in unit tests. Mitigation: unit tests use fake
  retrieval records; integration marker loads real models.

## Security Considerations

- Reports redact absolute model paths.
- Reports store query and document filenames only; no sensitive full passages.

## Next Steps

Phase 3 uses metrics to prove contextual indexing impact.
