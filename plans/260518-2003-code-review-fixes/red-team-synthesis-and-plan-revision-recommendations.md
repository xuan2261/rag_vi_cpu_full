# Red Team Synthesis — Consolidated Verdict + Plan Revision Recommendations

**Date:** 2026-05-18
**Synthesized from:**
- `red-team-findings-phase-01-02-security-and-correctness.md`
- `red-team-findings-phase-03-multi-worker-sqlite.md`
- `red-team-findings-phase-04-05-refactor-and-answer-patches.md`

## TL;DR

**Three independent adversarial reviewers all returned the same verdict: plan NOT mergeable as written.**

| Reviewer | Verdict | Critical holes |
|----------|---------|----------------|
| Phase 01-02 (security) | "Insufficient for production merge" | 12 critical/medium |
| Phase 03 (concurrency) | "NOT mergeable as written" | 6 critical + 5 performance + 4 operational + 5 test |
| Phase 04-05 (refactor) | "Does NOT capture refactor safety adequately" | 8 critical + 9 medium + 5 test |

Total: **26 critical findings** the plan does not currently address. These are exploitable/regressive in **HVHQ LAN deployment** scenario the user chose.

## Critical Cross-Phase Contradictions (Whole-Plan Consistency Gate)

These contradictions span multiple phase files and must be reconciled before `/ck:cook`:

### CC1. `response_validator.py` (430 LOC) is not in any phase

- Phase 04 success criteria: "no module > 250 LOC"
- Phase 04 explicitly lists 5 files to split: text_processing, rag_debugger, ask, kb_manager, context
- `core/response_validator.py` (430 LOC) is **out of compliance** but never mentioned
- Phase 02 modifies it (citation validation wiring) — couples to it but doesn't split it
- **Resolution required:** Add to Phase 04 split list OR raise LOC threshold OR add to exemptions list

### CC2. `mock_embedding` returns constant vector vs Phase 04 golden tests need differential retrieval

- Phase 00 fixture: `mock_embedding` returns `[0.1] * 768` for ALL inputs
- Phase 04 Sprint 2 golden test: `test_ask_endpoint_response_unchanged` uses `mock_embedding` + `mock_llm`
- FAISS L2 search on equidistant points returns insertion-order indices → refactor passes for the wrong reason
- **Resolution required:** Phase 00 must use hash-based mock_embedding (distinct vectors per text) OR Phase 04 golden test must use real BGE reranker

### CC3. `escape_user_query` max_chars=2000 vs `AskReq.question` Pydantic max_length=10000

- Phase 02: prompt_safety caps queries at 2000 chars
- Current `routes/ask.py:39`: Pydantic `max_length=10000`
- Silent truncation of 8000 chars → user confusion + potential bypass
- **Resolution required:** Reduce Pydantic to `max_length=2000` (single source of truth) in Phase 02

### CC4. `synchronous=NORMAL` applied globally vs conversation history needs durability

- Phase 03 architecture: one PRAGMA for all tables
- `synchronous=NORMAL` is correct for analytics/metrics (replayable)
- Wrong for `conversation_messages` (user-facing source of truth — silent loss on crash)
- **Resolution required:** Per-table durability policy OR document data-loss window explicitly

### CC5. Phase 04 Sprint 1 isolates `answer_patches.py` BEFORE Phase 05 acceptance tests exist

- Plan dependency: Phase 05 depends on Phase 04 Sprint 1 (answer_patches.py extracted)
- But Phase 05 Sprint 1 is where acceptance tests are built
- Phase 04 Sprint 1's "isolate patches" is just file move with NO safety net
- Risk: Phase 04 ships, Phase 05 stalls 6+ months, answer_patches.py becomes permanent
- **Resolution required:** Phase 05 Sprint 1 (acceptance tests) MUST run BEFORE Phase 04 Sprint 1's extraction

### CC6. `test_mode=True` semantics undefined → could disable Phase 01 auth

- Phase 00 introduces `create_app(test_mode=True)` (currently signature is `create_app(static_dir, debug_dir)`)
- Phase 01 plans to add auth middleware in `core/app_factory.py`
- If a developer wires `if not test_mode: app.add_middleware(AuthMiddleware)` thinking it's correct, all Phase 01 tests pass with auth disabled
- **Resolution required:** Phase 00 explicit contract: `test_mode` MUST NOT skip auth/middleware/handlers; ONLY skip optional static-file mounts

### CC7. `reset_singletons` covers RAGConfig only, leaks 7+ other singletons

