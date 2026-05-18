# Backend Answer Quality Follow-up Research

## Summary

Backend follow-up should measure before changing. The `stream_final_changed` count is likely inflated because it compares raw streamed text to final normalized text. Qwen3 raw output can contain `<think>` blocks and spacing artifacts. Latest debug evidence suggests `cleaned_answer != final_answer` is much rarer than `raw_stream_answer != final_answer`.

## Key Findings

| Area | Finding | Primary Files |
|------|---------|---------------|
| Stream/final changes | Raw-to-final changes are expected; clean-to-final changes are the meaningful metric. | `routes/ask_streaming_handler.py`, `core/text_processing.py` |
| Legal references | `clean_response_text()` can strip `Điều N` if valid article set is incomplete. | `core/text_processing.py`, `routes/ask.py`, `routes/ask_streaming_handler.py` |
| `thi lại` retrieval | Query is sparse; expansion should include exam failure terms. | `core/query.py`, `core/search.py` |
| `trưởng khoa` retrieval | User asks person role, source says `Các khoa giảng viên`; expand toward source phrase. | `core/query.py`, `core/search.py` |
| Scope correction | `_correct_truong_khoa_scope()` changes text but does not record action. | `core/text_processing.py` |

## Recommendations

- Add change buckets: `raw_to_clean_changed`, `clean_to_final_changed`, `normalization_actions`.
- Preserve valid `Điều N` by enriching `ctx_articles` passed from callers with `article`, `article_full`, and first context line/text where safe.
- Add targeted query expansions only for observed sparse queries.
- Record `corrected_truong_khoa_scope` as a normalization action.

## Tests

- Raw `<think>` stripping should not count as semantic rewrite.
- Valid `Điều 6` preserved when present in richer context metadata.
- Hallucinated `Điều 85` still stripped when only Điều 7 is valid.
- Query expansion adds `dưới 5,0`, `điểm thi kết thúc học phần`, `các khoa giảng viên`.

## Risks

- Over-expansion can pull noisy passages. Keep expansions short and query-specific.
- Relaxing article stripping too much can reintroduce hallucinated references. Expand valid evidence sources, do not disable validation.

## Unresolved Questions

- Need exact user-visible artifact where `Điều 6` is stripped to confirm current failure severity.
