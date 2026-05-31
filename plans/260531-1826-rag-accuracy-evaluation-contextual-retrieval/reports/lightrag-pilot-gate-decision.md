# LightRAG Pilot Gate Decision

Date: 2026-05-31

Source eval: `rag-accuracy-eval-260531-194038.json`
Decision: **GO** (`pilot_recommended`)

## Gate

- Graph-relevant tags: `relation`, `multi-hop`, `comparison`,
  `cross-document`, `cross-document-comparison`
- Graph-relevant cases: 3
- Graph-relevant failures: 2
- Failure threshold: 2
- Failed case IDs: `starter_lecturer_time`, `senior_lecturer_rank`

## Outcome

- A LightRAG pilot is justified by the gate, but not started in this phase
  without explicit approval.
- Production `/ask` path remains unchanged.
- If approved later, keep pilot isolated under `experiments/lightrag_pilot/`
  and compare against the same golden eval metrics before any integration.

## Verification

- `pytest tests/test_lightrag_pilot_gate.py -v` -> 3 passed.
- `py_compile` passed for `experiments/lightrag_pilot/*` and
  `tests/test_lightrag_pilot_gate.py`.

## Unresolved Questions

- Awaiting explicit user approval before implementing any LightRAG pilot beyond
  the decision gate.
