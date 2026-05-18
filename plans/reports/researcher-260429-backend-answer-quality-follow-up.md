# Research Report: Backend Answer Quality Follow-up

---
date: 2026-04-29
scope: planning-only, no code changes
work-context: D:\\NCKH_2025\\rag_vi_cpu_full
---

## Executive Summary

Recommendation rank:
1. **Measure before changing**: add artifact/unit tests that classify `raw -> cleaned -> final` changes by action. Current `stream_final_changed` likely over-counts harmless `<think>` stripping / whitespace. Do not chase 9/10 as bug.
2. **Fix legal article stripping narrowly** in `clean_response_text()` if valid `Điều 6` lost for kỹ sư chính. Current regex can remove `theo Điều N` entirely when `ctx_articles` missing/partial. Safer: validate against both `ctx_articles` and context/text fallback; never strip when no reliable valid set.
3. **Improve low-confidence retrieval with query-specific keyword/section routing**, not model changes. `thi lại` and `trưởng khoa` are sparse phrase queries; reranker scores are low despite usable passages.
4. **Keep scope phrase for trưởng khoa in final normalizer**, but make action observable and test exact variants. Current scope fix works for debug artifact, but actions don't record it.

Source credibility: code is authoritative, tests are intended behavior, debug sessions are production-like evidence but local/artifact-bound. No external docs needed; this is codebase root-cause research.

## Sources Consulted

| Source | Credibility | Use |
|---|---:|---|
| `core/text_processing.py` | High | Final answer cleaning, citation/article stripping, scope phrase |
| `routes/ask_streaming_handler.py` + `routes/ask.py` | High | Streaming/sync pipeline path and divergence |
| `core/search.py`, `core/context.py`, `core/pipeline_executor.py`, `core/query.py` | High | Retrieval, rerank, context shaping, expansion |
| `tests/test_streaming_final_render.py`, `test_quality_fixes_r3.py`, `test_search.py`, `test_quality_fixes_r2.py` | High | Existing regression intent |
| `debug/debug_session_debug_*.json` latest 10 | Medium | Real observed Qwen3 behavior; local artifacts only |

## Key Findings

### 1. `stream_final_changed` in 9/10 queries

Likely not one issue. It mixes harmless and meaningful transformations.

Observed latest 10 debug sessions:
- `raw_stream_answer != final_answer`: **10/10** mainly because raw includes `<think>...</think>` and formatting spaces.
- `cleaned_answer != final_answer`: only **3/10** (`fixed_repeated_condition_phrase`, `rewrote_exam_eligibility_from_context`, `trưởng khoa` scope insertion). So if metric says 9/10, metric probably compares raw stream to final.

Affected functions:
- `routes/ask_streaming_handler.py:create_streaming_response_generator()` lines ~176-188: `raw_stream_answer -> clean_response_text -> normalize_streaming_answer_text`.
- `core/text_processing.py:clean_response_text()` lines ~661-777: strips think blocks, echo, meta, hallucinated articles, whitespace.
- `core/text_processing.py:normalize_streaming_answer_text()` lines ~588-626: final structural normalization.

Root cause:
- Streaming sends incremental content before final normalization. Final answer is intentionally post-processed.
- Qwen3 emits `<think>` blocks; raw always differs.
- `normalization_actions` only records some transforms; `_correct_truong_khoa_scope()` changes text without action, so metric/debug under-explains changes.

Minimal approach:
1. Keep final normalization; do not remove.
2. Redefine metric/test into buckets:
   - `raw_to_clean_changed`: expected for Qwen3 think stripping.
   - `clean_to_final_changed`: actual final-normalizer impact.
   - `semantic_changed_actions`: only non-format actions.
3. Add action logging for scope correction if touched later. KISS: no streaming re-architecture.

### 2. Possible stripping of legal reference `Điều 6` in kỹ sư chính answer

Affected function:
- `core/text_processing.py:clean_response_text()` lines ~680-693.

Risky regex:
```py
re.sub(r'(?:theo |tại )?Điều\s+(\d+)\.?\s*', _replace_hallucinated, text)
```

