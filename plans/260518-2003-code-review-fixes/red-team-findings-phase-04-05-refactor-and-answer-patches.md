# Red Team — Phase 04-05 Refactor & Answer Patches

Review date: 2026-05-18
Reviewer: code-reviewer (adversarial mode)
Files inspected: text_processing.py (1057 LOC, 34 fns), rag_debugger.py (707 LOC), ask.py (888 LOC), kb_manager.py (597), context.py (576), app_factory.py (86), core/__init__.py.

---

## Critical Holes (regression risks plan misses)

### H1. Golden test for /ask uses mock_embedding+mock_llm → FAISS becomes a coin flip; refactor passes for the wrong reason.

- **Plan section:** Phase 04 Sprint 2 Step 5 (TDD Cycle 3) + Phase 00 `mock_embedding` fixture (returns `[0.1]*768`).
- **Failure scenario:**
  1. mock_embedding returns the SAME constant vector for every doc + query.
  2. FAISS L2/IP search on equidistant points returns indices in *insertion order* — already a tie-break dependent on internal heapify.
  3. `sample_kb` indexes 3 docs. Reranker is also mocked. The pipeline output is determined by Python dict ordering + insertion order, not by retrieval logic.
  4. Refactor moves `_do_retrieval` from ask.py → `core/ask_retrieval.py`. If the move accidentally swaps `top_k` semantics, mocks return same garbage → golden snapshot still matches.
- **Why plan misses it:** Plan calls this "characterization test", but mocks short-circuit the retrieval+rerank pipeline — exactly the layer Phase 04 Sprint 2 is refactoring. Test only validates that the FastAPI router still returns *some* JSON.
- **Required mitigation:** mock_embedding MUST return distinct vectors per doc (e.g., hash-based). mock_reranker must return distinct scores. Add at least one INTEGRATION-tier golden test (`@pytest.mark.integration`) running with real BGE reranker on the 3 sample docs. CI need not run it; pre-merge gate must.

### H2. Inter-patch ordering coupling — clean_response_text and normalize_streaming_answer_text thread 16 sequential mutating calls; Phase 05 deletes patches "in parallel per question" without enforcing pipeline replay.

- **Plan section:** Phase 05 Sprint 2 "parallel per question", phase-04 line 39 (answer_patches contains 7 fns).
- **Evidence:** `core/text_processing.py:828-851`. `_correct_truong_khoa_scope` (line 837) feeds output of `_clamp_out_of_range_citations` (836) into `_rewrite_exam_eligibility_answer` (838). Each `actions.append(...)` mutates a shared list. Output of fn N is input to fn N+1.
- **Failure scenario:**
  1. Engineer A diagnoses `_rewrite_exam_eligibility_answer` (Cause A — prompt fix). LLM raw output now contains "Điều 9" cleanly.
  2. Engineer A runs rubric `test_answer_meets_structural_rubric -k exam_eligibility` → PASS. Deletes the patch.
  3. Engineer B (parallel) diagnoses `_correct_truong_khoa_scope`. But the new prompt change from Engineer A *also* alters truong_khoa output — engineer B captures baseline AFTER A's commit, gets wrong baseline.
  4. After both delete, third question (`_rewrite_retake_answer` — same prompt template family) silently regresses because the templates.yaml change A made over-constrained the enumeration template.
- **Why plan misses it:** Plan says "Full regression test sau mỗi fix" but rubrics in Phase 05 only check `must_mention` substrings + "Điều" presence. Cross-question regression matrix (NxN) is not specified.
- **Required mitigation:**
  1. Serialise Sprint 2 deletions (no parallel). Each PR runs full rubric set across ALL 7 questions, not just the one being deleted.
  2. Acceptance gate: ALL question rubrics must remain GREEN after each delete, with patches NOT mocked-out for non-target questions.
  3. Capture baseline ONCE before Sprint 2 starts; compare against baseline + frozen template snapshot per PR.

### H3. Lazy-instantiate `rag_debugger` global breaks identity contract used by index_and_run.py.

