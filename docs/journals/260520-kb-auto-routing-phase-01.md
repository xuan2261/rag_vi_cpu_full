# 260520 — KB auto-routing Phase 1 (descriptor schema) landed

**Plan:** [`plans/260519-2145-kb-auto-routing/`](../../plans/260519-2145-kb-auto-routing/)
**Phase:** 1 of 10 (foundation — unblocks every other phase)
**Suite:** 1098 pass + 1 pre-existing fail (`test_latest_debug_sessions_cover_regression_queries`, fails on master too) + 69 skip.
**Mode:** TDD — tests written and red before each impl step (3 cycles).

## What landed

Descriptor schema foundation for KB auto-routing. End-user "tôi không biết câu hỏi này thuộc KB nào" → bot tự chọn — Phase 1 only adds the schema + CRUD; routing module itself is Phase 3.

| File | LOC | Purpose |
|---|---|---|
| `core/kb_pkg/models.py` | +20 | 5 new descriptor fields on `KBMetadata` + `can_go_live()` + `GO_LIVE_MIN_SAMPLE_QUERIES=8` |
| `core/kb_pkg/descriptor_crud.py` (new) | 114 | `KBDescriptorCrudMixin` — atomic write-temp-rename per mutation |
| `core/kb_descriptor.py` (new) | 95 | `DescriptorBuilder` static utility (text + validate + model hash) |
| `core/kb_manager.py` | +1 line | mixin chain extended |
| `tests/test_kb_descriptor_schema.py` (new) | 188 | 12 tests |
| `tests/test_kb_descriptor_builder.py` (new) | 147 | 10 tests |
| `scripts/migrate-kb-add-descriptor-fields.py` (new) | 91 | one-shot idempotent backfill |

22/22 new tests pass. Real `chucdanh` + `daotao` migrated cleanly; re-run shows `skipped=2` (idempotent).

## Three non-obvious lessons

1. **Plan claimed "6 new fields including `embedding_model_hash`" — that field already existed.** It's been on `KBMetadata` since the FAISS staleness work. Adding a parallel descriptor-only field would create a dual-source-of-truth: which hash decides whether the descriptor needs re-embedding? I added 5 truly new fields and reused the existing one (`get_descriptor()` exposes it). Code reviewer approved. Lesson: when a plan lists fields to add, grep first — sometimes it's already there.

2. **Module-size limit caught the regression that `--tdd` could not.** All 22 new tests passed, but full regression flagged `core/kb_pkg/crud.py: 281 LOC > 250` — my descriptor methods pushed it over the budget. Fix matched the existing Phase-04 split pattern: extract descriptor CRUD into `KBDescriptorCrudMixin` in its own file, add it to the facade's mixin chain. Lesson: TDD covers behavior; size-limit tests cover *how* it's organized. Both gates needed.

3. **Plan's Step 7 fixture migration was misplaced.** Plan said "rename `kb='default'` → `kb='test_default'` in 5 test files" as part of Phase 1. But in Phase 1 those tests still pass — they pass `'default'` as a string parameter, not as a real KB lookup. The rename only matters in Phase 9, when `/ask`'s default flips from `'default'` to `'auto'`. I deferred and propagated the deferral note into `phase-09-integration-into-ask.md`. Lesson: plan steps that touch unrelated files often belong to the phase that consumes them.

## Deferred to later phases (recorded so it isn't forgotten)

- Test fixture rename `kb='default'` → `kb='test_default'` in `test_analytics_sqlite_buffer`, `test_debug_pii_toggle`, `test_info_disclosure_endpoints`, `test_refactor_rag_debugger_golden`, `test_ask_validation`, `test_langchain_adapter` → **Phase 9** (when `/ask` default flips to `'auto'`).
- `_save_metadata` does not `fsync` before atomic rename. Fine for descriptor metadata (rebuilds cheaply); revisit if descriptor data ever holds work that can't be reconstructed.
- `DescriptorBuilder.compute_embedding_model_hash` and `KBManagerBase._calculate_model_hash` independently mirror the same hashing strategy. If one ever changes, descriptor staleness checks silently diverge from FAISS staleness checks. Extract to a shared helper if a third caller appears.

## Validation log

- 12 schema tests passed after impl.
- 10 builder tests passed after impl.
- Module-size limit test failed → split → passed.
- Regression: 1098 pass, 1 pre-existing fail (verified pre-existing via `git stash`), 0 new failures.
- Migration script smoke-tested on `chucdanh` + `daotao`, confirmed idempotent on re-run.
- `code-reviewer` agent: DONE — all 8 acceptance criteria PASS, 3 flagged decisions all approved.

## Next up

Phase 2 (LLM-assisted sample generator) and Phase 3 (core router with 3-zone confidence) both unblock from Phase 1. Phase 3 is the critical-path P1 — start there next session unless we want sample-data first.