Root cause hypothesis:
- Valid article refs are derived only from `ctx_articles = [item.meta.article]` in streaming/sync.
- If a valid source is present in passage body/title but `meta.article` is missing, truncated, or not the article that contains `Điều 6`, `valid_nums` excludes 6 and the cleaner deletes the reference.
- In debug sample for `kỹ sư chính`, no strip occurred (`cleaned == final`, actions empty), but the code path is brittle.

Minimal approach:
1. Add failing unit test first: answer mentions `Điều 6`, `ctx_articles` includes source/body path where Điều 6 is valid or absent metadata case.
2. Patch only validator extraction, not prompt:
   - Prefer `meta.article`, `meta.article_full`, and first line/body from `ctx_items` if available. Since `clean_response_text()` only accepts `ctx_articles`, minimal API-compatible option: pass richer strings from callers: include `item.meta.article` **and** `item.meta.article_full` **and** first text line.
   - Or add optional `context`/`ctx_texts` arg to `clean_response_text`; larger change, less KISS.
3. Never strip `Điều N` if `valid_nums` is empty. Already true. Extend: if valid set is suspiciously incomplete and answer citation `[n]` maps to a source with that article in body, keep.

### 3. Low-confidence retrieval for `thi lại`

Evidence:
- Debug: best rerank ~0.201 for `khi nào bị thi lại?`, yet final answer is relevant.
- Existing tests already target context shaping: `test_thi_lai_query_prefers_section_two_conditions`, skips voluntary study noise.

Affected functions:
- `core/query.py:expand_query()` lines ~108-165: no retake-specific expansion.
- `core/search.py:_select_relevant_subsection()` lines ~165-217: has `asks_retake` and keeps section 2.
- `core/search.py:_should_skip_for_query()` lines ~247-272: hard filters noisy voluntary context.
- `core/pipeline_executor.py:rerank_passages()` lines ~421-431: low-confidence flag only logs/marks; prompt does not appear to consume it.

Root cause:
- Short colloquial query (`thi lại`) semantically under-specifies the legal section; BM25/embedding may retrieve related exam/học lại noise.
- Reranker score low because query/passage wording mismatch: passage says `dự thi hai lần`, `lần thứ hai là thi lại`, `điểm đánh giá học phần dưới 5,0`.

Minimal approach:
1. Add retake synonyms to `EDU_EXPANSIONS` or a small intent-specific query expansion:
   - `thi lại` -> `dự thi hai lần lần thứ hai điểm đánh giá học phần dưới 5,0 điểm thi kết thúc học phần dưới 5,0`.
2. Keep existing subsection filter. No new retrieval pipeline.
3. Optional: in `rerank_passages()`, after low-confidence flag, do not change answer; only include debug/metadata. Avoid prompt warning unless user-facing quality requires it.

### 4. Low-confidence retrieval + scope phrase for `trưởng khoa`

Evidence:
- Debug: best rerank ~0.389, near low-confidence threshold; final answer relevant.
- `_correct_truong_khoa_scope()` inserted `Theo mục các khoa giảng viên, nhiệm vụ:` but recorded no action.

Affected functions:
- `core/search.py:_select_relevant_subsection()` lines ~201-203: selects `Các khoa giảng viên` section.
- `core/search.py:_should_skip_for_query()` lines ~295-298: drops passages without `cac khoa giang vien`.
- `core/text_processing.py:_correct_truong_khoa_scope()` lines ~563-586.
- `core/text_processing.py:normalize_streaming_answer_text()` line ~608.

Root cause:
- User asks role/person (`trưởng khoa`), but source section is organizational unit (`Các khoa giảng viên`), so retrieval/reranker phrase mismatch.
- Final answer may overstate individual duty unless scoped. Current normalizer corrects this.

Minimal approach:
1. Add query expansion: `trưởng khoa` -> `các khoa giảng viên khoa giảng viên nhiệm vụ của các khoa`.
2. Add action logging for `_correct_truong_khoa_scope()` to make semantic change visible.
3. Add one unit test for existing exact output phrase and one artifact-style test asserting final starts with `Theo mục các khoa giảng viên`.

## Trade-off Matrix

