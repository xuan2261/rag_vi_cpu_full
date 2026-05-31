---
phase: 07
title: "LightRAG Pilot Gate"
status: complete
priority: P3
effort: 0.5-1d design gate, 2d pilot if approved
dependencies: [phase-02, phase-06]
---

# LightRAG Pilot Gate

## Context Links

- Existing graph experiment: `experiments/legal_graph/legal_graph.py`
- Prior analysis: `docs/analysis/rag-variants-analysis.md`
- LightRAG reference: https://arxiv.org/abs/2410.05779

## Overview

Do not integrate LightRAG by default. Define a gate and optional experiment
only if golden eval proves relation/multi-hop failures remain.

## Key Insights

- Full graph pipeline is likely too heavy for CPU-only if used globally.
- Legal docs may be solved by article/context metadata without graph.
- Pilot should live in `experiments/`, not production path, until proven.

## Requirements

- Functional:
  - Identify eval failure tags that justify graph pilot: relation, multi-hop,
    cross-document comparison.
  - Add decision report template.
  - If approved: pilot one KB with offline extraction and compare metrics.
- Non-functional:
  - No production dependency on LightRAG.
  - No new heavy dependency without explicit approval.

## Architecture

```text
golden eval residual failures
  if relation failures >= threshold:
    create experiment under experiments/lightrag_pilot/
  else:
    document rejection and stop
```

## Related Code Files

- Create: `plans/.../reports/lightrag-pilot-gate-decision.md`
- Optional create: `experiments/lightrag_pilot/*`
- Create: `tests/test_lightrag_pilot_gate.py`
- Do not modify live `/ask` path in this phase.

## Implementation Steps

1. Red test: gate rejects pilot when failure threshold not met.
2. Red test: gate recommends pilot when relation-tag failures exceed threshold.
3. Implement pure decision helper or report script.
4. Write decision report from Phase 6 eval.
5. Only if approved, create experiment plan; do not wire production.

## Todo List

- [x] Red gate tests.
- [x] Implement gate helper/report.
- [x] Produce decision report.
- [x] Stop unless user approves pilot.

## Validation Report

- [LightRAG Pilot Gate Decision](./reports/lightrag-pilot-gate-decision.md)

## Tests

```bash
pytest tests/test_lightrag_pilot_gate.py -v
```

## Success Criteria

- Clear go/no-go decision.
- No production code depends on LightRAG.
- Pilot has measurable target if started.

## Risk Assessment

- Scope creep. Mitigation: gate phase can end with "no pilot".

## Security Considerations

- Experiment must not copy confidential data outside repo.
- Generated graph artifacts stay under ignored/controlled experiment paths.

## Next Steps

Phase 8 finalizes rollout and docs for accepted production changes.
