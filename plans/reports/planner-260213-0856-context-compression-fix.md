---
title: "Integrate passage compression into RAG pipeline"
description: "Wire existing compress_passage() into format_context_with_token_limit() to fix verbose LLM responses"
status: pending
priority: P1
effort: 1h
branch: master
tags: [rag, compression, context, quality]
created: 2026-02-13
---

# Context Compression Integration Plan

## Problem

Long passages (3,500+ chars each) cause the small LLM (Arcee-VyLinh Q4) to copy-paste context verbatim then summarize. Root cause: `compress_passage()` and `compress_context_items()` exist in `core/context.py` (lines 246-338) but are **never imported or called** anywhere in the pipeline.

## Pipeline Trace (Current)

```
index_and_run.py
  imports format_context_with_token_limit from core/pipeline_executor.py
  passes as format_context= to init_app_state()

core/pipeline_executor.py:33
  wraps core/search.py:format_context_with_token_limit with logger

core/search.py:11-56  <-- THE ACTUAL FUNCTION USED
  iterates items, formats with article/title metadata
  ONLY drops entire passages when token limit exceeded
  NO per-passage compression

_do_retrieval() in routes/ask.py:84-133
  hybrid_search -> rerank -> reorder -> filter_by_intent -> format_context
```

**Key finding:** There's also `core/text_processing.py:158` with another `format_context_with_token_limit` that has `MAX_PASSAGE_CHARS=1500` truncation -- but it's NOT used in the pipeline. The pipeline uses `core/search.py` version.

## Fix Strategy

### Fix 1: Add `MAX_PASSAGE_CHARS` to config (core/config_values.py)

**File:** `d:\NCKH_2025\rag_vi_cpu_full\core\config_values.py`
**Location:** After line 142 (MAX_CONTEXT_TOKENS)

Add:
```python
self.MAX_PASSAGE_CHARS = safe_int("MAX_PASSAGE_CHARS", 800)  # So ky tu toi da moi passage truoc khi gui LLM
```

**Why 800:** compress_passage() default is 800. Keeps 60% start + 30% end. For a 3,500-char passage: compressed to ~800 chars preserving key info at beginning and conclusion.

### Fix 2: Integrate compression into `core/search.py:format_context_with_token_limit()`

**File:** `d:\NCKH_2025\rag_vi_cpu_full\core\search.py`

**Step 2a:** Add import at top (after existing imports, line 8):
```python
from .context import compress_passage
```

**Step 2b:** Modify the function body (lines 31-48). Before formatting each item, compress its text:

```python
for i, it in enumerate(items, 1):
    art = it["meta"].get("article", "")
    src = it["meta"]["source"]
    title = nice_title(src)

    # Compress long passages to reduce LLM verbosity
    passage_text = compress_passage(it['text'], config.MAX_PASSAGE_CHARS)

    # Format this item
    item_text = f"[{i}] {art} {title}\n{passage_text}\n"
    item_tokens = estimate_tokens(item_text)
    ...
```

Full modified function:
```python
def format_context_with_token_limit(
    items: List[Dict], max_tokens: int = None, logger=None
) -> str:
    if max_tokens is None:
        config = get_config()
        max_tokens = getattr(config, "MAX_CONTEXT_TOKENS", 6144)
    else:
        config = get_config()

    max_passage_chars = getattr(config, "MAX_PASSAGE_CHARS", 800)
    lines = []
    total_tokens = 0

    for i, it in enumerate(items, 1):
        art = it["meta"].get("article", "")
        src = it["meta"]["source"]
        title = nice_title(src)

        # Compress long passages to reduce LLM copy-paste behavior
        passage_text = compress_passage(it["text"], max_passage_chars)

        # Format this item
        item_text = f"[{i}] {art} {title}\n{passage_text}\n"
        item_tokens = estimate_tokens(item_text)

        # Check if adding this item would exceed token limit
        if total_tokens + item_tokens > max_tokens:
            if logger:
                logger.step_debugging(
                    f"Context truncated at item {i - 1} to stay within {max_tokens} token limit"
                )
            break

        lines.append(item_text)
        total_tokens += item_tokens

    context = "\n".join(lines)
    if logger:
        logger.step_debugging(
            f"Context formatted: {len(lines)} items, ~{total_tokens} tokens, {len(context)} chars"
        )
    return context
```

### Fix 3: Lower MAX_CONTEXT_TOKENS default to 2048 (optional but recommended)

**File:** `d:\NCKH_2025\rag_vi_cpu_full\core\config_values.py`
**Line 142:** Change default from 3072 to 2048:

```python
self.MAX_CONTEXT_TOKENS = safe_int("MAX_CONTEXT_TOKENS", 2048)  # Giam tu 3072 vi passages da duoc compress
```

**Rationale:** With compression (5 passages x 800 chars = 4,000 chars = ~1,000 tokens), 2048 tokens is sufficient. Leaves room for metadata. Faster TTFT, less hallucination.

**Note:** This is env-configurable via `MAX_CONTEXT_TOKENS` so no risk -- can be reverted by setting env var.

## Files Modified Summary

| # | File | Change | Lines |
|---|------|--------|-------|
| 1 | `core/config_values.py` | Add `MAX_PASSAGE_CHARS` config, lower `MAX_CONTEXT_TOKENS` default | 2 lines |
| 2 | `core/search.py` | Import `compress_passage`, use it in `format_context_with_token_limit` | ~5 lines changed |

## Order of Changes

1. `core/config_values.py` -- add config value first (no dependencies)
2. `core/search.py` -- add import + modify function (depends on config)

## What NOT to Change

- **`core/context.py`** -- no changes needed, `compress_passage()` already works correctly
- **`core/text_processing.py`** -- its `format_context_with_token_limit` is unused, leave it
- **`core/pipeline_executor.py`** -- just a wrapper, passes through correctly
- **`routes/ask.py`** -- no changes needed, uses `state.format_context` which resolves correctly
- **System prompt** -- no changes needed; compression prevents copy-paste at source
- **No new files** -- only modifying existing

## Verification

```bash
# 1. Run existing tests (should still pass)
pytest tests/test_search.py -v

# 2. Run full test suite
pytest tests/ -v

# 3. Manual verification - start server and query with long-passage KB
python index_and_run.py
# POST /ask with question that previously triggered verbose copy-paste
# Check: response should be concise, context in debug should show [...] markers
```

## Risk Assessment

- **Low risk:** `compress_passage()` already tested/written, just wiring it in
- **Backward compatible:** `MAX_PASSAGE_CHARS=800` default matches existing function default
- **Configurable:** Both values are env-configurable, can be tuned per deployment
- **Generic:** Works for ALL knowledge bases -- legal, technical, academic. No domain-specific logic.
- **Degradation path:** Set `MAX_PASSAGE_CHARS=99999` to effectively disable compression

## Expected Impact

| Metric | Before | After |
|--------|--------|-------|
| Per-passage chars | 3,500+ | ~800 |
| Total context chars (5 passages) | ~15,000 | ~4,000 |
| Context tokens | ~3,750 | ~1,000 |
| LLM copy-paste behavior | Frequent | Eliminated |
| TTFT | Slow (large context) | Faster |