- **Plan section:** Phase 04 line 52 — `core/debug/__init__.py: ~30 LOC: Composes class, lazy-instantiates rag_debugger global on first attr access`.
- **Evidence:** `core/rag_debugger.py:707` currently has `rag_debugger = RAGDebugger()` (eager). `index_and_run.py:60` imports `rag_debugger` at startup — relies on `__init__` running once with `threading.Lock` set up. `core/pipeline_executor.py:29` also imports it.
- **Failure scenario:**
  1. `core/debug/__init__.py` defines `__getattr__(name)` to lazily instantiate on attribute access.
  2. Worker thread T1 first calls `rag_debugger.breakpoint(...)` from `pipeline_executor`. T2 simultaneously imports `from core.debug import rag_debugger` from `ask.py` extracted module.
  3. `__getattr__` is NOT thread-safe by default. Two RAGDebugger instances created. T1's breakpoint registers in instance #1, T2's in instance #2. Sessions split between two singletons.
  4. `index_and_run.py:60` imports at module load (single-threaded), gets instance #3 (or #1 depending on order).
- **Why plan misses it:** Plan describes the lazy-load as a single line. Doesn't mention `threading.Lock` around the lazy init; doesn't account for the fact that the module-level singleton is currently eager and depended on by 3+ callers at import time.
- **Required mitigation:**
  - Keep `rag_debugger = RAGDebugger()` at module level in the new `core/debug/__init__.py` (eager — same behavior as today). Don't introduce lazy-load just for hypothetical optimization.
  - If lazy is needed, wrap `__getattr__` in `threading.Lock` and cache result in module dict explicitly.

### H4. test_module_size_limits.py is configured to fail on Day 1 — plan doesn't specify exemption sequencing.

- **Plan section:** Phase 04 Step 2 — `EXEMPTIONS = []  # Should be empty after Phase 04`.
- **Evidence:**
  ```
  core/text_processing.py: 1057 (target Sprint 1)
  core/rag_debugger.py:    707  (target Sprint 1)
  routes/ask.py:           888  (target Sprint 2)
  core/kb_manager.py:      597  (target Sprint 2)
  core/context.py:         576  (target Sprint 2)
  core/response_validator.py: 430  (NOT in plan)
  core/search.py, core/query.py, core/cache.py, ...  (unmeasured)
  routes/ask_streaming_handler.py  (unmeasured)
  ```
- **Failure scenario:** Sprint 1 PR #1 splits `text_processing.py` to 80 LOC. CI runs `test_module_size_limits.py` → still 5+ violations remain (rag_debugger, ask.py, kb_manager, context, response_validator). Test FAILS. PR cannot merge until Sprint 2 completes.
- **Why plan misses it:** Plan adopts strict "no module > 250 LOC" without staging EXEMPTIONS. The test should accept a per-PR allowlist that shrinks each commit.
- **Required mitigation:** Implement `EXEMPTIONS` as a *file* (`tests/_data/module_size_exemptions.txt`) listing currently-violating files. Each Sprint 1/2 PR removes one line. Test passes when allowlist matches violation set exactly. Add `response_validator.py` to plan — 430 LOC, also out of compliance, never mentioned.

### H5. Plan's split decomposition for text_processing creates a circular import.

- **Plan section:** Phase 04 lines 38-42, "answer_patches.py contains _drop_irrelevant_object_lines, _fix_repeated_condition_phrase".
- **Evidence:** Current `clean_response_text` (text_processing.py:1009) calls `_drop_irrelevant_object_lines` + `_compact_list_heavy_answer`. After split:
  - `core/response_cleaner.py` exposes `clean_response_text`. Plan re-export comment "below" suggests text_processing.py keeps re-exports.
  - `clean_response_text` body must call `_drop_irrelevant_object_lines` (now in `answer_patches.py`).
  - `_drop_irrelevant_object_lines` must call `_normalize_placeholder_citations` (in `answer_normalization.py`). Per plan dep chain `response_cleaner → answer_normalization → citation_helpers`.
  - But `response_cleaner` *also* must import `answer_patches` (since it calls patches from clean_response_text body) — adding a 4th edge.
  - `answer_patches` (containing _correct_truong_khoa_scope) calls `_normalize_source_header_for_match` and `_context_passage_tokens` (both in `citation_helpers` per plan). So: `answer_patches → citation_helpers`, `response_cleaner → answer_patches`, `response_cleaner → answer_normalization → citation_helpers`. No cycle YET — but...
  - `_correct_truong_khoa_scope` builds output that `_drop_context_header_lines` (currently called at line 850 *after* it) consumes. If `_drop_context_header_lines` lives in `answer_normalization` (Phase 04 catalog implicit), and `answer_normalization` later needs to call into a patch helper for question-class detection → cycle.
