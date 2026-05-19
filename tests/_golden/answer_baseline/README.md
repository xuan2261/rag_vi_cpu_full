# Answer-baseline golden snapshots

Captured ONCE at start of Phase 05 Sprint 1 with **all answer patches
disabled**. Frozen on disk so Sprint 2 PRs always compare LLM output
against the same pre-fix reference, not against each other (which would
let Engineer A's prompt change pollute Engineer B's baseline — H2-refac).

Capture command:

```bash
pytest tests/test_answer_patches_acceptance.py::TestAnswerPatchesBaselineCapture \
    -m integration -v
git add tests/_golden/answer_baseline/
git commit -m "test: capture answer baseline pre-fix (Phase 05 Sprint 1)"
```

Each `<question_id>.json` holds an array of `{variant, answer, citations}`
objects, one per question variant in `tests/_fixtures/patched-questions-catalog.py`.
