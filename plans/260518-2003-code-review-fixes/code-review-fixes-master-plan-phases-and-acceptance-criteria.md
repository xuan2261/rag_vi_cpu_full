# Code Review Fixes — Master Plan (TDD-first, post-red-team)

**Created:** 2026-05-18 20:03
**Updated:** 2026-05-18 — re-planned with `/ck:plan --deep --tdd`
**Revised:** 2026-05-18 22:30 — post red-team adversarial review (3 reviewers, 26 P0/P1 + 8 cross-phase contradictions)
**Trigger:** Full codebase audit (4 parallel reviewers, 32 Critical / 47 Important / ~37 Quality findings)
**Reports:** `plans/reports/code-review-*.md` + `plans/reports/researcher-260518-*.md` + `red-team-findings-phase-*.md` + `red-team-synthesis-and-plan-revision-recommendations.md`

## User Decisions

1. **Deployment:** LAN nội bộ HVHQ (mọi máy trong mạng học viện access được)
2. **Workers:** Multi-worker → cần SQLite shared store
3. **Multi-tenancy:** Multi-user, không isolation (UUID server-generated, không cần SSO)
4. **legal_graph.py:** Move to experiments/ (with `ENABLE_EXPERIMENTAL_LEGAL_GRAPH` env flag — pickle disabled by default)
5. **Answer patches:** Schedule deletion qua 2-3 sprints
6. **Debug PII:** Auto-save mặc định, env flag để toggle, retention cap
7. **Red-team revisions (post-synthesis):**
   - Option A — Comprehensive revision (all 26 P0/P1 + 8 CCs)
   - Synchronous timing — revise ALL phase files BEFORE `/ck:cook`
   - CC5 swap — Phase 05 Sprint 1 (acceptance tests) MUST run BEFORE Phase 04 Sprint 1 (extraction)
   - Justify 250 LOC threshold via measurement, keep current value (vs CLAUDE.md 200)

## Research Foundation (Deep mode — 3 researchers + scout + 3 red-team adversarial reviewers)

| Report | Key insights |
|--------|--------------|
| `researcher-260518-test-infrastructure-and-tdd-conventions.md` | 33 test files, 512 tests, **NO conftest.py, NO TestClient anywhere** — HTTP layer là blind spot. Module-level monkey-patches break pytest-xdist. Singleton reset pattern phải copy-paste khắp nơi. |
| `researcher-260518-fastapi-auth-security-testing-patterns.md` | 5 path-traversal sites, 2 raw exception leaks in SSE, no CORS middleware, sync SSE generator. Bearer token via `Depends(require_admin)` + `router.dependencies` cleanest. |
| `researcher-260518-sqlite-shared-state-multi-worker-patterns.md` | WAL + busy_timeout=5000 + synchronous=NORMAL. 8 codebase-specific pitfalls (P1-P8). RAGCache semantic tier (numpy) **không thể** migrate. Llama instance không picklable. |
| `red-team-findings-phase-01-02-security-and-correctness.md` | 12 critical/medium — drift-proof auth (CC8), info-disclosure routes, Windows path payloads, output XSS, log PII, pickle, SSE cap, CORS deny-by-default. |
| `red-team-findings-phase-03-multi-worker-sqlite.md` | 6 critical + 5 perf + 4 op + 5 test — per-table durability (CC4), atomic rate-limit, ORDER BY tiebreaker, session retention, ConversationManager pure-SQLite, /models/change 35-65s SLA. |
| `red-team-findings-phase-04-05-refactor-and-answer-patches.md` | 8 critical + 9 medium + 5 test — response_validator (CC1), mock_embedding (CC2), test_mode contract (CC6), eager rag_debugger, NxN regression matrix. |

## Phases (TDD-first, sequencing reflects CC5 swap)

