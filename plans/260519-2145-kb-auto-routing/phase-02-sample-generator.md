---
phase: 2
title: "Sample generator"
status: pending
priority: P2
effort: "1d"
dependencies: [1]
---

# Phase 2: LLM-Assisted Sample Generator

## Overview

Offline script + admin endpoint: sample 5-10 chunks đại diện từ KB → LLM (đang load) sinh 15 candidate queries → admin duyệt/sửa → ≥8 → set `go_live=true`. Giảm ma sát descriptor authoring.

## Requirements

**Functional:**
- Script `scripts/generate-kb-samples.py` chạy offline 1 lần per KB.
- Endpoint `POST /kbs/{kb}/generate-samples` (admin only) trigger script.
- Output: 15 candidates returned, admin chọn ≥8 → `set_sample_queries()` + `set_go_live(true)`.
- Idempotent: re-run cho KB đã có samples thì append + dedupe, không overwrite.

**Non-functional:**
- Use existing LLM (Gemma/Vistral via llama-cpp), không gọi cloud.
- LLM call max 1 lần per KB chạm script — không trong critical path /ask.
- Generation time tolerance: ≤60s per KB.

## Architecture

```
scripts/generate-kb-samples.py
  • Load KB chunks via load_docs_for_kb()
  • Sample K representative chunks (random or top-K by length)
  • Build prompt: "Generate 15 diverse Vietnamese questions a user might ask..."
  • Call LLM (reuse llm_loader from app state)
  • Parse output → list[str], dedupe
  • Output JSON: {"kb": <name>, "candidates": [...]}

routes/knowledge_base.py
  POST /kbs/{kb}/generate-samples → invoke script logic
  POST /kbs/{kb}/sample-queries → admin saves approved subset
                                  triggers descriptor re-embed (Phase 3)
                                  triggers go_live check
```

## Related Code Files

- **Create:** `scripts/generate-kb-samples.py`
- **Create:** `core/kb_sample_generator.py` (logic shared between script + endpoint, ~120 LOC)
- **Modify:** `routes/knowledge_base.py` (2 new endpoints)
- **Create:** `tests/test_kb_sample_generator.py`

## TDD Implementation Steps

### Step 1 — Write failing tests for chunk sampling logic
- `test_kb_sample_generator.py`:
  - `test_sample_chunks_returns_k_chunks`
  - `test_sample_chunks_handles_short_kb` (KB <K chunks → return all)
  - `test_sample_chunks_deterministic_with_seed`

### Step 2 — Implement chunk sampling
- `sample_representative_chunks(docs, k=10, seed=42)`.
- Run tests — pass.

### Step 3 — Write failing tests for prompt builder
- `test_build_sample_generation_prompt_includes_chunks`
- `test_build_sample_generation_prompt_requests_vietnamese`
- `test_build_sample_generation_prompt_requests_n_diverse_queries`

### Step 4 — Implement prompt builder
- `build_prompt(chunks, kb_display_name, n=15)`.
- Run tests — pass.

### Step 5 — Write failing tests for LLM output parser
- `test_parse_llm_output_extracts_numbered_list`
- `test_parse_llm_output_dedupes_similar_queries` (cosine threshold)
- `test_parse_llm_output_handles_malformed`

### Step 6 — Implement parser
- Regex/line-split + dedup via embedding similarity (reuse bge-m3).
- Run tests — pass.

### Step 7 — Integration test (LLM mocked)
- `test_generate_samples_end_to_end_with_mock_llm`
- Mock `llm_loader().__call__()` → return canned response.
- Verify: KB receives 15 candidates, no actual LLM call.

### Step 8 — Endpoint tests
- `test_post_generate_samples_requires_admin`
- `test_post_sample_queries_validates_min_count` (reject if <1; full <8 check is in Phase 1)
- `test_post_sample_queries_triggers_go_live_when_threshold_met`

### Step 9 — Implement endpoints + Manual smoke test
- 2 endpoints in `routes/knowledge_base.py`.
- Run on real LLM with `chucdanh` KB → verify 15 candidates Vietnamese, on-topic.

## Success Criteria

- [ ] All unit tests pass (≥12 tests)
- [ ] Endpoint admin-gated (returns 403 without admin role)
- [ ] Real LLM smoke test produces 15 plausible Vietnamese candidates for `chucdanh`
- [ ] `set_go_live(true)` succeeds when admin saves ≥8 samples
- [ ] Re-run script appends + dedupes, không overwrite

## Risk Assessment

| Risk | Mitigation |
|---|---|
| LLM sinh candidates kém chất lượng | Admin review/edit step bắt buộc — script là gợi ý, không tự động set go_live |
| LLM 60s timeout không đủ | Async endpoint + polling status; or run script offline trước |
| Vietnamese tokenization edge cases | Dedupe via embedding similarity, không phụ thuộc string match |
| LLM hallucinate question không liên quan KB | Đó là lý do có admin review |
