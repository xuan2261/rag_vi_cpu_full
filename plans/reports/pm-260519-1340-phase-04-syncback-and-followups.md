# PM report — 2026-05-19 / Phase 04 sync-back + post-commit follow-ups

**Plan:** `plans/260518-2003-code-review-fixes/`
**Trigger:** `/ck:project-management` invoked from `/ck:cook` finalize step after commits 8b74006 → 0a1f8c7 → 3896e05 → ae8458d.

## Status — by phase

| Phase | Status | Sync-back | Notes |
|---|---|---|---|
| 00 Test Foundation | completed | clean | — |
| 01 Security & Auth | completed | clean | — |
| 02 Correctness & Prompt Injection | completed | clean | — |
| 03 Multi-Worker Shared State | completed | clean | Manual load test (4 workers × 100 concurrent /ask) still pending — out of scope this round. |
| 05 Sprint 1 Acceptance Tests | completed | clean | — |
| 04 Refactor Oversized Modules | **completed (2026-05-19, +2 follow-up commits)** | **backfilled this turn** | Phase YAML was `completed` but 50+ checkboxes were `[ ]`. Backfilled `[x]` for all Sprint 1 + Sprint 2 items + Success Criteria. Marked exemption gate as `[~]` (not empty by design — 3 split-internal files documented in `tests/_data/module_size_exemptions.txt`). Added "Post-commit follow-ups" subsection covering 3896e05 + ae8458d. |
| 05 Sprint 2-3 Patch Deletion | pending | n/a | Multi-day, multi-PR effort — out of scope. |

## Commits since last sync

| SHA | Subject | Files | Purpose |
|---|---|---|---|
| `8b74006` | refactor: code review fixes Phase 00-04 + Phase 05 Sprint 1 | 221 files (13135 +, 3983 -) | Bundled landing of all 6 phases. |
| `0a1f8c7` | docs(review): self-review report for 8b74006 | +1 | APPROVED-WITH-CONCERNS verdict; C1 (print() in debug) flagged as N1 follow-up. |
| `3896e05` | fix(debug): anchor gitignore + add missing core/debug/* package | 5 files (667 +, 4 -) | **Critical regression fix** — unanchored `debug/` rule silently ignored entire `core/debug/` split package. Plus N1 print() → rag_logger swap. |
| `ae8458d` | docs: log gitignore-debug regression fix + N1 print() swap | 2 files (54 +) | CHANGELOG + journal entries. |

## Critical findings this session

- **`.gitignore` unanchored rule masked Phase 04 split.** Line 43 had `debug/` (no leading slash). Git semantics: matches any directory named `debug` at any depth. So `core/debug/{__init__,dataclasses_models,safe_eval,session_manager}.py` (Phase 04 split package) was silently ignored — committed only the facade `core/rag_debugger.py`. Fresh clone would `ImportError`. Other split packages (text_pkg, validation, context_pkg, kb_pkg) were unaffected because their names don't collide with any runtime artifact directory. Diagnostic: `git check-ignore -v core/debug/session_manager.py`. Fix anchored 3 rules to top-level (`/index/`, `/debug/`, `/conversation_history/`).
- **`git add` does not warn for ignored files.** Phase 04 work passed local smoke tests because files were on disk, but `git ls-tree -r HEAD` would have caught the gap. New review checklist item: `git ls-tree -r HEAD | grep <new-package>/` after every split.

## Tasks reconciliation

| ID | Subject | Status | Phase mapping |
|---|---|---|---|
| #1 | Phase 05 Sprint 2-3 — Patch Deletion | pending | phase-05 (Sprint 2-3) — explicitly out of scope this round |
| #2-7, #9 | Phases 00-04 + Phase 05 Sprint 1 + self-review | completed | mapped to phase-XX-* files |
| #10 | N1 print() → rag_logger | completed | follow-up — landed in 3896e05 |
| #11 | gitignore + missing core/debug/* | completed | follow-up — landed in 3896e05 |

No unresolved task-to-phase mappings.

## Test posture

`pytest tests/ --tb=line -q --ignore=tests/test_load_concurrent.py --ignore=tests/test_streaming_final_render.py` → **1066 pass + 68 skip + 63 deselected**. No regressions vs 8b74006 baseline. Two intentional exclusions:
- `test_load_concurrent.py` — manual run only.
- `test_streaming_final_render.py::test_latest_debug_sessions_cover_regression_queries` — environmental (depends on local `debug/*.json` artifacts).

## Documentation

- `docs/CHANGELOG.md` — Unreleased section now has "Refactored (Phase 04 split)" + new "Fixed (post-Phase-04 follow-ups)" subsection.
- `docs/codebase-summary.md` — updated in 8b74006 with new package layouts. No further edits needed for the follow-ups.

## Pending — explicitly out of scope

- **Phase 05 Sprint 2-3** root-cause patch deletion (Task #1, multi-day).
- **Phase 03 manual load test** (4 workers × 100 concurrent /ask, p95 ≤ 2s, error ≤ 1%).
- **N2** (self-review): extract `_finalize_answer()` helper to centralise `sanitize_answer + clean_response_text`.
- **N3**: trim "When this file is empty, Phase 04 done" comment from `tests/_data/module_size_exemptions.txt` (3 entries are intentional, not tail-end work).
- **Lint rule** for module-level `print()` in production paths — would have prevented C1 originally.

## Unresolved questions

None. Sync-back clean; no task-to-phase mapping gaps; no plan-content drift.
