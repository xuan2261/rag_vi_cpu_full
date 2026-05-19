# Journal — gitignore regression masked Phase 04 debug split + N1 print() fix

**Date:** 2026-05-19
**Plan:** `plans/260518-2003-code-review-fixes/`
**Commit:** `3896e05` — fix(debug): anchor gitignore + add missing core/debug/* package
**Status:** completed
**Suite:** 1066 pass + 68 skip (unchanged from 8b74006 baseline)

## What landed

Two issues bundled in one commit:

1. **Critical regression:** `.gitignore` line 43 had unanchored `debug/`. Git's gitignore semantics: a trailing-slash rule with no leading slash matches **any** directory named `debug` at **any** depth. So `core/debug/` (the Phase 04 split package containing `__init__.py`, `dataclasses_models.py`, `safe_eval.py`, `session_manager.py`) was silently ignored. Commit 8b74006 only committed the facade `core/rag_debugger.py` — fresh clone would `ImportError` on `from core.debug.session_manager import RAGDebugger`. Anchored `/index/`, `/debug/`, `/conversation_history/` to top-level only; added the 4 missing files (667 insertions).

2. **N1 follow-up from self-review of 8b74006:** Replaced 9 raw `print()` calls in `core/debug/session_manager.py` with `rag_logger.{info,error,debug}` under `DEBUG_SESSION` category. Phase 01 H10-sec PII redaction now reaches debug session save/load/delete error paths.

## Non-obvious things worth recording

1. **Unanchored gitignore + same-named submodule = silent vanishing.** This is the failure mode behind the regression. The other split packages — `text_pkg`, `validation`, `context_pkg`, `kb_pkg` — got committed cleanly because no top-level dir or gitignore rule shared their names. `core/debug/` collided with the runtime `debug/` artifact dir. Lesson: when adding a new `core/<name>/` package, grep `.gitignore` for `<name>` first. If a runtime dir uses the same name, anchor the existing rule with a leading slash before adding the package.

2. **`git add` does not warn for ignored files.** I ran `git add -A` style staging during the Phase 04 work and got zero indication that 4 files were being silently dropped. `git status` showed clean. The smoke tests passed because the files were on disk locally. The bug only surfaces on a fresh clone or when someone reads `git ls-tree -r HEAD`. Catching this earlier requires an explicit post-split `git ls-tree` audit comparing what's on disk vs what's tracked.

3. **`git check-ignore -v <path>` is the diagnostic.** Once I suspected something was wrong, `git check-ignore -v core/debug/session_manager.py` returned `.gitignore:43:debug/` immediately, exposing the rule and line number. This should be a standard step in any "split package" review: run `git check-ignore -v` on each new file before claiming the split is committed.

4. **Anchored vs unanchored gitignore rules — pick deliberately.** Top-level runtime dirs (`/debug/`, `/index/`, `/conversation_history/`) want anchored rules so they don't accidentally match nested same-named dirs. Pattern files (`*.json`, `*.backup`) intentionally want to match anywhere. Mixing both styles in the same gitignore section is fine, but the absence of a leading slash should be a deliberate "yes, match anywhere" choice — not a default.

5. **Self-review caught C1 (`print()` calls) but missed the gitignore regression.** The self-review checklist walked file size, contracts, and test coverage. It did not walk `git ls-tree -r HEAD | grep <new-package>/` for each split. Adding "verify all new package files are in the tree" to the review template would have caught this in the self-review pass instead of an N1 follow-up session.

## Files touched

- `.gitignore` — anchored 3 rules (`/index/`, `/debug/`, `/conversation_history/`)
- `core/debug/__init__.py` (new — committed)
- `core/debug/dataclasses_models.py` (new — committed)
- `core/debug/safe_eval.py` (new — committed)
- `core/debug/session_manager.py` (new — committed; also includes N1 print() → rag_logger swap)

## Verification

- `git check-ignore -v core/debug/*.py` — no longer ignored (post-fix).
- `git check-ignore -v debug/foo.json index/x.bin conversation_history/y.json` — still ignored (top-level runtime artifacts unchanged).
- `python -c "from core.debug.session_manager import RAGDebugger; from core.rag_debugger import rag_debugger, RAGDebugger as Facade; assert isinstance(rag_debugger, Facade)"` — singleton identity preserved.
- Targeted suites: `tests/test_debug_pii_toggle.py`, `tests/test_rag_logger_keyed_instances.py`, `tests/test_rag_debugger_eager_singleton.py`, `tests/test_rag_debugger_session_uniqueness.py`, `tests/test_refactor_rag_debugger_golden.py` — 22 pass.
- Full suite (excluding `test_load_concurrent.py`, `test_streaming_final_render.py`): 1066 pass + 68 skip + 63 deselected. No regressions vs 8b74006 baseline.

## Pending — explicitly NOT in scope this round

- **Phase 05 Sprint 2-3** (root-cause fixes for the 7 patched questions in `core/answer_patches.py`). Multi-day, multi-PR effort.
- **N2 from self-review:** extract `_finalize_answer()` helper to centralise `sanitize_answer + clean_response_text`.
- **Module-size exemption note cleanup (N3):** remove the "When this file is empty, Phase 04 done" comment from `tests/_data/module_size_exemptions.txt`.
- **Lint rule for module-level `print()`** in production code paths — would have prevented C1 from existing in the first place, but adding a project-wide rule is a separate concern.
