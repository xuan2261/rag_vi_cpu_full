# Phase 1: Configuration Tuning

## Context

Current config in `app_config.json` is optimized for quality over speed. LLM generates 595 tokens at 4.7 TPS = 126s. By reducing context size and output tokens, we can achieve ~50% reduction.

**Effort:** 1-2 hours
**Expected Impact:** 133s → 65-70s

---

## Overview

Tune retrieval and generation parameters to reduce:
1. Number of passages retrieved/reranked
2. Context length sent to LLM
3. Max output tokens generated

---

## Requirements

- Access to `app_config.json`
- Ability to restart server
- Test queries for validation

---

## Current vs Target Configuration

### app_config.json Changes

```json
{
  "model_settings": {
    // UNCHANGED
    "llm_model_path": "...",
    "embedding_model_path": "...",
    "reranker_model_path": "...",
    "context_length": 8192,
    "gpu_layers": 0,
    "threads": 8,
    "batch_size": 64,
    "normalize_embeddings": true,

    // CHANGE THESE
    "hybrid_alpha": 0.7,      // was 0.9 - more BM25 weight for speed
    "bm25_boost": 1.0,        // was 0.7 - boost keyword matching
    "hybrid_pool": 30,        // was 60 - fewer candidates
    "top_k_default": 3        // was 10 - fewer final passages
  }
}
```

### Code Changes in routes/ask.py

| Parameter | Current | Target | Line | Impact |
|-----------|---------|--------|------|--------|
| `fetch_top_k` | `min(req.top_k * 2, 10)` | `min(req.top_k * 2, 6)` | L455, L675 | Fewer rerank candidates |
| `max_tokens` | 1200 | 600 | L138, L794 | Shorter responses |
| `temperature` | 0.1 | 0.1 | - | Keep same |

### Code Changes in index_and_run.py

| Parameter | Current | Target | Function | Impact |
|-----------|---------|--------|----------|--------|
| `max_tokens` | 12000 | 6000 | `format_context_with_token_limit()` L742 | Shorter context |
| Passage truncation | ~2800 chars | 1500 chars | Add in `format_context_with_token_limit()` | Less text per passage |

---

## Implementation Steps

### Step 1: Update app_config.json

```bash
# Backup current config
cp app_config.json app_config.json.backup

# Edit config with new values
```

**Changes:**
```diff
- "hybrid_alpha": 0.9,
+ "hybrid_alpha": 0.7,

- "bm25_boost": 0.7,
+ "bm25_boost": 1.0,

- "hybrid_pool": 60,
+ "hybrid_pool": 30,

- "top_k_default": 10
+ "top_k_default": 3
```

### Step 2: Update routes/ask.py

**Location:** Lines 455, 675

```diff
# Streaming endpoint (L455)
- fetch_top_k = min(req.top_k * 2, 10)
+ fetch_top_k = min(req.top_k * 2, 6)

# Sync endpoint (L675)
- fetch_top_k = min(req.top_k * 2, 15)
+ fetch_top_k = min(req.top_k * 2, 6)
```

**Location:** Lines 138, 794

```diff
# Streaming (L138)
- max_tokens=1200,
+ max_tokens=600,

# Sync (L794)
- max_tokens=1200,
+ max_tokens=600,
```

### Step 3: Update index_and_run.py

**Location:** `format_context_with_token_limit()` around L742

```diff
- def format_context_with_token_limit(items, max_tokens=12000):
+ def format_context_with_token_limit(items, max_tokens=6000):
```

**Add passage truncation** inside the function:

```python
# Truncate each passage to max 1500 chars
MAX_PASSAGE_CHARS = 1500
for item in items:
    if len(item.get("text", "")) > MAX_PASSAGE_CHARS:
        item["text"] = item["text"][:MAX_PASSAGE_CHARS] + "..."
```

### Step 4: Restart and Test

```bash
# Restart server
python index_and_run.py

# Test with sample query
curl -X POST http://localhost:8686/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Quy định về chức danh sĩ quan?", "kb": "default"}'
```

---

## Todo List

- [ ] Backup current app_config.json
- [ ] Update hybrid_alpha: 0.9 → 0.7
- [ ] Update bm25_boost: 0.7 → 1.0
- [ ] Update hybrid_pool: 60 → 30
- [ ] Update top_k_default: 10 → 3
- [ ] Update fetch_top_k limit in routes/ask.py (2 locations)
- [ ] Update max_tokens: 1200 → 600 in routes/ask.py (2 locations)
- [ ] Update max_tokens in format_context_with_token_limit: 12000 → 6000
- [ ] Add passage truncation (1500 chars max)
- [ ] Restart server and run test query
- [ ] Validate response time reduced to ~65-70s
- [ ] Validate answer quality acceptable

---

## Success Criteria

| Metric | Before | Target | Validation |
|--------|--------|--------|------------|
| Total Response Time | 133s | 65-70s | Single query test |
| Context Length | 14,430 chars | <6,000 chars | Debug logs |
| Output Tokens | 595 | <300 | Debug logs |
| Answer Quality | Baseline | ≥90% | Human review |

---

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Shorter context misses info | Medium | High | Monitor queries, adjust if needed |
| Shorter answers incomplete | Medium | Medium | Add "..." indicator, user feedback |
| BM25 boost reduces semantic match | Low | Medium | A/B test with sample queries |

---

## Rollback Plan

If quality drops significantly:

```bash
# Restore backup
cp app_config.json.backup app_config.json

# Revert code changes
git checkout routes/ask.py index_and_run.py

# Restart
python index_and_run.py
```

---

## Validation Queries

Test with these representative queries:

1. **Factual:** "Điều kiện thăng cấp bậc hàm sĩ quan?"
2. **Multi-part:** "Quyền hạn và nhiệm vụ của chỉ huy trưởng?"
3. **Specific:** "Điều 15 quy định gì?"

Compare response quality before/after.
