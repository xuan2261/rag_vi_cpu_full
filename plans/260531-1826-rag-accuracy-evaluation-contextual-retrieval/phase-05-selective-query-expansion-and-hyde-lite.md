---
phase: 05
title: "Selective Query Expansion and HyDE Lite"
status: complete
priority: P2
effort: 1.5d
dependencies: [phase-04]
---

# Selective Query Expansion and HyDE Lite

## Context Links

- Query expansion: `core/query.py`
- RRF/query variants: `core/rrf_fusion.py`
- Prompt safety: `core/prompt_safety.py`
- Cache: `core/cache.py`

## Overview

Add controlled query expansion/HyDE for hard cases only. Do not run it globally.

## Key Insights

- Existing `expand_query` is rule-based and legal-specific.
- Existing RRF can run variants; this phase makes activation selective and safer.
- HyDE output must never be shown as answer evidence.

## Requirements

- Functional:
  - Trigger only when query is complex or Phase 4 confidence is low.
  - Generate max 1-2 variants.
  - Rule-based variants first; optional local LLM HyDE behind flag.
  - Escape user query and generated variants.
  - Cache variants by normalized query + model/profile.
  - Eval records whether expansion was used.
- Non-functional:
  - Default safe mode: rule-based only.
  - Local LLM HyDE off by default.

## Architecture

```text
query -> initial retrieval
low confidence -> expansion selector
  rules -> variants -> RRF/hybrid search
  optional local HyDE -> synthetic search text only
```

## Related Code Files

- Modify: `core/query.py`
- Modify: `core/rrf_fusion.py` if variant generation reused
- Modify: `routes/ask_pipeline.py`
- Modify: `core/config_values.py`
- Create: `tests/test_selective_query_expansion.py`

## Implementation Steps

1. Red test: simple high-confidence query does not call expansion.
2. Red test: low-confidence complex query calls expansion once.
3. Red test: generated variant with prompt delimiter is escaped/blocked.
4. Implement trigger helper.
5. Implement variant cache.
6. Wire rule-based expansion into retry path.
7. Add optional HyDE interface but keep disabled unless explicitly enabled.

## Todo List

- [x] Red no-expansion test.
- [x] Red expansion-trigger test.
- [x] Red prompt-safety test.
- [x] Implement cache.
- [x] Wire into retry path.
- [x] Run eval with expansion enabled/disabled.

## Tests

```bash
pytest tests/test_selective_query_expansion.py -v
pytest tests/test_rrf_fusion.py tests/test_search.py -v
python scripts/run_rag_accuracy_eval.py --mode retrieval --tag paraphrase --output-dir plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports
```

## Success Criteria

- Paraphrase/typo cases improve.
- Exact legal cases do not regress.
- Expansion usage visible in report.

## Validation

- Focused tests:
  - `pytest tests/test_selective_query_expansion.py tests/test_retrieval_confidence_retry.py tests/test_rag_accuracy_eval_runner.py -v`
    -> 22 passed.
- Regression:
  - `pytest tests/test_selective_query_expansion.py tests/test_retrieval_confidence_retry.py tests/test_rag_accuracy_eval_runner.py tests/test_rrf_fusion.py tests/test_search.py tests/test_retrieval.py -v`
    -> 94 passed.
- Eval:
  - `python scripts/run_rag_accuracy_eval.py --mode retrieval --tag paraphrase --output-dir ...`
    -> report `reports/rag-accuracy-eval-260531-200243.json`, 1 case,
    `errors=0`, `article_hit=1.0`, `query_expansion_count=0` with flags default-off.
- Compile:
  - `py_compile` passed for `core/query.py`, `routes/ask_pipeline.py`,
    `routes/ask.py`, `routes/ask_streaming_handler.py`, config/eval files,
    and new tests.
- Review:
  - Phase 5 reviewer concerns addressed: no false not-found on usable original
    context, normalized cache key includes profile/model, no public HyDE flag
    without consumer, no empty public `query_expansion` field when unused.

## Risk Assessment

- HyDE hallucinated assumptions can pull wrong docs. Mitigation: off by default,
  search-only, never answer evidence, confidence comparison before accept.

## Security Considerations

- Generated queries must pass prompt delimiter sanitizer.
- Cache must not store raw secrets if user query accidentally includes them;
  follow existing cache privacy norms.

## Next Steps

Phase 6 uses validator signals to decide retry/fallback after generation.