- **Why plan misses it:** Plan's dep graph diagram is one-line: "lower-level modules don't import higher-level". But the CALL ORDER in `normalize_streaming_answer_text` is `(answer_normalization → answer_patches → answer_normalization → answer_normalization → answer_patches → ...)` — **not a layered DAG, it's interleaved**. Plan must either (a) keep the orchestration function in one module that imports both layers, or (b) reorder calls so all answer_normalization calls precede all answer_patches calls. Option (b) is a behavioral change. Option (a) means `text_processing.py` (or `response_cleaner.py`) becomes the orchestrator that imports both layers — fine but not stated.
- **Required mitigation:** Add explicit "orchestrator" responsibility to one module (probably `response_cleaner.py`). Document call order constraint. Add `tests/test_normalize_streaming_call_order.py` snapshotting the actions list.

### H6. Sample size for golden snapshots is too small to characterise the surface.

- **Plan section:** Phase 04 line 102 "~20 fixed inputs covering each public function".
- **Evidence:** text_processing has 34 fns. Several have 5+ control paths (e.g., `_compact_list_heavy_answer` branches on buffer length, list-marker style, citation presence). Total branch surface ~150-200 paths. 20 inputs cover ~10-15%.
- **Failure scenario:** Refactor preserves the 20 golden inputs but breaks the path that fires for "List of 4 items with mixed citation styles where item 3 has empty content" — never tested. Production user gets cropped answer.
- **Why plan misses it:** Plan equates "golden test" with "characterization", but no path coverage / mutation testing requirement.
- **Required mitigation:**
  - Run `coverage --branch` BEFORE refactor on the golden test file. Set acceptance gate: post-refactor branch coverage of touched modules ≥ pre-refactor.
  - Add `mutmut` or `cosmic-ray` mutation pass on `core/text_processing.py` BEFORE refactor; record kill rate. Post-refactor must match.
  - Bump golden inputs to ≥ 60 covering at least 80% of branches.

### H7. Plan's `create_app(test_mode=True)` undermines Phase 01 security tests.

- **Plan section:** Phase 00 line 165 `app = create_app(test_mode=True)`; risk note line 285 "test_mode flag chỉ skip filesystem mounts".
- **Evidence:** Current `core/app_factory.py:create_app(static_dir, debug_dir)` — no `test_mode` parameter. Adding one in Phase 00 is a real signature change.
- **Failure scenario:**
  1. Phase 00 introduces `test_mode=True` skipping static-files mount + debug-dir mount.
  2. Phase 01 adds auth middleware. Engineer wires it: `if not test_mode: app.add_middleware(AuthMiddleware)`.
  3. Phase 01 tests run with `test_mode=True` → auth middleware skipped → `assert_endpoint_requires_auth` returns 200 because middleware never registered.
  4. Tests are GREEN. Production deploys without auth. Path-traversal tests in Phase 01 also run in unprotected mode and pass for the wrong reason.
- **Why plan misses it:** Phase 00 risk section acknowledges "test_mode flag" but doesn't enumerate what it skips. Phase 01 doesn't reference Phase 00's test_mode contract.
- **Required mitigation:**
  - `test_mode=True` MUST NOT skip auth middleware, request validation, error handlers, response middleware. It should ONLY skip optional static-file mounts and lazy model loading.
  - Add `tests/test_app_factory_test_mode.py` asserting middleware stack length is identical between prod and test mode.

### H8. `reset_singletons` autouse only resets `RAGConfig.reset()` — leaks state from 7+ other singletons.

- **Plan section:** Phase 00 lines 151-158.
- **Evidence (singletons in codebase):**
  - `core/config_values.py:RAGConfig`
  - `core/rag_context.py:RAGContext` (init_rag_context)
  - `core/app_config.py:AppConfigManager`
  - `core/kb_manager.py:get_kb_manager()`
  - `core/conversation_memory.py:get_conversation_manager()`
  - `core/intent_classifier.py:get_intent_classifier()`
  - `core/prompt_manager.py:get_prompt_manager()`
  - `routes/state.py:get_app_state()`
  - `core/rag_debugger.py:rag_debugger` (eager module-level)
  - `core/cache.py:get_cache()`
- **Failure scenario:** Test A loads sample_kb in prompt_manager. Test B runs ask endpoint test. prompt_manager retains test A's templates → wrong template fires → wrong answer → golden test FAILS *flakily* depending on order. Or worse: passes when run together but fails when run alone (test isolation broken in reverse).
- **Why plan misses it:** Plan only resets RAGConfig. Says "other singletons (added per phase as needed)" — but Phase 04 golden tests run BEFORE engineers know which singletons need reset.
- **Required mitigation:**
  - Enumerate ALL singletons in Phase 00; each gets a `.reset()` classmethod (or module-level reset helper).
  - `reset_singletons` autouse runs every reset.
  - Self-test in `test_conftest_fixtures.py`: after fixture, every singleton's `_instance` is None.

