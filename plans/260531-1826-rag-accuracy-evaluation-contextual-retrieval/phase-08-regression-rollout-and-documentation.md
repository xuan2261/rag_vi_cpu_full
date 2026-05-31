---
phase: 08
title: "Regression, Rollout, and Documentation"
status: complete
priority: P1
effort: 1d
dependencies: [phase-01, phase-02, phase-03, phase-04, phase-05, phase-06, phase-07]
---

# Regression, Rollout, and Documentation

## Context Links

- Docs: `docs/system-architecture.md`, `docs/codebase-summary.md`,
  `docs/project-roadmap.md`, `docs/CHANGELOG.md`
- Tests: `pytest.ini`, `tests/`
- Plan reports: `plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports/`

## Overview

Finalize rollout with full regression, feature flag guidance, docs updates, and
clear rollback instructions.

## Key Insights

- RAG changes can pass unit tests while answer quality regresses.
- Docs must distinguish default production path vs optional experimental path.

## Requirements

- Functional:
  - Run targeted tests from all phases.
  - Run full suite if feasible.
  - Run retrieval eval and answer smoke eval.
  - Update architecture/docs/changelog/roadmap.
  - Write completion report with before/after metrics.
- Non-functional:
  - Rollback via config flags documented.
  - No confidential data in reports.

## Architecture

```text
phase reports -> final eval summary -> docs update -> changelog/roadmap
```

## Related Code Files

- Modify: `docs/system-architecture.md`
- Modify: `docs/codebase-summary.md`
- Modify: `docs/project-roadmap.md`
- Modify: `docs/CHANGELOG.md`
- Create: `plans/.../reports/final-rag-accuracy-upgrade-report.md`

## Implementation Steps

1. Run phase-specific tests.
2. Run eval runner against baseline and current.
3. Run full `pytest tests/ -v` if environment supports it.
4. Update docs with new flags, eval process, and rollout notes.
5. Update changelog and roadmap.
6. Write final report: metrics, failures, rollback, follow-up.

## Todo List

- [x] Run all targeted tests.
- [x] Run retrieval eval.
- [x] Run answer smoke eval dry-run; live endpoint unavailable.
- [x] Run full test suite.
- [x] Update docs.
- [x] Write final report.

## Validation Report

- [Final RAG Accuracy Upgrade Report](./reports/final-rag-accuracy-upgrade-report.md)

## Tests

```bash
pytest tests/test_rag_accuracy_golden_schema.py tests/test_rag_accuracy_eval_runner.py -v
pytest tests/test_contextual_indexing.py tests/test_retrieval_confidence_retry.py -v
pytest tests/test_selective_query_expansion.py tests/test_crag_lite_validator_feedback.py -v
pytest tests/ -v
python scripts/run_rag_accuracy_eval.py --mode retrieval --output-dir plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports
```

## Success Criteria

- Full or documented test run.
- Before/after metrics show no regression and target improvements.
- Docs updated.
- Rollback flags documented.

## Risk Assessment

- Full suite may be slow/heavy. Mitigation: run targeted first; document full
  suite blocker if model/index unavailable.

## Security Considerations

- Scrub reports for absolute paths and sensitive content.

## Next Steps

Implementation complete. If LightRAG gate says yes, create separate plan.