| Phase | Focus | Effort | Status | Dependencies |
|-------|-------|--------|--------|--------------|
| [00](phase-00-test-foundation-conftest-and-fixtures.md) | Test foundation: conftest, TestClient, hash mocks, full singleton reset, test_mode contract, exemptions allowlist, branch coverage baseline | **4-5 days** | completed | — |
| [01](phase-01-security-auth-and-input-hardening.md) | Auth (route walker) + path traversal (Windows payloads) + CORS + error sanitization + debug PII toggle + dead code + legal_graph experiments-with-pickle-disabled + output XSS + log PII + SSE cap + /upload hardening | **2-3 weeks** | completed | 00 |
| [02](phase-02-correctness-and-prompt-injection.md) | RAG correctness + response_validator wiring + hallucination FP/FN < 10% gate + doc-content injection (typed metadata) + SSE async + chunking validation + regex pre-compile | **1 sprint** | completed | 00, 01 |
| [03](phase-03-multi-worker-shared-state-migration.md) | SQLite shared store with **per-table durability** (FULL for conversation, NORMAL for analytics) + **atomic rate-limit SQL** + ORDER BY tiebreaker + session retention + ConversationManager pure-SQLite + /models/change 65s SLA + migration as entrypoint + rollback path | **2 sprints** | completed | 00, 01, 02 |
| [05 Sprint 1](phase-05-answer-patches-root-cause-deletion.md) | **MOVED EARLIER** — patched-questions catalog + acceptance test rubrics (must_cite_article_numbers proximity, must_NOT_mention) + baseline capture (frozen via git) + NxN regression matrix scaffolding | **0.5-1 sprint** | completed (2026-05-19, 1 PASS + 6 xfail-strict pending Sprint 2) | 00 |
| [04](phase-04-refactor-oversized-modules.md) | Split text_processing/rag_debugger/ask/kb_manager/context/**response_validator** + isolate answer_patches.py (Sprint 1) + module size enforcement with allowlist + branch coverage non-regression + auto-gen compat test + orchestrator pattern docs + eager rag_debugger + Sprint 2 serialised order (kb_manager → context → ask → response_validator) | **2.5 sprints** | completed (2026-05-19, +2 follow-up commits) | 00, 01, 02, 03, **05-sprint-1** |
| [05 Sprint 2-3](phase-05-answer-patches-root-cause-deletion.md) | Serialised per-question fixes (prompt + retrieval) → patch deletion (≥4 of 7 minimum gate) → final cleanup | **1.5-2 sprints** | pending | 04 |

**Net delta from red-team:** +1 to +1.5 weeks across phases.

## Revised Dependency Graph (CC5 swap reflected)

```
Phase 00 (Test Foundation, 4-5 days)
    ↓
Phase 01 (Security, 2-3 weeks)
    ↓
Phase 02 (Correctness + Prompts, 1 sprint)
    ↓
Phase 03 (Multi-Worker, 2 sprints)
    ↓
Phase 05 Sprint 1 (Acceptance Tests + Baseline, 0.5-1 sprint)  ← lands BEFORE Phase 04
    ↓
Phase 04 Sprint 1 (Isolate answer_patches.py + initial splits)
    ↓
Phase 04 Sprint 2 (kb_manager → context → ask → response_validator, serialised)
    ‖ parallel
Phase 05 Sprint 2 (serialised per-question deletion with NxN regression)
    ↓
Phase 05 Sprint 3 (final cleanup, file deletion)
```

**Why CC5 swap matters:** Phase 04 Sprint 1's "isolate answer_patches.py" is just a file move. Without Phase 05 Sprint 1's acceptance tests + frozen baseline already merged, the move ships with no safety net → answer_patches.py becomes permanent if Phase 05 stalls. Phase 04 Sprint 1 now refuses to start until Phase 05 Sprint 1 baseline is committed.

## TDD-first Discipline

Every phase + sprint follows the cycle:
1. **Write failing tests first** — capture expected behavior or current behavior (golden)
2. **Run tests → FAIL** — confirms test is meaningful
3. **Implement minimum code** to pass
4. **Run tests → PASS**
5. **Refactor** if needed (still pass tests)

Phase 00 deliberately establishes test infrastructure (conftest, fixtures, TestClient, **hash-based mocks**, **full singleton reset**, **test_mode contract**, **exemptions allowlist**, **branch coverage baseline**) BEFORE any code change. Researcher found 33 test files but zero shared fixtures + zero HTTP-layer tests; red-team found 8 cross-phase contracts that all depend on Phase 00. This gap blocks meaningful TDD for Phases 01-05.

## Cross-Plan Contradictions Resolved (CC1-CC8)

| ID | Issue | Resolution | Phase Touched |
|----|-------|-----------|---------------|
| **CC1** | `response_validator.py` (430 LOC) not in any phase | Added to Phase 04 split list — `core/validation/{citation_check, hallucination_check, output_safety_integration}.py` | Phase 04 Sprint 2 |
| **CC2** | `mock_embedding` constant vector → FAISS returns insertion-order indices | Phase 00 hash-based SHA256 → distinct unit-norm 768-dim vectors per text | Phase 00 |
| **CC3** | `escape_user_query` max_chars=2000 vs Pydantic `max_length=10000` | Phase 02 reduces Pydantic to `max_length=2000` (single source of truth) | Phase 02 |
| **CC4** | `synchronous=NORMAL` global → silent loss on conversation_messages crash | Phase 03 per-table durability: `open_durable_connection` (FULL) for conversation, `open_telemetry_connection` (NORMAL) for analytics/rate-limit | Phase 03 |
| **CC5** | Phase 04 Sprint 1 isolates answer_patches.py BEFORE Phase 05 acceptance tests | **SWAPPED** — Phase 05 Sprint 1 (acceptance tests + baseline) now runs first; Phase 04 deps include `"5-sprint-1"` | Phase 04, Phase 05 |
| **CC6** | `test_mode=True` semantics undefined → could disable Phase 01 auth | Phase 00 explicit contract: `test_mode` MUST NOT skip auth/middleware/handlers; ONLY skip optional static-file mounts | Phase 00 |
| **CC7** | `reset_singletons` resets RAGConfig only; 7+ singletons leaked | Phase 00 SINGLETON_REGISTRY enumerates all 10+ singletons (RAGContext, AppConfigManager, KBManager, ConversationManager, IntentClassifier, PromptManager, AppState, rag_debugger, cache, ModelPerformanceTracker) — each has `.reset()`, autouse runs every reset | Phase 00 |
| **CC8** | Static `MUTATION_ENDPOINTS` enumeration has no drift protection | Phase 01 `tests/test_auth_route_enumeration.py` walks `app.routes` at runtime; gating applied at router level via `dependencies=[Depends(require_admin)]` | Phase 01 |

## Acceptance Criteria

### Phase 00 done when
- `tests/conftest.py` exists with all documented fixtures
- `tests/test_conftest_fixtures.py -v` passes
- `tests/test_singleton_inventory.py` PASS — all 10+ singletons covered
- `tests/test_app_factory_test_mode.py` PASS — auth/middleware/handlers preserved when `test_mode=True`
- `pytest tests/ -n4` (xdist) passes — no module-level monkey-patch breakage
- Existing 512 tests still pass
- `tests/_data/module_size_exemptions.txt` + `tests/_data/branch_coverage_baseline.json` exist
- `tests/README.md` documents conventions

### Phase 01 done when
- `tests/test_auth_route_enumeration.py` PASS — walker confirms ALL mutation endpoints have `Depends(require_admin)` (drift-proof)
- `tests/test_info_disclosure_endpoints.py` PASS — `/system/status`, `/api/analytics/recent`, `/prompts/`, `/config/export` reject unauthenticated
- `tests/test_path_safety_windows.py` PASS — NTFS ADS, CON/PRN/AUX/NUL, UNC, junctions, RTL override all rejected
- `tests/test_output_xss.py` PASS — `core/output_safety.py` strips/escapes via bleach allowlist
- `tests/test_log_pii_redaction.py` PASS — `RAG_LOG_REDACT_QUERIES=1` redacts query content from logs
- `tests/test_upload_security.py` PASS — size cap + MIME sniff + TOCTOU O_EXCL + extension allowlist
- `tests/test_legal_graph_pickle_disabled.py` PASS — `ENABLE_EXPERIMENTAL_LEGAL_GRAPH` env flag required; pickle disabled otherwise
- `tests/test_sse_concurrency_limit.py` PASS — `asyncio.Semaphore` cap enforced
- CORS middleware deny-by-default with explicit allowlist
- `legal_graph.py` no longer imported from production code (moved to `experiments/`)
- `scripts/generate_admin_token.py` works — first-deploy bootstrap

### Phase 02 done when
- Pydantic `AskReq.question` max_length reduced to 2000 (CC3)
- `tests/test_response_validator_citations.py` PASS — citations wired into pipeline
- Hallucination detection FP/FN both < 10% on golden GOOD/BAD pairs (gate)
- Doc-content injection blocked via typed `ctx_items[].meta.institution` allowlist (`INSTITUTION_ALLOWLIST = {"TRƯỜNG SQ", "HV CHUYÊN NGÀNH", "TRƯỜNG CĐ", ...}`)
- SSE async + `is_disconnected` polling — generator no longer sync
- Chunking validation + regex pre-compile + multi_hop_context decision documented

### Phase 03 done when
- `tests/test_shared_store_durability_per_table.py` PASS — FULL synchronous for conversation_messages, NORMAL for analytics/rate_limit
- `tests/test_rate_limit_atomic_sql.py` PASS — `try_acquire_rate_limit()` via `UPDATE...WHERE last_call<? + rowcount==1`
- `tests/test_conversation_ordering_concurrent.py` PASS — ORDER BY (timestamp, id) tiebreaker (Windows 15.6ms resolution)
- `tests/test_conversation_session_retention.py` PASS — `conversation_cleanup.py` runs on designated `WORKER_INDEX=0` worker
- `tests/test_conversation_memory_no_in_memory_dict.py` PASS — ConversationManager pure-SQLite, in-memory dict dropped
- `tests/test_models_change_serving_sla.py` PASS — `/models/change` advertises 35-65s SLA via `workers_ready` field
- `tests/test_db_version_mismatch_refuses_start.py` PASS — schema version mismatch refuses startup (no crash loop)
- `tests/test_db_location_local_disk.py` PASS — UNC paths rejected, local disk only
- `tests/test_migration_runs_as_entrypoint.py` PASS — migration as separate script, refusal-to-start enforcement
- `tests/test_migration_script_partial_failure.py` PASS — partial failure recoverable
- `tests/test_rollback_dual_read_compat.py` PASS — old in-memory readable during rollback window
- Multiprocessing tests use lightweight sqlite3-only workers (Windows spawn OOM avoidance)
- `pytest tests/ -v` passes — no regressions

### Phase 05 Sprint 1 done when (lands BEFORE Phase 04 Sprint 1) — completed 2026-05-19
- `tests/_fixtures/patched_questions_catalog.py` exists — 7 patched-question scenarios catalogued with `kb` field (chucdanh/daotao)
- Acceptance rubric implemented: `must_mention_synonyms` (Vietnamese variants with full diacritics), `must_NOT_mention` (wrong-scope rejection), `must_cite_article_numbers` (proximity regex with NFC normalize), `no_repeated_phrase_within_chars` (cosmetic)
- `tests/test_answer_patches_acceptance.py` — `TestAnswerPatchesRubric` 1 PASS + 6 xfail-strict; `_SPRINT2_PENDING_IDS` set documents Sprint 2 contract (each root-cause PR removes its id from set)
- Baseline frozen via git commit (single capture, no recapture allowed) — citation `source` paths normalized to repo-relative POSIX so snapshots survive cross-machine runs
- NxN regression matrix scaffolding ready (delete patch i, run query j) — shape test green, integration body parameterized 49 cells for Sprint 2
- Minimum delete count gate ≥4 of 7 codified

### Phase 04 done when
- `tests/test_module_size_limits.py` PASS — no module > 250 LOC (justified: LM context window, 25% margin from CLAUDE.md 200, allowlist for legacy in `_data/module_size_exemptions.txt` shrinks each sprint)
- `tests/test_coverage_no_regression.py` PASS — branch coverage non-regression vs Phase 00 baseline
- `tests/test_backward_compat_auto.py` PASS — auto-generated AST scan covers ~30 imports (vs hand-listed 7)
- `tests/test_module_all_lists.py` PASS — each split module declares `__all__`
- `tests/test_rag_debugger_eager_singleton.py` PASS — eager init, no `__getattr__` lazy (thread-safety)
- `tests/test_normalize_streaming_call_order.py` PASS — orchestrator pattern: `response_cleaner.py` is THE module that imports both `answer_normalization` + `answer_patches` layers
- `tests/test_refactor_*_golden.py` PASS — text_processing, rag_debugger, ask, kb_manager, context, response_validator, ask_streaming
- 60+ golden inputs (was ~20) covering ≥80% branch coverage
- NFC unicode normalize before golden compare
- Sprint 2 reorder: kb_manager → context → ask → response_validator (serialised, no parallel — merge-conflict avoidance)

### Phase 05 Sprint 2-3 done when
- `tests/test_answer_patches_nxn_regression.py` PASS — every patch deleted is verified against full NxN regression matrix
- ≥4 of 7 patches deleted (minimum gate)
- `core/answer_patches.py` deleted from production (final state — Sprint 3)
- `tests/test_answer_patches_deletion_complete.py` PASS — import fails

### Full plan done when
- All 32 Critical findings + all 26 P0/P1 red-team findings closed (verified by phase test files)
- All 8 cross-phase contradictions resolved per table above
- `tests/test_module_size_limits.py` PASS — exemption allowlist empty
- `tests/test_answer_patches_deletion_complete.py` PASS
- `pytest tests/ -v` passes (no regressions)
- Multi-worker config (`workers=4`) works correctly under load test (analytics consolidated, /models/change propagates within 65s SLA, rate-limit atomic, conversation history durable)

## Tasks Mapping

| Task ID | Subject | Phase |
|---------|---------|-------|
| #10 | Phase 00 — Test Foundation | Phase 00 |
| #1 | Path traversal vulnerabilities (Windows payloads added) | Phase 01 |
| #5 | Dead code + legal_graph move (with pickle disabled) | Phase 01 |
| #6 | Auth (route walker) + CORS + error sanitization + output XSS + log PII + SSE cap | Phase 01 |
| #9 | Debug PII toggle + retention | Phase 01 |
| #4 | RAG correctness + response_validator wiring + hallucination gate | Phase 02 |
| #2 | In-worker race conditions (atomic rate-limit, ORDER BY tiebreaker) | Phase 03 |
| #7 | SQLite shared store migration (per-table durability) | Phase 03 |
| #8 | Acceptance tests + baseline (Sprint 1) | Phase 05 Sprint 1 |
| #3 | Refactor oversized modules (incl. response_validator) | Phase 04 |
| #8 | Patch deletion (Sprint 2-3) | Phase 05 Sprint 2-3 |

## Test Artifacts Layout (post-revision)

```
tests/
├── conftest.py                                       # Phase 00 — fixtures (hash mocks, full reset)
├── _helpers.py                                       # Phase 00 — assertion helpers
├── _fixtures/                                        # Phase 00 — data fixtures
│   ├── vietnamese_queries.py
│   ├── attack_payloads.py                            # incl. NTFS ADS, CON/PRN, UNC, RTL
│   ├── sample_documents.py
│   └── patched_questions_catalog.py                  # Phase 05 Sprint 1
├── _golden/                                          # Phase 04, 05 — golden snapshots (NFC-normalized)
│   ├── text_processing/
│   ├── rag_debugger/
│   ├── ask_endpoint/
│   ├── ask_streaming/                                # NEW — streaming-aware
│   ├── kb_manager/
│   ├── context/
│   ├── response_validator/                           # NEW (CC1)
│   └── answer_baseline/                              # frozen via git (Phase 05 Sprint 1)
├── _data/                                            # Phase 00 — durable test data
│   ├── module_size_exemptions.txt                    # shrinks per PR
│   └── branch_coverage_baseline.json
├── README.md                                         # Phase 00 — conventions
├── test_conftest_fixtures.py                         # Phase 00 — self-test
├── test_singleton_inventory.py                       # Phase 00 (CC7)
├── test_app_factory_test_mode.py                     # Phase 00 (CC6)
│
├── test_auth_dependency.py                           # Phase 01
├── test_auth_route_enumeration.py                    # Phase 01 (CC8 — drift-proof)
├── test_info_disclosure_endpoints.py                 # Phase 01 (H4-sec)
├── test_path_safety.py                               # Phase 01
├── test_path_safety_windows.py                       # Phase 01 (H6-sec)
├── test_endpoint_auth_gates.py                       # Phase 01
├── test_error_sanitization.py                        # Phase 01
├── test_cors_middleware.py                           # Phase 01 (M3-sec deny-by-default)
├── test_debug_pii_toggle.py                          # Phase 01
├── test_log_pii_redaction.py                         # Phase 01 (H10-sec)
├── test_output_xss.py                                # Phase 01 (H9-sec)
├── test_upload_security.py                           # Phase 01 (H5-sec)
├── test_legal_graph_moved.py                         # Phase 01
├── test_legal_graph_pickle_disabled.py               # Phase 01 (H11-sec)
├── test_sse_concurrency_limit.py                     # Phase 01 (H12-sec)
│
├── test_response_validator_citations.py              # Phase 02
├── test_hallucination_detection_golden.py            # Phase 02 (FP/FN < 10% gate)
├── test_prompt_injection_user_query.py               # Phase 02 (escape set absorbed Phase 01)
├── test_prompt_injection_doc_content.py              # Phase 02 (typed metadata)
├── test_sse_disconnect.py                            # Phase 02 (async)
├── test_chunking_overlap_validation.py               # Phase 02
├── test_chunking_span_tracking.py                    # Phase 02
├── test_text_processing_regex_compiled.py            # Phase 02
├── test_multi_hop_context.py                         # Phase 02
│
├── test_shared_store_schema.py                       # Phase 03
├── test_shared_store_concurrent.py                   # Phase 03
├── test_shared_store_busy_timeout.py                 # Phase 03
├── test_shared_store_durability_per_table.py         # Phase 03 (CC4 — per-table)
├── test_conversation_memory_sqlite.py                # Phase 03
├── test_conversation_memory_no_in_memory_dict.py     # Phase 03 (H6-conc)
├── test_conversation_ordering_concurrent.py          # Phase 03 (H4-conc tiebreaker)
├── test_conversation_session_retention.py            # Phase 03 (H5-conc)
├── test_analytics_cross_worker.py                    # Phase 03
├── test_rate_limit_cross_worker.py                   # Phase 03
├── test_rate_limit_atomic_sql.py                     # Phase 03 (H3-conc)
├── test_app_config_atomic_writes.py                  # Phase 03
├── test_model_state_propagation.py                   # Phase 03
├── test_models_change_serving_sla.py                 # Phase 03 (H2-conc)
├── test_prompt_manager_atomic_reload.py              # Phase 03
├── test_migration_script_idempotent.py               # Phase 03
├── test_migration_runs_as_entrypoint.py              # Phase 03 (O2-conc)
├── test_migration_script_partial_failure.py          # Phase 03
├── test_rollback_dual_read_compat.py                 # Phase 03 (O1-conc)
├── test_db_version_mismatch_refuses_start.py         # Phase 03 (O3-conc)
├── test_db_location_local_disk.py                    # Phase 03 (P5-conc UNC reject)
├── test_pipeline_executor_chunk_copy.py              # Phase 03
├── test_rag_logger_keyed_instances.py                # Phase 03
├── test_rag_debugger_session_uniqueness.py           # Phase 03
│
├── test_answer_patches_acceptance.py                 # Phase 05 Sprint 1 (lands FIRST)
├── test_answer_patches_nxn_regression.py             # Phase 05 Sprint 2 (H2-refac)
├── test_answer_patches_deletion_complete.py          # Phase 05 Sprint 3
│
├── test_refactor_text_processing_golden.py           # Phase 04
├── test_refactor_rag_debugger_golden.py              # Phase 04
├── test_refactor_ask_endpoint_golden.py              # Phase 04
├── test_refactor_ask_streaming_golden.py             # Phase 04 (C3-refac)
├── test_refactor_kb_manager_golden.py                # Phase 04
├── test_refactor_context_golden.py                   # Phase 04
├── test_refactor_response_validator_golden.py        # Phase 04 (CC1)
├── test_module_size_limits.py                        # Phase 04 (with allowlist)
├── test_module_all_lists.py                          # Phase 04 (M2-refac __all__)
├── test_backward_compat_imports.py                   # Phase 04
├── test_backward_compat_auto.py                      # Phase 04 (M2/C5-refac AST scan)
├── test_rag_debugger_eager_singleton.py              # Phase 04 (H3-refac)
├── test_normalize_streaming_call_order.py            # Phase 04 (H5-refac orchestrator)
├── test_coverage_no_regression.py                    # Phase 04 (vs Phase 00 baseline)
│
└── (existing test_*.py files — preserved)
```

## Cross-Plan Dependencies

- `plans/260420-0745-code-review-fixes/` — TTFT/streaming fixes, scope khác (no overlap)
- `plans/260420-0930-rag-accuracy-fixes/` — accuracy fixes, có thể overlap với Phase 02 (correctness). Verify trước khi Phase 02 start.

## Whole-Plan Consistency Sweep — Verification Notes

Re-read all 6 phase files after revision (2026-05-18 22:30):
- ✅ No stale "Phase 04 Sprint 1 → Phase 05 Sprint 1" references — all phase files reflect CC5 swap
- ✅ No "synchronous=NORMAL global" — Phase 03 frontmatter + body use per-table policy
- ✅ No "mock_embedding returns [0.1]*768" — Phase 00 + Phase 04 phase files use hash-based
- ✅ No "MUTATION_ENDPOINTS hard-coded set" — Phase 01 uses route walker
- ✅ Pydantic `max_length=2000` consistent between Phase 02 routes/ask.py and prompt_safety
- ✅ `response_validator.py` (430 LOC) appears in Phase 04 split list with `core/validation/` target package
- ✅ `test_mode` contract referenced consistently (Phase 00 defines, Phase 01 honors, Phase 04 backward-compat preserves)
- ✅ `legal_graph` references include `experiments/` path + `ENABLE_EXPERIMENTAL_LEGAL_GRAPH` flag (no stale "production import")
- ✅ rag_debugger described as eager singleton across Phase 04 (no `__getattr__` lazy)
- ✅ Effort table reconciled — sum of phase efforts = +1 to +1.5 weeks delta vs original plan

## Boundary Reminders

- **DO NOT** implement code trong skill này — chỉ produce plans
- **DO NOT** create plans hoặc reports ngoài allowed roots
- **MUST** đọc README.md trước khi proceed implementation (theo CLAUDE.md)
- **MUST** chạy `pytest tests/ -v` sau mỗi TDD cycle, không skip
- **MUST** check golden tests pass sau mỗi refactor split (Phase 04)
- **MUST** verify Phase 05 Sprint 1 baseline committed via git BEFORE Phase 04 Sprint 1 starts (CC5 enforcement)
- **MUST** run NxN regression matrix BEFORE every patch deletion in Phase 05 Sprint 2 (H2-refac)
- Sacrifice grammar for concision khi viết reports