---

## Medium Risks

### M1. Phase 00 sample_kb uses mock_embedding — FAISS index has 768-dim vectors all equal → undefined ordering.

- Real Vietnamese embedding model dimension is project-specific (likely 768 — OK guess). But all-equal vectors mean retrieval is non-deterministic. Phase 04 ask golden test depends on this.
- Mitigation: hash-based mock embedding (`int(md5(text)) % 1000 / 1000` per dim).

### M2. Plan's backward-compat test enumerates only 7 imports — text_processing has 34 public-ish symbols.

- Plan: `tests/test_backward_compat_imports.py` lines 156-167 imports `normalize_text, tokenize_vi, clean_response_text, normalize_streaming_answer_text, lightweight_validate_answer_text, estimate_tokens, nice_title`.
- text_processing.py has 34 functions; existing tests already import private ones (e.g. `tests/test_context_dedup.py:33: from core.context import _get_topic_key`).
- After split, if `_get_topic_key` lives in `context_formatter.py` and is NOT re-exported from `core/context.py`, all 11+ tests in test_context_dedup break. Same risk for text_processing private symbols (`_normalize_placeholder_citations`, etc.) imported by integration tests.
- Mitigation: BEFORE refactor, grep `tests/` for `from core.text_processing import` and `from core.context import` — ALL imported symbols (private + public) must be added to backward-compat test or to facade `__all__`.

### M3. Plan never introduces `__all__` lists.

- Plan claims "All public symbols still importable." But "public" is informally defined.
- Existing `core/__init__.py` does have `__all__`. None of the leaf modules do.
- Risk: refactor renames internal helper `_compact_list_heavy_answer` to `compact_list_heavy_answer` (drop underscore) thinking it's now public. External users importing `_compact_list_heavy_answer` break silently.
- Mitigation: Each new split module must publish `__all__`. Facade modules re-export ONLY listed names. Add lint rule `flake8-noqa-checker` or similar.

### M4. Phase 05 Cause D escape hatch has no concrete acceptance criteria.

- Plan: "If exceeded [2 days time-box], escalate decision: keep patch + add to known-issues list, OR delete patch + accept regression with user sign-off."
- Failure mode: All 7 patches escalated → kept → Phase 05 delivers zero deletions despite 2-3 sprints. ROI = 0.
- Mitigation: Explicit minimum delete count (e.g. ≥ 4 of 7). Below threshold → Phase 05 considered failed; review whether refactor was justified.

### M5. Phase 05 rubric `must_cite_article: ["Điều"]` doesn't verify article number.

- `_correct_truong_khoa_scope` patch ensures answer references CORRECT scope (department vs faculty). Rubric only checks generic "Điều" string is present. LLM that hallucinates "Điều 99" passes the rubric.
- Mitigation: Rubric must specify `must_cite_article_numbers: [9, 9.3]` and verify number appears within `\d+ chars` of "Điều".

### M6. Phase 04 Sprint 2 intra-ordering ambiguity.

- Sprint 2 = ask.py + kb_manager + context. ask.py imports from both. Plan doesn't specify whether ask.py extraction completes before kb_manager split, after, or interleaved.
- Failure mode: Engineer A extracts ask.py against current kb_manager API (writes `from core.kb_manager import get_kb`). Engineer B (parallel) splits kb_manager → `get_kb` moves to `kb_crud`. Merge conflict. Engineer A re-runs golden tests post-merge against the wrong shim.
- Mitigation: Sprint 2 must be sequential: kb_manager first → context next → ask.py last. ask.py extraction reads from final shape.

### M7. Pre-compiled regex location confusion between Phase 02 and Phase 04.

- Phase 02 (per researcher report context) plans to module-level pre-compile regex for performance. Current code has them inline inside functions.
- Phase 04 splits functions across 5 files. If Phase 02 partial-lands (some patterns moved to module-level), then Phase 04 must decide where module-level regex live in the new module.
- Mitigation: Phase 02 must complete BEFORE Phase 04, or the split plan must explicitly enumerate which regex go to which new module.

### M8. Vietnamese diacritic NFC vs NFD comparison in golden snapshots.