- Phase 00 `reset_singletons` autouse fixture only resets RAGConfig
- 10+ singletons exist in codebase (RAGContext, AppConfigManager, KBManager, ConversationManager, IntentClassifier, PromptManager, AppState, rag_debugger, cache, ModelPerformanceTracker)
- Tests share polluted state → flaky pass/fail by ordering
- **Resolution required:** Phase 00 enumerate ALL singletons, each gets `.reset()`, autouse runs every reset

### CC8. Static enumeration of MUTATION_ENDPOINTS in Phase 01 has no drift protection

- Phase 01 lists endpoints to gate in `tests/test_endpoint_auth_gates.py` as hard-coded set
- Adding a new mutation endpoint in Phase 02/03/sprint 4 silently bypasses the gate (CI doesn't catch)
- **Resolution required:** Add `tests/test_auth_route_enumeration.py` walking `app.routes` at runtime + apply `dependencies=[Depends(require_admin)]` at router level (not per-endpoint)

## Severity Matrix (after merging all 3 reports)

### P0 — Production-blocking (must fix before any phase ships)

1. **H1 (security)** — drift-proof auth via route enumeration (CC8)
2. **H4 (security)** — info-disclosure routes (`/system/status`, `/api/analytics/recent`, `/prompts/`, `/config/export`) leak PII + paths unauthed
3. **H6 (security)** — Windows path-traversal payloads missing (NTFS ADS, reserved names, UNC, junctions, RTL override)
4. **H9 (security)** — no LLM output sanitization → stored XSS via document content
5. **H11 (security)** — `legal_graph` pickle RCE still runnable in `experiments/` after move
6. **H1 (concurrency)** — `synchronous=NORMAL` data loss on conversation history (CC4)
7. **H3 (concurrency)** — rate-limit not atomic SQL → trivial DoS bypass via concurrent requests
8. **H1 (refactor)** — mock_embedding constant vectors invalidate Phase 04 golden tests (CC2)
9. **H7 (refactor)** — `test_mode=True` could disable Phase 01 auth middleware (CC6)
10. **CC1** — response_validator.py (430 LOC) not in any phase

### P1 — High risk (should fix before merging respective phase)

11. **H2 (security)** — empty/short token misconfig + length-leak timing
12. **H3 (security)** — `/debug-files` StaticFiles cannot use Depends (must remove mount)
13. **H5 (security)** — `/upload` missing size cap, MIME sniffing, TOCTOU, extension allowlist
14. **H7 (security)** — prompt injection escape too narrow (chat templates, Vietnamese imperatives, Unicode lookalikes, zero-width, RTL)
15. **H8 (security)** — institution_headers regex extracts attacker-controlled strings
16. **H10 (security)** — `RAG_DEBUG_PERSIST=0` doesn't redact rag_logger PII / in-memory traces
17. **H12 (security)** — SSE disconnect not bounded by concurrent-stream semaphore
18. **H2 (concurrency)** — /models/change actual SLA = 35-65s (model load 30-60s) not 10s
19. **H4 (concurrency)** — ORDER BY timestamp ties on Windows 15.6ms resolution
20. **H5 (concurrency)** — no session retention/cleanup strategy → unbounded growth
21. **H6 (concurrency)** — ConversationManager hybrid in-memory + SQLite leaks per-worker dict
22. **H2 (refactor)** — inter-patch coupling, parallel Phase 05 deletions risk cross-question regression
23. **H3 (refactor)** — lazy-instantiate rag_debugger breaks thread-safety
24. **H5 (refactor)** — normalize_streaming_answer_text interleaves modules, plan dep graph wrong (CC?)
25. **H8 (refactor)** — reset_singletons leaks 7+ singletons (CC7)
26. **CC3, CC5** — query length mismatch + Phase 04/05 ordering

### P2 — Operational/process gaps (mitigate during implementation)

- O1 (concurrency): no rollback path
- O2 (concurrency): migration timing (separate script vs per-worker)
- O3 (concurrency): schema version mismatch crash loop
- P1-P5 (concurrency): WAL checkpoint, single-writer bottleneck, AV scanning, network share
- T1-T5 (concurrency): multiprocessing on Windows uses spawn, fixture pickling, flaky SLA tests
- M1-M10 (security): correlation_id worker-local, token rotation, CORS default, Windows file locks
- M1-M9 (refactor): backward-compat surface incomplete, no `__all__`, no mutation testing, NFC golden compare
- R1-R3 (refactor): 250 LOC threshold unjustified, ROI questionable, golden infra under-counted

## Recommended Plan Revisions

### Option A — Comprehensive revision (recommended for production)

**Estimated effort:** +1 to +1.5 weeks across phases.

Required edits:
1. **Phase 00:** Hash-based mock_embedding, full singleton inventory, explicit `test_mode` contract spec
2. **Phase 01:** Add `test_auth_route_enumeration.py`, info-disclosure gating, drop `/debug-files` static mount, Windows path-traversal payloads, output sanitization, log PII redaction, pickle disable in experiments, SSE concurrency cap
3. **Phase 02:** Reconcile Pydantic max_length=2000, expand prompt_safety set (chat tokens, Vietnamese, Unicode, RTL)
4. **Phase 03:** Per-table durability policy, atomic rate-limit SQL, sequence-based ordering tiebreaker, session retention TDD cycle, ConversationManager pure-SQLite (drop in-memory)
5. **Phase 04:** Add response_validator.py to split list, file-based EXEMPTIONS allowlist with shrink schedule, keep rag_debugger eager, document call-order constraint for normalize_streaming
6. **Phase 05:** Move Sprint 1 (acceptance tests) BEFORE Phase 04 Sprint 1 extraction, serialise Sprint 2 deletions, NxN regression matrix

### Option B — Targeted P0 only (faster but ships gaps)

**Estimated effort:** +3-5 days.

Fix only P0 blockers (10 items above). Document P1/P2 as known issues in `docs/known-issues.md`. Accept residual risk.

### Option C — Proceed with current plan, log all findings as backlog

**Estimated effort:** zero now, deferred ~2 weeks of post-implementation cleanup.

Implement plan as-written. Create separate backlog plan at `plans/260518-XXXX-post-implementation-hardening/` covering 26 findings. Risk: some findings (H1 drift-proof auth, H1 mock_embedding) make the implementation itself flawed in ways that won't surface until production.

## Effort Re-estimate (with revisions)

| Phase | Original effort | With revisions | Delta |
|-------|----------------|----------------|-------|
| Phase 00 | 2-3 days | 4-5 days | +2 days (singleton inventory, hash mock, test_mode contract) |
| Phase 01 | 1-2 weeks | 2-3 weeks | +1 week (route enumeration, info-disclosure, output sanitization, pickle, SSE cap) |
| Phase 02 | 1 sprint | 1 sprint | unchanged (Pydantic alignment + expanded escape set absorbed) |
| Phase 03 | 1-2 sprints | 2 sprints | +1 sprint (per-table durability, atomic rate-limit, retention, ordering tiebreaker) |
| Phase 04 | 2 sprints | 2.5 sprints | +0.5 sprint (response_validator split, exemptions allowlist, mutation testing baseline) |
| Phase 05 | 2-3 sprints | 2-3 sprints | unchanged (sequencing flip is rearrangement, not new work) |

**Net delta:** +1 to +1.5 weeks of plan effort to close the 26 findings.

## Decision Points

1. Which option (A/B/C)?
2. If A or B — should revisions happen now (synchronous, before /ck:cook) or in parallel (revise Phase 01 while implementing Phase 00)?
3. CC5 (Phase 05 sequencing flip): swap order with Phase 04 Sprint 1, or keep current order and accept "answer_patches becomes permanent" risk?
4. Is the 250 LOC threshold a researcher recommendation or a project-wide rule? CLAUDE.md says 200; Phase 04 says 250; response_validator at 430 LOC is silent.

## Unresolved Questions

1. Pickle RCE in `legal_graph` — when does it actually get fixed? Plan says "moved" but no timeline for replacing `pickle.load`.
2. Does HVHQ deployment have nginx-with-TLS or plaintext HTTP? Determines whether token sniffing is in-scope (M3 CORS, O3 plaintext token).
3. Are there any production deployments using current localhost-gate `/prompts/reload`? Migration to Bearer breaks them silently.
4. What is the user-facing SLA for `/models/change` propagation? 10s metadata vs 35-65s actual model serving.
5. Phase 04 Sprint 2 ordering: kb_manager → context → ask, or parallel? Plan ambiguous.

**Status:** DONE_WITH_CONCERNS
**Summary:** All 3 red-team reviewers concur the plan is insufficient as-written. 26 critical findings + 8 cross-phase contradictions identified. Plan needs +1 to +1.5 weeks of revisions for production-grade output. User decision required on revision option (A/B/C) before proceeding to /ck:cook.
