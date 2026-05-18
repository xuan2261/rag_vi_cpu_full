# Phase 05: Retrieval and Legal Reference Hardening

## Context Links

- Plan: [plan.md](./plan.md)
- Backend research: [research/backend-answer-quality-follow-up.md](./research/backend-answer-quality-follow-up.md)
- Search tests: `tests/test_search.py`
- Quality tests: `tests/test_quality_fixes_r3.py`

## Overview

- Priority: Medium
- Status: Completed
- Goal: Reduce fragility for sparse queries and preserve valid legal cross-references without weakening hallucination stripping.

## Key Insights

- `thi lại` had low rerank confidence but correct answer due existing context filters.
- `trưởng khoa` has wording mismatch: user phrase is person role, source phrase is `Các khoa giảng viên`.
- `clean_response_text()` strips `Điều N` not found in `ctx_articles`; this protects against hallucination but can be brittle if metadata is incomplete.

## Requirements

- Add short, targeted query expansions for `thi lại` and `trưởng khoa`.
- Do not add a new retrieval pipeline.
- Preserve hallucinated article stripping behavior.
- Enrich valid article evidence passed to `clean_response_text()` without changing response schema.
- Add tests before/with implementation.

## Architecture

Use existing query expansion in `core/query.py`. Add only observed sparse-query expansions:

```py
"thi lại" -> "điểm đánh giá học phần dưới 5,0 điểm thi kết thúc học phần dưới 5,0 lần thứ hai"
"trưởng khoa" -> "các khoa giảng viên nhiệm vụ của các khoa"
```

For legal references, keep `clean_response_text(text, question, ctx_articles)` API if possible. Build richer `ctx_articles` at callers from:

- `meta.article`
- `meta.article_full`
- safe first context/source line if available

## Related Code Files

- Modify: `core/query.py`
- Modify: `routes/ask.py`
- Modify: `routes/ask_streaming_handler.py`
- Modify: `core/text_processing.py` only if caller enrichment is insufficient
- Modify: `tests/test_search.py`
- Modify: `tests/test_quality_fixes_r3.py`

## Implementation Steps

1. Add tests for query expansion terms in `tests/test_search.py` or a new query-focused test.
2. Add minimal expansions in `core/query.py`.
3. Add legal reference tests: valid `Điều 6` preserved when included in enriched context evidence; hallucinated `Điều 85` still stripped.
4. Update `ctx_articles` construction in streaming and sync paths to include richer article evidence.
5. If needed, adjust `clean_response_text()` only narrowly to consume richer strings.
6. Run targeted tests and inspect latest 10-query outputs.

## Todo List

- [x] Add expansion tests for `thi lại` and `trưởng khoa`.
- [x] Add legal positive/negative tests.
- [x] Implement query expansions.
- [x] Enrich `ctx_articles` in both `/ask` and `/ask/stream`.
- [x] Verify no noisy retrieval regression in existing tests.

## Completion Evidence

- Python compile passed for changed Python files.
- Targeted pytest passed as part of validation: `75 passed, 1 skipped`.
- Full pytest passed: `495 passed, 2 skipped`.

## Phase Tests

```bash
python -m pytest tests/test_search.py tests/test_quality_fixes_r3.py -q
```

Optional targeted live checks after unit tests:

```bash
python index_and_run.py
# run query set: "khi nào bị thi lại?", "trưởng khoa có nhiệm vụ gì?", "kỹ sư chính cần điều kiện gì?"
```

## Success Criteria

- `expand_query("khi nào bị thi lại?")` includes exam failure terms.
- `expand_query("trưởng khoa có nhiệm vụ gì?")` includes `các khoa giảng viên` terms.
- Valid supported `Điều 6` is preserved.
- Unsupported `Điều 85` remains stripped.
- Existing context filtering tests remain green.

## Risk Assessment

- Risk: over-expansion pulls irrelevant passages. Mitigation: keep expansions short and rely on existing skip filters.
- Risk: legal validation becomes too permissive. Mitigation: paired tests for valid and hallucinated references.

## Security Considerations

- No new external input paths.
- Keep citation/reference validation defensive.

## Next Steps

- Phase 6 performs full acceptance and documents outcomes.