- `clean_response_text` does NOT call `unicodedata.normalize`. But `tokenize_vi` does (`unicodedata.normalize("NFC", ...)` likely).
- If a refactor moves regex to a new module that imports `unicodedata` and inadvertently calls `.normalize("NFD", ...)`, byte-identical compare fails on golden snapshots even though characters are visually identical.
- Mitigation: golden compare must `unicodedata.normalize("NFC", expected) == unicodedata.normalize("NFC", actual)`.

### M9. Eager singleton conversion to lazy may break startup ordering.

- `index_and_run.py:60: from core.rag_debugger import rag_debugger` runs at startup. Phase 04 changes this to lazy via `__getattr__`. Lazy first-attr-access happens during request handling. If a worker spawns before any breakpoint fires, debug session start_time is post-startup, not at boot — analytics off by 30+ seconds.
- See H3 for primary mitigation.

---

## Effort/ROI Challenges (KISS/YAGNI alignment)

### R1. 250 LOC threshold is arbitrary and unjustified.

- Researcher report (per plan) found 1057 LOC tolerated by tests. CLAUDE.md says "Keep individual code files under 200 lines for optimal context management" — but immediately Phase 04 pushes to 250.
- 250 vs 200: arbitrary +25%. 250 vs 400: also no analysis.
- 5x dependency surface area: text_processing 1 file → 5 files. Import statements grow. Import time on Windows (slow filesystem) measurable.
- **Question for stakeholder:** Is the 250 limit a researcher recommendation or a global rule? If the latter, why does response_validator.py (430 LOC) get a free pass while the plan adds it to no phase?
- Mitigation: Justify the threshold with a measurement (e.g., LLM context window tradeoffs, change frequency, complexity score).

### R2. Phase 04+05 effort = 4-5 sprints to delete 400 LOC of patches + split 5 files.

- Phase 01 (security — actual user-facing risk) = 1-2 weeks.
- Phase 04+05 cost ≈ 4-5x security cost. KISS principle violation: moving code without behavior change is the lowest ROI work in the plan.
- If Phase 05 escape hatch fires and patches stay → Phase 04 isolation of answer_patches.py was wasted.
- Mitigation: Tie Phase 04 Sprint 1 (specifically the answer_patches isolation) to Phase 05 success. If Phase 05 will keep ≥ 4 of 7 patches, abort Sprint 1 patch-isolation step (it's just code rearrangement that doesn't lead to deletion).

### R3. Cost of golden test infrastructure (capture + storage + maintenance) under-counted.

- Phase 04 introduces: `tests/_golden/text_processing/`, `tests/_golden/rag_debugger/`, `tests/_golden/ask_endpoint/`, `tests/_golden/kb_manager/`, `tests/_golden/context/`. ~5 directories, ~100 snapshot files.
- Maintenance: any prompt change in templates.yaml invalidates ask golden snapshot. Engineers mass-regenerate (`pytest --snapshot-update`) and lose the safety net.
- Mitigation: Mark golden snapshots as REVIEW-ONLY refresh (no `--snapshot-update` automation). Doc this in tests/README.md.

---

## Test Coverage Gaps

### C1. No coverage delta gate.

- Phase 04 doesn't measure pre-refactor branch coverage. Refactor with stable LOC coverage but degraded branch coverage = false positive of safety. See H6.

### C2. No mutation testing.

- Without mutation kill rate baseline, golden tests' actual fault-detection capacity is unknown. Engineers will treat green golden as "safe to ship".

### C3. No async/concurrency tests for refactored code.

- ask.py is the streaming endpoint. Phase 04 extraction touches `_do_retrieval` + prompt-building + citation-building. These run inside `StreamingResponse` generators. None of the proposed golden tests exercise the streaming path.
- Mitigation: golden test for `/ask/stream` must consume the SSE stream and compare events list, not just final response.

### C4. No multi-worker test for shared state.

- Phase 03 (per dependency list) handles multi-worker. But Phase 04's rag_debugger split (eager → lazy) interacts with multi-worker assumptions. Plan doesn't add multi-worker rag_debugger test.

### C5. test_quality_fixes_r3 has 30+ direct imports from `core.text_processing` (verified).

- Each import is a backward-compat surface. Plan's compat test covers 7 of these. Untested 23+ imports may break silently if refactor restructures internals.
- Mitigation: auto-generate compat test from grep of `from core.text_processing import` across `tests/`.

---

## Phase Ordering Risks

### O1. Phase 00 dependency on app_factory refactor not landed.

- Phase 00 wants `create_app(test_mode=True)`. Current signature is `create_app(static_dir, debug_dir)`. Plan doesn't sequence the app_factory change explicitly.
- Risk: Phase 00 PR includes app_factory signature change → reviewers blocked because they expected Phase 00 to be additive only ("Delete: none").

