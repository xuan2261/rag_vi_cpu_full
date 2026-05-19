# Journal — Phase 04 module-size splits complete

**Date:** 2026-05-19
**Plan:** `plans/260518-2003-code-review-fixes/`
**Phase:** 04 — Refactor Oversized Modules
**Status:** completed
**Suite:** 1066 pass + 68 skip (1 environmental fail in `test_streaming_final_render` unrelated to splits — depends on local `debug/` artifacts)

## What landed

Six oversized modules converted to facade-plus-package layout. Original module names preserved as thin re-export shims; implementation moved into submodules. All `__all__` lists explicit. Public surface unchanged.

| Original | New facade LOC | Submodule package |
|---|---|---|
| `core/text_processing.py` (~1057) | 75 | `core/text_pkg/{basics, internals, streaming_orchestrator, clean_response}` |
| `core/rag_debugger.py` (~707) | 39 | `core/debug/{dataclasses_models, safe_eval, session_manager}` |
| `core/response_validator.py` (~430) | 56 | `core/validation/{citation_check, hallucination_check, response_validator_core, retry_orchestrator}` |
| `core/context.py` (~576) | 42 | `core/context_pkg/{intent_filter, dedup, citation_validator, compression, formatter}` |
| `core/kb_manager.py` (~597) | 62 | `core/kb_pkg/{models, manager_core, crud, legacy_migration, statistics}` (mixin composition) |
| `routes/ask.py` (~888) | 588 | `routes/ask_pipeline.py` (242), `routes/ask_session_endpoints.py` (138) |

## Non-obvious things worth recording

1. **Eager rag_debugger singleton must stay at facade level.** The H3-refac contract says `rag_debugger = RAGDebugger()` must be eager. Moving the singleton into the submodule and re-importing it would lose that guarantee on cold-start re-imports. Facade module declares it explicitly.

2. **`mock.patch` boundaries dictated submodule design.** `tests/test_context_dedup.py` patches `core.context.detect_role_rank_from_chunk`. After splitting `dedup` into `core/context_pkg/dedup.py`, direct imports broke the patch. Fix: in `dedup.py`, call via `from core import context as _ctx; _ctx.detect_role_rank_from_chunk(...)` indirection. Facade re-exports the symbol so patches stick.

3. **Singleton reset registry must point at the new home.** `tests/conftest.py` had `("core.response_validator", None, "_validator")`; after the split the singleton lives at `core.validation.response_validator_core._validator`. Forgot once → `test_singleton_reset_after_fixture` failed. Worth a checklist item: any module split that hosted a singleton must update conftest's `SINGLETON_RESET_REGISTRY`.

4. **Auto-generated backward-compat test catches private-helper losses.** `tests/test_backward_compat_auto.py` walks all test imports and asserts each one resolves. After the `routes/ask.py` split, four private symbols (`INSTITUTION_LABEL_ALLOWLIST`, `_strip_think_blocks`, `_build_institution_headers`, `ClassifyRequest`) had test references and broke. Fix: re-export them from the facade. Anything tested by name must be re-exported, even leading-underscore helpers — patch catalogs walk by attribute lookup.

5. **Module size test has staleness assertion in both directions.** `routes/ask_pipeline.py` ended up at 242 LOC (under the 250 threshold), so adding it to the exemptions allowlist is rejected by `test_exempted_modules_actually_oversized`. The exemption file is for files that need shrinking, not files that fit. Lesson: only add to allowlist when LOC > threshold.

6. **Streaming render test is environmental, not a regression.** `test_latest_debug_sessions_cover_regression_queries` reads `debug/*.json` files and asserts a known set of Vietnamese queries was logged. It's a smoke test for local dev runs, not a code regression. Reported failure shouldn't gate Phase 04 sign-off.

7. **Heredoc + UTF-8 + Vietnamese + bash on Windows is a minefield.** Multiple attempts to rewrite `routes/ask.py` via `cat > file << EOF` and `python << EOF` failed on quote/escape parsing. Targeted Edit tool calls (small surgical replacements within the existing file) were the only reliable path. Avoid full-file heredoc rewrites of files containing diacritics + curly braces + f-strings.

## Test command for next person

```bash
pytest tests/ --tb=line -q --ignore=tests/test_load_concurrent.py --ignore=tests/test_streaming_final_render.py
# Expect: 1066 passed, 68 skipped
```

## Pending — explicitly NOT in scope this round

- **Phase 05 Sprint 2-3** (root-cause fixes for the 7 patched questions in `core/answer_patches.py`). Requires real LLM, per-question diagnosis, NxN regression matrix per PR, ≥4 of 7 deletion gate. Multi-day, multi-PR effort. Task #1 stays pending.
- **Phase 03 load test** (4 workers × 100 concurrent /ask, p95 ≤ 2s, error ≤ 1%). Manual run, not CI.

## Reference

- Plan files updated: `plan.md`, `phase-04-refactor-oversized-modules.md`
- CHANGELOG updated: `docs/CHANGELOG.md` Unreleased section
- Codebase summary updated: `docs/codebase-summary.md`
- Module size exemptions trimmed: `tests/_data/module_size_exemptions.txt`
