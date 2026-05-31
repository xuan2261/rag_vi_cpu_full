---
phase: 03
title: "Contextual Indexing Metadata Enrichment"
status: complete
priority: P1
effort: 2d
dependencies: [phase-02]
---

# Contextual Indexing Metadata Enrichment

## Context Links

- Chunking: `core/chunking.py`
- Index build: `index_and_run.py`, KB build helpers in routes/core
- Search: `core/pipeline_executor.py`, `core/search.py`
- Context formatting: `core/context_pkg/*`, `core/search.py`

## Overview

Index enriched text with document/article/section context while preserving raw
text for LLM context. This targets lost-context chunk failures.

## Key Insights

- Existing metadata already has source, article title, role, rank, chunk_index.
- Enrichment should improve search/rerank, not pollute final answer.
- Needs backward compatibility with existing indexes.

## Requirements

- Functional:
  - Add `index_text` or equivalent enriched field for embedding/BM25.
  - Preserve `text` as source/raw chunk sent to LLM.
  - Include source title, KB, article_full, role/rank, sub_chunk info.
  - Feature flag: `CONTEXTUAL_INDEXING_ENABLED`.
  - Existing indexes without `index_text` still work.
- Non-functional:
  - No external calls.
  - Minimal increase in index size.
  - Rebuild required only when flag enabled.

## Architecture

```text
raw chunk:
  text = original article/subsection
  meta = existing metadata
  index_text = "Tài liệu: ...\nĐiều: ...\nĐối tượng: ...\nNội dung:\n{text}"

embedding/BM25 -> index_text if present else text
LLM context -> text
citations -> meta unchanged
```

## Related Code Files

- Modify: `core/chunking.py`
- Modify: index build logic in `index_and_run.py` or extracted build helper
- Modify: `core/pipeline_executor.py` BM25/rerank text selection if needed
- Modify: `core/rrf_fusion.py` only if doc id handling impacted; likely no.
- Create: `tests/test_contextual_indexing.py`
- Update: `.env.example` with optional flag

## Implementation Steps

1. Red test: chunk enrichment builds expected `index_text`.
2. Red test: existing chunk without `index_text` search path uses `text`.
3. Add config flag default `false` initially or `true` only after baseline pass.
4. Implement `build_contextual_index_text(chunk)` helper.
5. Wire embedding/BM25 build to use `index_text`.
6. Ensure reranker uses enriched text only if tests show benefit; default to
   enriched for scoring but raw for LLM context.
7. Rebuild a test KB and run eval comparison.

## Todo List

- [x] Red tests for enrichment helper.
- [x] Red compatibility test for old chunks.
- [x] Implement helper under 200 LOC impact.
- [x] Wire build path.
- [x] Add config flag and docs.
- [x] Run baseline vs contextual eval report.

## Tests

```bash
pytest tests/test_contextual_indexing.py -v
pytest tests/test_search.py tests/test_retrieval.py tests/test_context_dedup.py -v
python scripts/run_rag_accuracy_eval.py --mode retrieval --output-dir plans/260531-1826-rag-accuracy-evaluation-contextual-retrieval/reports
```

## Success Criteria

- No old-index regression.
- Golden retrieval score improves or stays equal.
- No answer citation format changes.

## Validation

- Baseline report: `reports/rag-accuracy-eval-260531-191213.json`
- Contextual raw-first report: `reports/rag-accuracy-eval-260531-194038.json`
- Comparison: `reports/contextual-indexing-comparison.md`
- Result: contextual indexing preserved baseline metrics with `article_hit=0.8421`,
  `citation_valid=0.8421`, `top3_source_hit=1.0`, and `errors=0`.
- Tests:
  - `pytest tests/test_contextual_indexing.py tests/test_rag_accuracy_golden_schema.py tests/test_rag_accuracy_eval_runner.py -v`
  - `pytest tests/test_search.py tests/test_retrieval.py tests/test_context_dedup.py -v`
  - `py_compile` for changed eval/index/retrieval files.

## Risk Assessment

- Enriched text can overweight metadata and hide body. Mitigation: keep concise
  prefix and measure article/source hit.
- Larger BM25 index. Mitigation: prefix length cap.

## Security Considerations

- Do not include absolute paths in `index_text`; use `nice_title`/basename.
- Escape/control document-derived headers if reused in prompt.

## Next Steps

Phase 4 adds confidence retry using improved retrieval signals.