| Option | Quality gain | Complexity | Maintenance | Perf cost | Risk | Rank |
|---|---:|---:|---:|---:|---:|---:|
| Metric/test bucketing for stream changes | Medium | Low | Low | None | Low | 1 |
| Narrow query expansions for `thi lại`, `trưởng khoa` | High | Low | Low-Med | Minimal | Low | 2 |
| Safer article validation inputs for `Điều 6` | Medium | Low-Med | Low | None | Med if regex too broad | 3 |
| Prompt-level fixes | Low-Med | Low | Med | None | Med: model-specific fragility | 4 |
| Retrieval architecture change/RAG fusion | Unknown | High | High | High | High | 5 |

## Phaseable Implementation Plan

### Phase 1 — Tests/observability only
- Add tests to `tests/test_streaming_final_render.py` or new focused test:
  - classify latest debug sessions by raw-vs-clean and clean-vs-final.
  - assert harmless Qwen3 `<think>` stripping not counted as semantic final change.
- Add action assertion test for scope correction after code change is planned.

### Phase 2 — Minimal retrieval improvements
- Update `core/query.py:EDU_EXPANSIONS` or a tiny helper inside `expand_query()`:
  - `thi lại` synonyms.
  - `trưởng khoa` -> `các khoa giảng viên` synonyms.
- Tests in `tests/test_search.py` or pipeline-executor unit with fake chunks:
  - expanded query contains retake legal phrases.
  - expanded query contains `các khoa giảng viên`.

### Phase 3 — Legal reference strip hardening
- Update caller construction of `ctx_articles` in:
  - `routes/ask_streaming_handler.py:create_streaming_response_generator()` lines ~177.
  - `routes/ask.py:api_ask()` lines ~536.
- Include fallback article strings from `article_full` and maybe first text line. No signature break.
- Tests in `tests/test_quality_fixes_r3.py`:
  - valid `Điều 6` preserved when available via `article_full`/first line.
  - hallucinated `Điều 85` still stripped when only `Điều 7` valid.

### Phase 4 — Scope normalizer action
- Change `_correct_truong_khoa_scope()` to return `(text, changed)` or accept `actions`. Prefer accept `actions` for consistency with existing helpers.
- Test: `normalization_actions` includes `corrected_truong_khoa_scope`.

## Recommended Tests

Concrete tests:
1. `test_stream_final_change_metric_ignores_think_stripping()`
   - Input raw with `<think>` and answer; after `clean_response_text`, compare normalized buckets.
2. `test_clean_response_keeps_valid_dieu_6_from_article_full()`
   - `text="... theo Điều 6 ... [1]"`, `ctx_articles=["Điều 6. ..."]` or richer caller list.
3. `test_clean_response_still_strips_hallucinated_dieu_85()`
   - Existing coverage; keep.
4. `test_expand_query_for_thi_lai_adds_exam_failure_terms()`
   - No model/index needed.
5. `test_expand_query_for_truong_khoa_adds_cac_khoa_giang_vien()`
   - No model/index needed.
6. `test_truong_khoa_scope_action_recorded()`
   - Existing scope output + actions.

## Risks

- **Over-expansion risk**: Adding too many terms can pull broader exam/học lại passages. Mitigate: only add 1 compact expansion string, rely on existing `_should_skip_for_query()`.
- **Article stripping risk**: Relaxing validation too much may allow hallucinated `Điều N`. Mitigate: expand valid sources, not disable validation.
- **Metric confusion risk**: If product expects streaming chunks to match final exactly, impossible without buffering all output. That kills streaming UX. Better communicate final answer supersedes streamed chunks.
- **Scope phrase UX risk**: `Theo mục các khoa giảng viên` is legally safer but may feel indirect. It is correct given source wording; do not rewrite to individual `Trưởng khoa` unless source explicitly says so.

## Limitations

- Did not run live LLM/index tests. Used code, tests, latest debug artifacts only.
- Did not inspect full generated HTML/MHTML UI behavior beyond existing tests.
- Did not verify actual `Điều 6` loss in artifact; found plausible brittle path, not confirmed current failure.

## Unresolved Questions

- Which exact metric/tool reports `stream_final_changed in 9/10`? It likely compares raw to final; need definition.
- Exact failing `kỹ sư chính` output where `Điều 6` is stripped? Need sample to confirm before patch.
- Should low-confidence retrieval be user-visible, or debug-only? Current code marks passages but no clear downstream use.
