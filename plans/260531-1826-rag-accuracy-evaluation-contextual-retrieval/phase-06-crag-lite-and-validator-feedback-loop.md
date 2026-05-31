---
phase: 06
title: "CRAG Lite and Validator Feedback Loop"
status: complete
priority: P2
effort: 1d
dependencies: [phase-04, phase-05]
---

# CRAG Lite and Validator Feedback Loop

## Context Links

- CRAG existing module: `core/crag_evaluation.py`
- Validator: `core/validation/*`
- Streaming final validation: `routes/ask_streaming_handler.py`
- Ask pipeline: `routes/ask.py`, `routes/ask_pipeline.py`

## Overview

Use validator/CRAG-lite signals to retry or fallback safely. Do not implement
full Self-RAG. Keep deterministic and bounded.

## Key Insights

- Repo already has citation and groundedness checks.
- Need cleaner feedback between retrieval quality and generation validation.
- Streaming and sync paths must behave consistently.

## Requirements

- Functional:
  - If answer lacks valid citation while context had citations, retry generation
    once with stricter prompt or fallback answer.
  - If answer references article not in context, fallback or retry.
  - If validator says high hallucination/ungrounded, do not return confident answer.
  - Eval runner records validator outcomes.
- Non-functional:
  - No unbounded retry loops.
  - Same behavior sync and stream.

## Architecture

```text
context -> LLM -> clean answer -> validator
  valid: return
  citation/groundedness fail: one retry or fallback
  still fail: not-found/insufficient-evidence answer
```

## Related Code Files

- Modify: `core/validation/retry_orchestrator.py`
- Modify: `core/validation/response_validator_core.py` if needed
- Modify: `routes/ask.py`, `routes/ask_streaming_handler.py`
- Create: `tests/test_crag_lite_validator_feedback.py`

## Implementation Steps

1. Red test: out-of-context article reference triggers invalid/fallback path.
2. Red test: not-found answer exempt from missing citation.
3. Red test: streaming path invokes same validation contract as sync.
4. Implement validation outcome enum/reason if needed.
5. Wire retrieval retry result into validator metadata.
6. Add report fields in eval runner.

## Todo List

- [x] Red citation/article mismatch test.
- [x] Red groundedness fallback test.
- [x] Red sync/stream parity test.
- [x] Implement bounded feedback.
- [x] Run answer-mode eval dry-run on small subset.

## Validation Report

- [CRAG Lite Validator Feedback Validation](./reports/crag-lite-validator-feedback-validation.md)

## Tests

```bash
pytest tests/test_crag_lite_validator_feedback.py -v
pytest tests/test_response_validator.py tests/test_streaming_final_render.py -v
python scripts/run_rag_accuracy_eval.py --mode answer --tag smoke --output-dir plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports
```

## Success Criteria

- Hallucinated/out-of-context citations blocked.
- Not-found answers remain valid.
- Sync and stream validation agree.

## Risk Assessment

- Over-strict validator can suppress valid answers. Mitigation: use golden eval,
  allow not-found only when context confidence low or citation mismatch severe.

## Security Considerations

- Fallback messages generic; no internal score/path leakage.

## Next Steps

Phase 7 gates any LightRAG pilot on measured remaining failures.
