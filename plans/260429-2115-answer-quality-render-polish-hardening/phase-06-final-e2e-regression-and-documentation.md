# Phase 06: Final E2E Regression and Documentation

## Context Links

- Plan: [plan.md](./plan.md)
- Red-team review: [reports/red-team-review.md](./reports/red-team-review.md)
- Validation notes: [reports/validation-notes.md](./reports/validation-notes.md)
- Existing acceptance reports: `../260429-1735-qwen3-answer-quality-regression-hardening/reports/`

## Overview

- Priority: High
- Status: In Progress
- Goal: Prove the full polish pass works in tests, live regression, browser render, and documentation.

## Key Insights

- Previous plan already proved 10-query regression can pass.
- This follow-up must prove visual structure improvements, not just absence of placeholders.
- Documentation impact is likely minor but changelog/report should record behavior change.

## Requirements

- Run compile/syntax checks for changed Python/JS.
- Run targeted tests per changed area.
- Run full pytest before completion claim.
- Restart server, hard reload, run 10-query live regression, save JSON/MD report.
- Capture new MHTML and run browser DOM verification.
- Update changelog or plan report with final evidence.

## Architecture

Acceptance artifacts should be plan-scoped:

```text
plans/260429-2115-answer-quality-render-polish-hardening/reports/
├── live-e2e-stream-results-260429-final.json
├── live-e2e-stream-results-260429-final.md
├── browser-render-verification-260429-final.md
└── browser-render-capture-260429-final.mhtml
```

## Related Code Files

- Modify if needed: `docs/CHANGELOG.md` or `docs/project-roadmap.md`
- Create reports under this plan only
- Do not commit unless user explicitly asks

## Implementation Steps

1. Run Python compile for changed Python files.
2. Run JS syntax test via existing pytest or `node --check` extraction.
3. Run targeted tests:
   - `tests/test_streaming_final_render.py`
   - `tests/test_quality_fixes_r3.py`
   - `tests/test_search.py`
4. Run full tests: `python -m pytest tests -q`.
5. Restart server on test port and run 10-query regression.
6. Capture MHTML after hard reload.
7. Run browser DOM verification and assert improved query 1/3 structure.
8. Write final implementation report and update docs if behavior changed user-facing UI.

## Todo List

- [x] Run Python compile checks.
- [x] Run targeted tests.
- [x] Run full pytest.
- [x] Run live 10-query regression.
- [ ] Capture and verify MHTML.
- [x] Record validation evidence in plan files.
- [x] Update docs/changelog if needed.
- [x] Complete code review re-check.

## Validation Evidence Recorded

- Python compile passed for changed Python files.
- Targeted pytest passed: `75 passed, 1 skipped`.
- Full pytest passed: `495 passed, 2 skipped`.
- Code review re-check found no blockers.
- Live `/ask/stream` regression passed on `http://127.0.0.1:8008`: `10/10` completed, `0` failures.
- Live regression reports saved:
  - `reports/live-e2e-stream-results-260430-final.json`
  - `reports/live-e2e-stream-results-260430-final.md`

## Remaining Gates

- Browser/MHTML capture and verification not recorded in this sync.

## Phase Tests

```bash
python -m py_compile core\query.py core\text_processing.py routes\ask.py routes\ask_streaming_handler.py
python -m pytest tests/test_streaming_final_render.py tests/test_quality_fixes_r3.py tests/test_search.py -q
python -m pytest tests -q
```

Live/browser acceptance commands depend on existing local scripts. If no script exists, use the same procedure that generated the previous reports under `260429-1735-qwen3-answer-quality-regression-hardening/reports/`.

## Success Criteria

- All changed-code tests pass.
- Full suite passes.
- Live 10-query regression has 0 placeholder/prompt-copy/citation-label/replacement-char/out-of-range failures.
- Browser verification has 10 assistant bubbles, 0 failures, query 1 section headings, query 3 split conditions, no nested highlights.
- Reports saved in this plan directory.

## Risk Assessment

- Risk: live LLM outputs vary. Mitigation: tests are deterministic; live run is acceptance evidence, not sole proof.
- Risk: full suite slow. Mitigation: run targeted tests first, full suite before completion.

## Security Considerations

- Do not include secrets or model paths beyond existing local artifact conventions.
- Keep MHTML/report artifacts local unless user asks to commit.

## Next Steps

- If all gates pass, ask user whether to implement commit/PR flow.
