---
phase: 9
title: "Integration into /ask"
status: pending
priority: P1
effort: "1.5d"
dependencies: [3, 4, 5, 6, 7]
---

# Phase 9: Integration into /ask Endpoint

## Overview

Wire mọi piece (router + chitchat + session-lock + tiebreak + CRAG) vào `routes/ask.py`. Backward-compat: explicit `kb` field từ request bypasses auto-router (admin behavior preserved). Sentinel `kb="auto"` triggers full auto-routing flow.

## Requirements

**Functional:**
- Modify `AskReq.kb`: default đổi từ `"default"` thành `"auto"`.
- Flow điều phối trong `/ask` và `/ask/stream`:
  1. Load session_id (existing logic).
  2. Chitchat gate → bypass nếu chitchat.
  3. Session-lock check → inherit nếu apply.
  4. Auto-route (nếu chưa có kb) → get RoutingDecision.
  5. Disambiguation handling: nếu mode=DISAMBIGUATE → return special response (UI Phase 10 handles).
  6. Cross-KB rerank tiebreak nếu mode=RERANK_TIEBREAK.
  7. Run existing pipeline với resolved kb.
  8. CRAG validate → retry nếu cần.
  9. Update session_kb_state.
  10. Return response (extend với `routing_metadata` field).
- Admin override: `kb` trong request != "auto" → bypass router, pipeline runs với kb đó.
- Streaming endpoint: same flow, nhưng disambiguation/retry phải work với SSE.

**Non-functional:**
- Zero regression trên 500+ existing tests (existing kb-explicit calls vẫn work).
- Routing overhead total P95 < 100ms cho silent path.

## Architecture

```
routes/ask.py
  ├── AskReq.kb: default = "auto"  (was "default")
  └── api_ask() / api_ask_stream():
        if req.kb == "auto":
            kb_name = resolve_kb_via_router(req.question, session_id, query_emb)
            if kb_name is None:  # disambiguate
                return DisambiguationResponse(...)
        else:
            kb_name = req.kb  # admin/legacy explicit

        results = pipeline.run(kb=kb_name)

        # CRAG validation
        retry = kb_router.validate_retrieval(results, routing_decision)
        if retry.should_retry:
            results = pipeline.run(kb=retry.retry_kb)

        # Update session
        session_kb_store.update(session_id, kb_name, query_emb)

        return AskResponse(..., routing_metadata={...})

routes/ask_pipeline.py — extend `_do_retrieval()` to accept kb_name override

routes/ask_streaming_handler.py — handle disambiguation as a complete (non-streaming) response
```

## Related Code Files

- **Modify:** `routes/ask.py` (~80 lines added)
- **Modify:** `routes/ask_pipeline.py` (parametrize kb)
- **Modify:** `routes/ask_streaming_handler.py` (handle disambiguation/retry in SSE)
- **Modify:** `routes/state.py` (wire kb_router, chitchat_gate, session_kb_store)
- **Modify:** `core/app_factory.py` (init các singletons)
- **Create:** `tests/test_ask_routing_integration.py` (~25 tests)
- **Modify:** existing `tests/test_ask_*.py` — verify backward-compat

## TDD Implementation Steps

### Step 1 — Write failing tests for backward-compat
- `test_ask_with_explicit_kb_bypasses_router` (kb="chucdanh" → no router invocation)
- `test_ask_with_kb_default_legacy_string_works` (kb="default" → legacy fallback or auto-route)
- Verify all existing `tests/test_ask_*.py` pass without modification (run regression first).

### Step 2 — Write failing tests for chitchat path
- `test_ask_chitchat_returns_canned_response`
- `test_ask_chitchat_skips_router`
- `test_ask_chitchat_skips_pipeline`
- `test_ask_chitchat_does_not_update_session_kb`

### Step 3 — Implement chitchat path
- Run tests — pass.

### Step 4 — Write failing tests for session-lock path
- `test_ask_inherits_locked_kb_from_session`
- `test_ask_re_routes_after_topic_shift`
- `test_ask_pronoun_ref_inherits_kb`

### Step 5 — Implement session-lock integration
- Run tests — pass.

### Step 6 — Write failing tests for routing modes
- `test_ask_silent_route_returns_kb_in_metadata`
- `test_ask_badge_route_includes_routing_message`
- `test_ask_disambiguate_returns_disambiguation_payload`
- `test_ask_rerank_tiebreak_invokes_cross_kb_rerank`

### Step 7 — Implement routing dispatch
- Run tests — pass.

### Step 8 — Write failing tests for CRAG retry
- `test_ask_retries_with_kb2_when_rerank_low`
- `test_ask_does_not_retry_when_rerank_high`
- `test_ask_does_not_retry_for_disambiguation_resolved_query`
- `test_ask_max_one_retry_per_query`

### Step 9 — Implement CRAG retry orchestration
- Run tests — pass.

### Step 10 — Streaming endpoint tests
- `test_ask_stream_silent_route_streams_normally`
- `test_ask_stream_disambiguation_returns_complete_payload_not_stream`
- `test_ask_stream_chitchat_returns_complete_canned_response`

### Step 11 — Implement streaming integration
- Disambiguation/chitchat: bypass streaming generator, return complete JSON response.
- Run tests — pass.

### Step 12 — Full regression
- `pytest tests/ -v` → all 1146 existing + new tests pass.

<!-- Updated: Validation Session 1 — kb='default' = 'auto' redirect (loose backward-compat); 5 test files using kb='default' need fixture migration: test_refactor_rag_debugger_golden, test_analytics_sqlite_buffer, test_debug_pii_toggle, test_info_disclosure_endpoints, test_langchain_adapter -->
<!-- Updated: Phase 1 cook (2026-05-20) — fixture migration was deferred from Phase 1 to here. In Phase 1 the affected tests (test_analytics_sqlite_buffer, test_debug_pii_toggle, test_info_disclosure_endpoints, test_refactor_rag_debugger_golden, test_ask_validation, test_langchain_adapter) use 'default' as a string parameter only — they don't load a real KB and pass without modification. Apply the rename here before flipping the /ask default. Note: Phase 1 validation log lists test_langchain_adapter, but grep also finds test_ask_validation; both should be updated. -->

### Step 13 — End-to-end smoke
- Manual: 5 query types (chitchat, ambiguous, clear, multi-turn, override) → verify expected behavior.

## Success Criteria

- [ ] All ≥30 new tests pass
- [ ] All 1146 existing tests pass without modification (or fixture-updated if using `kb='default'`)
- [ ] Backward-compat: explicit `kb` request behavior unchanged
- [ ] Disambiguation response schema documented in `docs/API_REFERENCE.md`
- [ ] Routing metadata trong response: `kb_resolved`, `routing_mode`, `confidence`, `retry_triggered`, `from_session_lock`
- [ ] Manual smoke test all 5 paths pass

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Streaming response không tương thích với disambiguation payload | Disambiguation = non-stream response (fail-open) — UI handles both |
| Backward-compat break (kb="default" semantics) | Phase scout — kb="default" = legacy KB folder; map to actual go_live KB or auto-route |
| Latency regression > 100ms | Profile from start; cache query_emb across stages (chitchat → router → pipeline) |
| Race condition trong session_kb_store update | Lock per session_id |
| Existing test sử dụng kb="default" và dependency trên behavior cụ thể | Run regression first; fix tests to use explicit fixture KB hoặc adapt new behavior |