### O2. Phase 02 (regex pre-compile) and Phase 04 (split modules) overlap.

- Both touch text_processing.py. If Phase 02 partial-lands and Phase 04 starts before Phase 02 completes, regex location is ambiguous. See M7.

### O3. Phase 04 Sprint 1 isolates answer_patches.py BEFORE Phase 05 acceptance tests exist.

- Plan: Phase 05 Sprint 1 builds acceptance tests AFTER Phase 04 Sprint 1 completes (dependency [0, 4]).
- Without acceptance tests, Phase 04 Sprint 1's "isolate patches into answer_patches.py" is just a file move with no safety net. Golden tests for text_processing capture CURRENT behavior including patches — a refactor that keeps patches in place but in a new file passes goldens.
- Risk: Phase 04 Sprint 1 lands. Phase 05 takes 6+ months (or never). answer_patches.py becomes permanent fixture, defeating the purpose.
- Mitigation: Phase 05 Sprint 1 (acceptance tests) should run BEFORE Phase 04 Sprint 1's answer_patches.py extraction. Or merge them into a single phase.

### O4. Sprint 2 of Phase 04 intra-ordering — see M6.

---

## What plan DOES cover well

- **Test-first ordering for text_processing/rag_debugger goldens**: capturing BEFORE split is correct discipline. Most engineers skip this.
- **Backward-compat import test**: existence of `test_backward_compat_imports.py` is the right idea (even if surface is incomplete).
- **Atomic-commit-per-split**: one module split per commit is good for bisect.
- **Risk acknowledgement of golden-test strictness**: plan calls out "Normalize whitespace before compare; document trivial allowed diffs" — partial credit (Unicode missing — see M8).
- **Cause D escape hatch in Phase 05**: acknowledging that some patches CAN'T be eliminated is mature. Lacks acceptance criteria though (see M4).
- **Parallel scheduling Phase 04 Sprint 2 ‖ Phase 05 Sprint 2 by file boundaries**: correct conflict-avoidance.
- **Module size as enforced gate via `test_module_size_limits.py`**: turning a guideline into a CI test is right (modulo H4).
- **Capturing baseline LLM output BEFORE acceptance rubric**: Phase 05 Step 2 captures raw output with patches disabled — good, this shapes the rubric realistically.
- **Diagnose → Fix → Delete TDD cycle in Phase 05**: Per-question deletion gated on rubric pass is correct procedure (modulo H2 inter-patch coupling).

---

## Verdict

**Plan does NOT capture refactor safety adequately.**

Three critical structural defects:
1. **H1 (mock golden test)** — the central safety net for Phase 04 Sprint 2 doesn't actually test the refactor target. Will silently pass for any non-crashing change.
2. **H2 (inter-patch coupling)** — Phase 05 parallelism + per-question rubrics don't catch cross-question regressions. Guaranteed to ship at least one regression if Sprint 2 actually parallelises.
3. **H3 (lazy singleton)** — Phase 04 introduces a thread-safety regression where currently there is none.

Plus structural process gaps: H4 (test gates fail Day 1), H5 (call-order coupling not in dep graph), H7 (test_mode could disable security middleware in Phase 01).

ROI question (R1, R2): 4-5 sprints for refactor + patch deletion is hard to justify when Phase 01 (real security risk) is 1-2 weeks. Recommend stakeholder confirms 250 LOC threshold and Phase 05 minimum-delete-count BEFORE committing engineering effort.

**Recommended actions before plan starts:**
1. Rewrite mock_embedding to produce distinct vectors (closes H1, M1).
2. Define `EXEMPTIONS` allow-list with shrink schedule (closes H4).
3. Specify singleton inventory + reset list in Phase 00 (closes H8).
4. Pin `rag_debugger` as eager singleton in new `core/debug/__init__.py` (closes H3).
5. Add `test_mode` contract spec stating what it skips (and what it MUST NOT skip — closes H7).
6. Auto-generate compat test from `grep "from core.X import" tests/` (closes M2, C5).
7. Decide: serialise Phase 05 Sprint 2 deletions, or build NxN rubric matrix (closes H2).
8. Justify 250 LOC threshold OR raise to 400 (closes R1).
9. Set Phase 05 minimum-delete-count gate (closes M4, R2).
10. Capture pre-refactor branch coverage + mutation kill rate as success-criteria gates (closes C1, C2, H6).
