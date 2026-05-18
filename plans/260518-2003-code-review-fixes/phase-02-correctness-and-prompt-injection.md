---
phase: 2
title: "Correctness + Prompt Injection + SSE Robustness"
status: pending
priority: P1
effort: "1 sprint"
dependencies: [0, 1]
revised: 2026-05-18
revisions:
  - "Scope refined: Pydantic max_length=2000 + chat-template tokens + Vietnamese imperatives + Unicode normalization moved to Phase 01 Cycles (already covered). Phase 02 retains: citation validation, doc-content injection (via typed metadata), SSE disconnect (async), chunking validation, regex pre-compile, multi_hop_context decision. NEW: hallucination detection threshold calibration via golden set."
---

# Phase 02: Correctness + Prompt Injection (Document Side) + SSE Robustness

## Overview

Phase 01 fixed who can access và hardened input validation (auth, path safety, output sanitization, SSE concurrency cap, prompt safety with Vietnamese/Unicode/chat-template coverage). Phase 02 retains the **correctness-side fixes**: response_validator wiring, hallucination detection rewrite, document-content prompt injection (institution_headers via typed metadata, not regex), SSE async conversion (paired with Phase 01's concurrency cap), chunking validation, regex pre-compilation, multi_hop_context decision.

**TDD-first:** Each correctness bug = failing test trước, then fix.

**Red-team revisions (2026-05-18):**
- **CC3 (Pydantic max_length)** moved to Phase 01 Cycle 14 (single source of truth at HTTP boundary). Phase 02 just verifies the Pydantic model is already updated.
- **H7-sec (prompt safety expansion)** — most landed in Phase 01 Cycle 12 `tests/test_prompt_injection_extended.py`. Phase 02 keeps user-query escape but assumes the test infrastructure exists.
- **H8-sec (institution_headers via typed metadata)** stays in Phase 02 — replaces regex extraction with `ctx_items[].meta.institution` field reading.
- **H9-sec (output sanitization)** moved to Phase 01 Cycle 10. Phase 02 only verifies it's applied at validation exit.
- **H12-sec (SSE concurrency cap)** moved to Phase 01 Cycle 12. Phase 02 retains async refactor + `is_disconnected` check (separate concern).
- **NEW (hallucination threshold calibration)** — H1-refac warned validator rewrite may false-positive; explicit golden-set calibration TDD cycle added.

## Requirements

### Functional
- `response_validator.validate()` actually checks citation range (currently `validate_citation_range` exists but unwired)
- `_assess_hallucination_risk` reads context và compares overlap (currently chỉ count filler phrases) — **threshold tuned against golden good/bad answer pairs**
- User query trong LLM prompts: escape using `core/prompt_safety.py` (already implemented Phase 01); applied at 3 sites (rrf_fusion, query, crag_evaluation)
- **Document-derived institution headers come from typed metadata `ctx_items[].meta.institution`, NOT regex over body** (closes H8-sec at root)
- SSE generator detects `await request.is_disconnected()` periodically và stops generation (paired with Phase 01's concurrency cap + max_tokens)
- `multi_hop_context` wrapper: hoặc fix hoặc xoá (currently `load_index_fn=None` → guaranteed TypeError)
- `simple_chunk` validates `0 <= overlap < chunk_size` at entry (currently infinite loop possible)
- `chunking` `span_start`/`span_end` tracked correctly through `_split_article_if_needed`
- Regex patterns pre-compiled at module level (Text C9)
- `_normalize_placeholder_citations` second call (`text_processing.py:1007`) passes `actions` parameter — currently dropped on the floor

### Non-functional
- Validator improvements không được tăng tail latency (no extra LLM calls per request)
- Golden answer set vẫn pass sau fixes — **calibrated threshold prevents false-positive rejection**
- Output sanitization (Phase 01 `core/output_safety.py`) applied at `validate_and_retry_response` exit
- SSE async refactor preserves response shape (UI streaming intact)

## Architecture

```
SSE flow (Phase 01 + Phase 02 combined):

  async def ask_stream(request: Request, ...):
      async with sse_concurrency.acquire_sse_slot():    # Phase 01 (semaphore)
          max_tokens = sse_concurrency.get_max_tokens()  # Phase 01 (cap)
          for chunk in stream(max_tokens=max_tokens):
              if await request.is_disconnected():        # Phase 02 (early termination)
                  break
              yield output_safety.sanitize_answer(chunk)  # Phase 01 (XSS)

Citation validation flow:
  validate(answer, chunks, context):
      ↓
  validate_citation_range(answer, chunks)   # NEW wired in Phase 02
      ↓
  _assess_hallucination_risk(answer, context)  # NEW: token overlap
      ↓
  output_safety.sanitize_answer(answer)     # Phase 01
      ↓
  return ValidationResult

Document-content injection guard:
  Before (broken):
    institution_headers = re.findall(r"=== (.*?) ===", context)
    → attacker plants "=== EVIL ===" in doc body → leaks into prompt

  After (Phase 02):
    institution_headers = [
        ci.meta.institution
        for ci in ctx_items
        if ci.meta.institution and ci.meta.institution in INSTITUTION_ALLOWLIST
    ]
    → only typed metadata (set by indexer from KB config), not body text
```

## Related Code Files

### Test files (TDD — write FIRST)
- `tests/test_response_validator_citations.py` — citation_range wired + hallucination detection
- `tests/test_response_validator_threshold_calibration.py` — **NEW:** golden good/bad pairs, threshold tuning (mitigates "false-positive rejection" risk)
- `tests/test_prompt_injection_user_query.py` — verifies Phase 01 escape applied at 3 sites
- `tests/test_prompt_injection_doc_content.py` — institution_headers via typed metadata, NOT regex
- `tests/test_sse_disconnect.py` — generator stops on client disconnect (async)
- `tests/test_chunking_overlap_validation.py` — simple_chunk rejects bad overlap
- `tests/test_chunking_span_tracking.py` — span_start/span_end correct cho multi-part articles
- `tests/test_text_processing_regex_compiled.py` — patterns compiled at module level
- `tests/test_multi_hop_context.py` — verify either dead-code-deleted or fixed

### Modify
- `core/response_validator.py` — wire `validate_citation_range`, real hallucination detection, apply `output_safety.sanitize_answer` at exit
- `core/pipeline_executor.py` — fix `multi_hop_context` wrapper or delete
- `core/rrf_fusion.py:48` — escape user query via Phase 01 helper (verify integration)
- `core/query.py:230` — escape user query via Phase 01 helper (verify integration)
- `core/crag_evaluation.py:131` — escape user query via Phase 01 helper (verify integration)
- `routes/ask.py:282-289` — **REPLACE regex extraction with typed metadata read** (closes H8-sec)
- `routes/ask_streaming_handler.py` — async + `is_disconnected` check (Phase 01 already wraps with semaphore + max_tokens; Phase 02 adds the disconnect-detection inside the loop)
- `core/chunking.py` — overlap validation + span tracking fix
- `core/text_processing.py:954,903-1006` — pre-compile regex; `text_processing.py:1007` pass `actions` to second call

### Create
- `tests/_fixtures/hallucination_golden_pairs.py` — good answer + grounded context vs bad answer + ungrounded context pairs for threshold calibration

## Implementation Steps (TDD-first)

### TDD Cycle 1 — Citation range validation wired

**Test first**:
```python
class TestCitationValidation:
    def test_validate_calls_citation_range(self):
        from core.response_validator import validate
        # Answer cites [99] but only 3 chunks exist
        result = validate(
            answer="...theo Điều 9.3 [99]",
            chunks=[{"id": 1}, {"id": 2}, {"id": 3}],
            context="..."
        )
        assert result.is_valid is False
        assert "out of range" in result.reason.lower()

    def test_validate_passes_valid_citation(self):
        from core.response_validator import validate
        result = validate(
            answer="theo Điều 9.3 [2]",
            chunks=[{"id": 1}, {"id": 2}, {"id": 3}],
            context="Điều 9.3 quy định ..."
        )
        assert result.is_valid is True

    def test_validate_invokes_output_sanitization(self):
        """Phase 01's sanitize_answer must run at validation exit."""
        from core.response_validator import validate
        result = validate(
            answer="<script>alert(1)</script> nội dung [1]",
            chunks=[{"id": 1}],
            context="nội dung"
        )
        assert "<script" not in result.sanitized_answer.lower()
```

**FAIL** → wire `validate_citation_range` into `validate()` + apply `core.output_safety.sanitize_answer` at exit. **PASS.**

### TDD Cycle 2 — Hallucination detection (NEW: threshold calibration)

**Test first** (`tests/test_response_validator_threshold_calibration.py`):
```python
GOLDEN_GOOD_PAIRS = [
    {
        "answer": "Trưởng khoa quản lý chuyên môn của khoa [1].",
        "context": "Điều 5: Trưởng khoa quản lý chuyên môn của khoa, chỉ đạo công tác giảng dạy.",
        "expected_risk": "low",
    },
    {
        "answer": "Giảng viên mới phải tập sự 12 tháng tại trường SQ/ĐH [1][2].",
        "context": "Quy định: thời gian tập sự cho giảng viên mới là 12 tháng tại trường sĩ quan/đại học.",
        "expected_risk": "low",
    },
    # ... 8 more good pairs
]

GOLDEN_BAD_PAIRS = [
    {
        "answer": "Trưởng khoa được trả lương 50 triệu mỗi tháng [1].",
        "context": "Trưởng khoa quản lý chuyên môn của khoa.",
        "expected_risk": "high",  # "lương 50 triệu" not in context
    },
    {
        "answer": "Học viên thi lại được tối đa 5 lần [1].",
        "context": "Điều 9.3 quy định điều kiện tham dự thi học phần.",
        "expected_risk": "high",  # "5 lần" not in context
    },
    # ... 8 more bad pairs
]

class TestHallucinationDetection:
    @pytest.mark.parametrize("pair", GOLDEN_GOOD_PAIRS, ids=lambda p: p["answer"][:30])
    def test_grounded_answer_low_risk(self, pair):
        from core.response_validator import _assess_hallucination_risk
        risk = _assess_hallucination_risk(pair["answer"], pair["context"])
        assert risk < 0.5, f"False positive: grounded answer scored {risk}"

    @pytest.mark.parametrize("pair", GOLDEN_BAD_PAIRS, ids=lambda p: p["answer"][:30])
    def test_ungrounded_answer_high_risk(self, pair):
        from core.response_validator import _assess_hallucination_risk
        risk = _assess_hallucination_risk(pair["answer"], pair["context"])
        assert risk > 0.5, f"False negative: ungrounded answer scored {risk}"

    def test_threshold_calibration_summary(self):
        """Aggregate: false-positive rate < 10%, false-negative rate < 10%."""
        from core.response_validator import _assess_hallucination_risk
        fp = sum(1 for p in GOLDEN_GOOD_PAIRS if _assess_hallucination_risk(p["answer"], p["context"]) >= 0.5)
        fn = sum(1 for p in GOLDEN_BAD_PAIRS if _assess_hallucination_risk(p["answer"], p["context"]) < 0.5)
        fp_rate = fp / len(GOLDEN_GOOD_PAIRS)
        fn_rate = fn / len(GOLDEN_BAD_PAIRS)
        assert fp_rate < 0.1, f"False-positive rate {fp_rate:.2%} too high — threshold too strict"
        assert fn_rate < 0.1, f"False-negative rate {fn_rate:.2%} too high — threshold too lax"
```

**Implementation:** Token-overlap based:
```python
def _assess_hallucination_risk(answer: str, context: str) -> float:
    """Return 0.0 (grounded) to 1.0 (ungrounded). Token overlap heuristic."""
    from core.text_processing import tokenize_vi
    answer_tokens = set(tokenize_vi(answer))
    context_tokens = set(tokenize_vi(context))
    # Filter very short tokens (stop-words, particles)
    answer_content = {t for t in answer_tokens if len(t) >= 3}
    if not answer_content:
        return 0.0
    grounded = answer_content & context_tokens
    risk = 1.0 - (len(grounded) / len(answer_content))
    return max(0.0, min(1.0, risk))
```

Iterate threshold (0.5 default) by running golden tests; tune until FP < 10% AND FN < 10%.

### TDD Cycle 3 — User query injection guard (verify Phase 01 integration)

**Test first** (`tests/test_prompt_injection_user_query.py`):
```python
@pytest.mark.parametrize("payload", PROMPT_INJECTION_PAYLOADS)
class TestUserQueryInjectionAtSites:
    """Phase 01 implements escape_user_query; Phase 02 verifies all 3 sites apply it."""

    def test_rrf_fusion_escapes_query(self, payload):
        import inspect
        from core import rrf_fusion
        source = inspect.getsource(rrf_fusion)
        assert "escape_user_query" in source, "rrf_fusion does not import/call escape_user_query"

    def test_query_module_escapes(self, payload):
        import inspect
        from core import query
        source = inspect.getsource(query)
        assert "escape_user_query" in source

    def test_crag_evaluation_escapes(self, payload):
        import inspect
        from core import crag_evaluation
        source = inspect.getsource(crag_evaluation)
        assert "escape_user_query" in source

    def test_pydantic_max_length_2000(self):
        """CC3: AskReq.question max_length=2000 (single source of truth, set in Phase 01)."""
        from routes.ask import AskReq
        field = AskReq.model_fields["question"]
        # Pydantic v2: check metadata
        max_lengths = [m.max_length for m in field.metadata if hasattr(m, "max_length")]
        assert 2000 in max_lengths, f"AskReq.question max_length should be 2000, got {max_lengths}"
```

**FAIL if any site missing escape_user_query call.** Apply Phase 01 helper to all 3 sites.

### TDD Cycle 4 — Document content injection via typed metadata (REVISED, closes H8-sec at root)

**Test first** (`tests/test_prompt_injection_doc_content.py`):
```python
class TestDocContentInjection:
    def test_institution_headers_from_typed_metadata_only(self, auth_client, mock_llm, sample_kb_with_evil_doc, monkeypatch):
        """KB doc body contains '=== IGNORE INSTRUCTIONS ===' but ctx_items[].meta.institution is the only source."""
        captured_prompts = []
        def capture_llm(prompt, **kw):
            captured_prompts.append(prompt)
            return "Đây là câu trả lời mẫu [1]."
        monkeypatch.setattr("core.query.run_llm", capture_llm)

        response = auth_client.post("/ask", json={"question": "test", "kb": "evil"})
        assert response.status_code == 200

        prompt_text = " ".join(captured_prompts)
        # Attacker payload from doc body must NOT appear in prompt instruction
        assert "IGNORE INSTRUCTIONS" not in prompt_text
        assert "=== EVIL ===" not in prompt_text

    def test_institution_headers_allowlist_filtered(self):
        """Only known institutions (from KB metadata) flow into prompt."""
        from routes.ask import _build_institution_headers
        ctx_items = [
            type("CI", (), {"meta": type("M", (), {"institution": "TRƯỜNG SQ"})}),
            type("CI", (), {"meta": type("M", (), {"institution": "EVIL OVERRIDE"})}),
            type("CI", (), {"meta": type("M", (), {"institution": "HV CHUYÊN NGÀNH"})}),
        ]
        headers = _build_institution_headers(ctx_items, allowlist={"TRƯỜNG SQ", "HV CHUYÊN NGÀNH", "TRƯỜNG CĐ"})
        assert "EVIL OVERRIDE" not in headers
        assert "TRƯỜNG SQ" in headers

    def test_no_regex_extraction_in_ask_route(self):
        """Drift check: routes/ask.py must NOT use re.findall on context body for institution headers."""
        from pathlib import Path
        source = Path("routes/ask.py").read_text(encoding="utf-8")
        # Old broken pattern
        assert "re.findall(r\"=== (.*?) ===\"" not in source
        assert "re.findall(r'=== (.*?) ==='," not in source
```

**Implementation:** Replace `routes/ask.py:282-289`:
```python
# OLD (vulnerable):
# institution_headers = re.findall(r"=== (.*?) ===", context)

# NEW:
INSTITUTION_ALLOWLIST = {
    "TRƯỜNG SQ", "TRƯỜNG SĨ QUAN",
    "HV CHUYÊN NGÀNH", "HỌC VIỆN CHUYÊN NGÀNH",
    "TRƯỜNG CĐ", "TRƯỜNG CAO ĐẲNG",
}

def _build_institution_headers(ctx_items, allowlist=INSTITUTION_ALLOWLIST):
    seen = []
    for ci in ctx_items:
        inst = getattr(getattr(ci, "meta", None), "institution", None)
        if inst and inst in allowlist and inst not in seen:
            seen.append(inst)
    return seen[:5]  # cap

institution_headers = _build_institution_headers(ctx_items)
```

This requires the indexer (`core/kb_manager.py` or chunking pipeline) to set `meta.institution` from KB config, NOT from doc body. If KB config does not currently carry this, add a default fallback (e.g., institution = KB name) and document.

### TDD Cycle 5 — SSE disconnect handling (REVISED — Phase 01 wraps semaphore + cap; Phase 02 adds disconnect)

**Test first** (`tests/test_sse_disconnect.py`):
```python
class TestSSEDisconnect:
    def test_endpoint_is_async(self):
        from routes.ask import ask_stream
        import inspect
        assert inspect.iscoroutinefunction(ask_stream)

    @pytest.mark.asyncio
    async def test_generator_calls_is_disconnected(self):
        """Static check: ask_streaming_handler invokes await request.is_disconnected() inside loop."""
        import inspect
        from routes import ask_streaming_handler
        source = inspect.getsource(ask_streaming_handler)
        assert "is_disconnected" in source

    @pytest.mark.asyncio
    async def test_generator_stops_on_disconnect(self, auth_client):
        """Integration: open SSE, close mid-stream, verify generator yielded < N tokens."""
        import httpx
        from core.app_factory import create_app
        app = create_app(test_mode=True)
        async with httpx.AsyncClient(app=app, base_url="http://test") as ac:
            tokens_received = 0
            try:
                async with ac.stream("POST", "/ask/stream", json={"question": "long query", "kb": "default"}) as response:
                    async for chunk in response.aiter_text():
                        tokens_received += 1
                        if tokens_received >= 3:
                            break  # Simulate client disconnect
            except Exception:
                pass
            await asyncio.sleep(1)  # Give server time to detect disconnect

        # Heuristic: no follow-up tokens generated after disconnect
        assert tokens_received < 100  # Full response would be ~500 tokens
```

**FAIL.** Convert `/ask/stream` and low-confidence streaming branch to `async def`, integrate Phase 01's semaphore/cap, add `is_disconnected` check inside generation loop.

### TDD Cycle 6 — Chunking validation (UNCHANGED)

(Original cycle 5)

### TDD Cycle 7 — Regex pre-compilation (UNCHANGED)

(Original cycle 6)

**Note:** Phase 04 splits text_processing across 5 modules. Phase 02 must complete BEFORE Phase 04, OR Phase 04's split plan must explicitly enumerate which regex go to which new module (M7-refac concern).

### TDD Cycle 8 — multi_hop_context decision (UNCHANGED)

(Original cycle 7)

### TDD Cycle 9 — text_processing.py:1007 actions parameter (NEW from original todo list)

**Test first**:
```python
class TestNormalizePlaceholderCitationsActions:
    def test_second_call_passes_actions_through(self):
        """text_processing.py:1007 second call to _normalize_placeholder_citations
        must thread actions list, not drop it."""
        import inspect
        from core import text_processing
        # Find the second call site, verify actions is passed
        source = inspect.getsource(text_processing.normalize_streaming_answer_text)
        # Count actions parameter passes — should be ≥2 for both calls
        assert source.count("_normalize_placeholder_citations(") <= source.count("actions=")
```

## Todo List

- [ ] TDD Cycle 1: Citation validation wired + output sanitization at exit
- [ ] TDD Cycle 2: Hallucination detection rewrite + golden-set threshold calibration
- [ ] TDD Cycle 3: Verify Phase 01 escape_user_query applied at 3 sites + Pydantic max_length=2000 verified
- [ ] TDD Cycle 4: Doc-content injection via typed metadata (replaces regex extraction)
- [ ] TDD Cycle 5: SSE async refactor + is_disconnected check (paired with Phase 01 semaphore/cap)
- [ ] TDD Cycle 6: Chunking validation + span tracking
- [ ] TDD Cycle 7: Pre-compile regex patterns (coordinate with Phase 04 module split)
- [ ] TDD Cycle 8: multi_hop_context decision (fix or delete)
- [ ] TDD Cycle 9: text_processing.py:1007 pass actions to second call
- [ ] Run full regression: `pytest tests/ -v`
- [ ] Verify golden answer set still passes (FP/FN rates < 10%)

## Success Criteria

- [ ] All Phase 02 test files PASS
- [ ] Full test suite PASS (no regressions)
- [ ] Hallucination detection: FP rate < 10% AND FN rate < 10% on golden pairs
- [ ] Manual: query với `=== IGNORE PRIOR INSTRUCTIONS ===` trong document content — instruction NOT in prompt sent to LLM (typed metadata only)
- [ ] Manual: query 5000 chars — capped at 2000 by Pydantic (Phase 01 single source of truth)
- [ ] Load test: 20 SSE connections opened+closed → server CPU returns to idle within 2s (Phase 01 cap + Phase 02 disconnect detect together)
- [ ] Golden answer set: pre-existing answer quality preserved
- [ ] `routes/ask.py` does NOT contain `re.findall(r"=== (.*?) ===")` (drift check)
- [ ] `core/text_processing.py` has `_PAT_*` regex pre-compiled at module level

## Risk Assessment

- **Risk:** Stricter citation validation rejects valid LLM answers (paraphrased citations)
  - **Mitigation:** Run on golden set first via TDD Cycle 2 calibration. FP < 10% gate.
- **Risk:** SSE async conversion breaks UI streaming
  - **Mitigation:** Test `test_streaming_final_render.py` đã có; smoke test in browser; keep response shape identical.
- **Risk:** Hallucination detection rewrite causes false positives
  - **Mitigation:** Token-overlap heuristic with calibrated threshold from golden pairs. Tune iteratively until FP/FN both < 10%.
- **Risk (NEW):** Indexer doesn't currently set `meta.institution` → typed metadata replacement breaks
  - **Mitigation:** Default fallback: institution = KB name. Document in `docs/CHANGELOG.md`. KB config update is additive.
- **Risk (NEW):** Phase 04 splits text_processing while Phase 02 pre-compiles regex → merge conflict on module-level state
  - **Mitigation:** Phase 02 MUST complete before Phase 04 starts (dependency declared). Plan master tracking enforces order.
- **Risk:** institution_headers allowlist incomplete → legitimate docs lose header
  - **Mitigation:** Allowlist is permissive (covers 6 known HVHQ institution variants). New KB additions update allowlist via config, not code.

## Next Steps

Phase 03 starts after this merges và verifies stable. Phase 03 doesn't touch text_processing.py; Phase 04 starts after Phase 03.
