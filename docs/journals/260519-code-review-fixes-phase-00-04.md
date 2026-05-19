# 260519 — Code review fixes Phase 00-04 landed (with a gitignore scare)

**Commits:** `8b74006` (bundled Phase 00-04 + Phase 05 Sprint 1) → `0a1f8c7` (self-review) → `3896e05` (gitignore + N1) → `ae8458d` (docs) → `b0c0ad1` (plan sync-back)
**Plan:** [`plans/260518-2003-code-review-fixes/`](../../plans/260518-2003-code-review-fixes/)
**Suite:** 1066 pass + 68 skip + 63 deselected.

## What landed

Six oversized modules split into facade + package layout, security & correctness phases hardened, multi-worker SQLite shared store with per-table durability, Phase 05 acceptance-test scaffolding for `core/answer_patches.py`. Public surface unchanged thanks to facade re-exports + explicit `__all__` lists.

| Original | New facade LOC | Submodule package |
|---|---|---|
| `core/text_processing.py` (~1057) | 75 | `core/text_pkg/{basics, internals, streaming_orchestrator, clean_response}` |
| `core/rag_debugger.py` (~707) | 39 | `core/debug/{dataclasses_models, safe_eval, session_manager}` |
| `core/response_validator.py` (~430) | 56 | `core/validation/{citation_check, hallucination_check, response_validator_core, retry_orchestrator}` |
| `core/context.py` (~576) | 42 | `core/context_pkg/{intent_filter, dedup, citation_validator, compression, formatter}` |
| `core/kb_manager.py` (~597) | 62 | `core/kb_pkg/{models, manager_core, crud, legacy_migration, statistics}` (mixin composition) |
| `routes/ask.py` (~888) | 588 | `routes/ask_pipeline.py` (242), `routes/ask_session_endpoints.py` (138) |

## Two non-obvious lessons

1. **Unanchored gitignore + same-named submodule = silent vanishing.** Line 43 had `debug/` (no leading slash). Phase 04 created `core/debug/` for the rag_debugger split. Result: 4 files (`__init__`, `dataclasses_models`, `safe_eval`, `session_manager`) on disk locally, none in the tree. Smoke tests passed; fresh clone would `ImportError`. Caught only by the post-commit self-review when chasing N1. Diagnostic: `git check-ignore -v <path>`. New checklist item: when adding a new `core/<name>/` package, grep `.gitignore` for `<name>` first; if a runtime artifact dir uses the same name, anchor the rule before adding the package.

2. **`mock.patch` boundaries dictate submodule design.** `tests/test_context_dedup.py` patches `core.context.detect_role_rank_from_chunk`. After splitting `dedup` into its own submodule, direct imports broke the patch. Fix: in `dedup.py`, call via `from core import context as _ctx; _ctx.detect_role_rank_from_chunk(...)` indirection, with the symbol re-exported from the facade. Patches stick because they live on the facade attribute, not the submodule reference.

## Reference

Detailed plan-internal journals (full lessons, verification commands, file-by-file evidence):
- [`journal-260519-phase-04-module-size-splits-completion.md`](../../plans/260518-2003-code-review-fixes/journal-260519-phase-04-module-size-splits-completion.md) — 7 lessons from the split itself
- [`journal-260519-gitignore-debug-package-regression.md`](../../plans/260518-2003-code-review-fixes/journal-260519-gitignore-debug-package-regression.md) — gitignore post-mortem
- [`code-review-260519-commit-8b74006-self-review.md`](../../plans/260518-2003-code-review-fixes/code-review-260519-commit-8b74006-self-review.md) — APPROVED-WITH-CONCERNS
- [`pm-260519-1340-phase-04-syncback-and-followups.md`](../../plans/reports/pm-260519-1340-phase-04-syncback-and-followups.md) — PM sync-back report
