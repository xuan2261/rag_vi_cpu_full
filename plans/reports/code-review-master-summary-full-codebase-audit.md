# Code Review Master Summary — Full Codebase Audit

Date: 2026-05-18
Scope: Full HVHQ RAG codebase (16,597 LOC across 50+ Python files)
Approach: Parallel audit with 4 specialized reviewers

## Reviewers & Reports

| Reviewer | Scope | Report |
|----------|-------|--------|
| Pipeline Core | core/search.py, query.py, context.py, pipeline_executor.py, semantic_router.py, response_validator.py, pipelines/, adapters/ | [code-review-pipeline-core.md](code-review-pipeline-core.md) |
| HTTP Routes | routes/* + core/app_factory.py + core/responses.py + core/health.py | [code-review-http-routes.md](code-review-http-routes.md) |
| Text/Utils | core/text_processing.py, chunking.py, legal_graph.py, rag_debugger.py, rag_logger.py, qa.py | [code-review-text-processing-chunking-debugger-logger-utilities.md](code-review-text-processing-chunking-debugger-logger-utilities.md) |
| State/Infra | core/config_values.py, app_config.py, kb_manager.py, cache.py, model_initializer.py, conversation_memory.py, prompt_manager.py, model_performance_tracker.py | [code-review-state-infra.md](code-review-state-infra.md) |

## Headline Counts

| Severity | Pipeline | Routes | Text/Utils | State/Infra | **Total** |
|----------|----------|--------|------------|-------------|-----------|
| Critical | 5 | 10 | 11 | 6 | **32** |
| Important | 12 | 20 | 7 | 8 | **47** |
| Quality | 8 | ~12 | 13 | 4 | **~37** |

## Top 10 Blockers (must fix before any production deployment)

| # | Finding | Location | Severity | Why blocking |
|---|---------|----------|----------|--------------|
| 1 | No auth on admin endpoints | routes/debug.py, system_config.py, models.py, knowledge_base.py | Critical | Anyone reachable → delete KBs, swap models, RCE chain |
| 2 | Path traversal in upload + delete | routes/knowledge_base.py:322,353; app_factory.py:79 | Critical | Arbitrary file write/delete on disk |
| 3 | Arbitrary model path load → RCE | routes/models.py:145; embedding_migration_routes.py:218 | Critical | Pair with #2 → upload+load malicious model |
| 4 | Pickle deserialization | core/legal_graph.py:338; bm25_*.pkl in load path | Critical | RCE if attacker writes index file |
| 5 | Cross-tenant session leak | routes/ask.py:805 (/ask/session/{id}) | Critical | Free-form session_id → read others' history |
| 6 | Concurrent rerank score corruption | core/pipeline_executor.py:407 (chunk dicts in shared cache) | Critical | Two requests corrupt each other's scores |
| 7 | Log file path = env var → arbitrary write | core/rag_logger.py:122 (RAG_LOG_FILE) | Critical | Overwrite system files via env or hot-reload |
| 8 | AppConfig.save_config non-atomic | core/app_config.py | Critical | JSON corruption on concurrent setting writes |
| 9 | PromptManager.reload non-atomic swap | core/prompt_manager.py | Critical | Hard-coded fallback prompt during reload |
| 10 | SSE generator ignores client disconnect | routes/ask_streaming_handler.py:116 | High | Trivial DoS — open+close N streams pin CPU |

## Cross-cutting Themes

### Theme 1 — No security boundary
Project assumes "internal LAN = trusted." 50+ mutation endpoints with no auth, weak input validation in some places (kb_name regex too permissive), CORS wildcards on streaming, exception text leaked in error responses. **Decision needed:** is this kiosk (single-user localhost) or multi-user LAN? Threat model determines fix priority.

### Theme 2 — Concurrency was an afterthought
Singletons mutate without locks (AppState, RAGContext, kb_manager). Cache writes outside locks (model_performance_tracker, app_config). Hot-reload conflicts with in-flight requests. ~10 race conditions found across 4 reports. **Pattern fix:** atomic swap (build new dict → swap reference under lock), per-request copies, RLock around full mutate-read transaction.

### Theme 3 — File size discipline broken
6 files exceed 200-LOC guideline by 3-5x:
- text_processing.py 1057 (5x)
- routes/ask.py 888 (4x)
- rag_debugger.py 707 (3.5x)
- core/search.py 617, kb_manager.py 597, context.py 576

Concrete split plans provided in pipeline & text/utils reports.

### Theme 4 — Tech debt: hardcoded answer rewrites
~400 LOC in text_processing.py hardcodes Vietnamese legal answer outputs (`_rewrite_starter_lecturer_answer`, `_rewrite_exam_eligibility_answer`, etc.). These are symptoms of prompt + retrieval problems that should be fixed at the source. Brittle — any change to docs/LLM/wording breaks them. **Recommendation:** isolate to `core/answer_patches.py` now, schedule deletion phase.

### Theme 5 — Dead code accumulating
- core/legal_graph.py 475 LOC — only test references, no production caller
- routes/system_config.py:208-238 — `try: pass` no-op
- routes/models.py:106-131 — old models/ directory scan
- AppState `_app_state` global shadows `AppState._instance`
- Duplicate stopword lists, duplicate diacritic strippers, duplicate citation builders

### Theme 6 — Prompt injection unguarded
3+ sites interpolate raw user query into LLM prompts without escape/length cap (rrf_fusion.py:48, query.py:230, crag_evaluation.py:131). One site interpolates document-extracted strings into the prompt (routes/ask.py:282 `=== ... ===` regex from context).

## Suggested Fix Order (4 phases)

**Phase 1 — Security blockers (1 sprint, ~1 week)**
- Auth gate for all mutation endpoints (replicate prompts.py localhost guard or proper token)
- Path traversal: tighten kb_name regex + Path.resolve().is_relative_to() everywhere
- Replace pickle in legal_graph.py with JSON+npz
- Restrict model paths to LLM_MODELS_DIR allowlist
- Validate session_id ownership for /ask/session/{id}

**Phase 2 — Correctness bugs (1 sprint)**
- Wire response_validator.validate_citation_range() into validate()
- Fix multi_hop_context wrapper TypeError
- Fix simple_chunk infinite loop guard
- Fix span_start/span_end off-by-one in chunking
- Sanitize user query/header strings before LLM prompt
- SSE: detect client disconnect

**Phase 3 — Concurrency (1 sprint)**
- Atomic swap in PromptManager.reload, AppConfig.save_config
- Lock AppState mutators
- Background queue for rag_debugger trace writes
- Fix model_performance_tracker dict iteration race

**Phase 4 — Refactor & cleanup (2 sprints)**
- Split text_processing.py → 5 modules (with backward-compat re-exports)
- Split rag_debugger.py → core/debug/ package
- Decide fate of legal_graph.py
- Schedule deletion of answer_patches.py layer (after fixing prompt + retrieval root cause)

## Tracked tasks

See task list (TaskCreate items #1-#6):
1. Fix path traversal vulnerabilities (5+ sites)
2. Fix concurrency/thread-safety in singletons
3. Refactor oversized modules (200-line rule)
4. Fix RAG correctness bugs
5. Remove dead code and tech debt
6. Add auth/admin gate to mutation endpoints

## Unresolved questions (for user decision)

1. **Deployment threat model:** localhost-only kiosk, internal LAN, or external? Determines severity of all auth/path-traversal findings.
2. **Multi-tenancy:** Is `session_id` expected to isolate users, or is this single-user assistant?
3. **Uvicorn workers:** Single worker (so AppState OK) or multi-worker (AppState becomes broken — `/models/change` won't propagate)?
4. **legal_graph.py:** Plan to wire into production soon, or experimental dead code to delete?
5. **Answer patches layer:** Was this added because prompt + retrieval fixes were tried and failed, or as a quick demo patch?
6. **Debug PII retention:** Process-wide policy needed for `debug/*.json` rotation/expiry?
