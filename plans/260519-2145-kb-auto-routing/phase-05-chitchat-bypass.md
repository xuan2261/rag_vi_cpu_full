---
phase: 5
title: "Chitchat bypass"
status: pending
priority: P2
effort: "0.5d"
dependencies: [3]
---

# Phase 5: Chitchat Bypass (Stage 1 Pre-Router)

## Overview

Trước khi vào KB router, gate "xin chào / cảm ơn / bạn là ai" → trả lời trực tiếp, không retrieval. Tránh routing waste + tránh trả lời chitchat từ document.

## Requirements

**Functional:**
- `is_chitchat(query) → bool` — return True if query là chitchat.
- 2-tier check:
  1. Fast keyword/pattern whitelist (xin chào, hi, hello, cảm ơn, bạn là ai, bạn tên gì, etc.)
  2. Embedding distance vs chitchat-centroid (compute once at startup từ chitchat sample list)
- Nếu chitchat → bypass router + retrieval + return canned response template.

**Non-functional:**
- Bypass overhead < 5ms (keyword check) hoặc < 50ms (embedding check).
- Whitelist + chitchat samples ở config file editable (không hardcode).

## Architecture

```
core/chitchat_gate.py (NEW)
  ├── load_chitchat_config() → keywords, samples, canned_responses
  ├── ChitchatGate class
  │     • _keyword_match(query) → bool
  │     • _centroid_distance(query_emb) → float
  │     • is_chitchat(query, query_emb=None) → bool
  │     • get_response(query) → str  # template-based, không LLM
  └── get_chitchat_gate() singleton

config/chitchat.yaml (NEW)
  keywords: [xin chào, hi, hello, cảm ơn, bạn là ai, ...]
  samples:
    - "xin chào"
    - "bạn tên gì"
    ...
  threshold: 0.35  # embedding distance threshold
  canned_responses:
    greeting: "Xin chào! Tôi là trợ lý AI của HVHQ..."
    thanks: "Rất vui được giúp bạn. Bạn có câu hỏi nào khác không?"
    identity: "Tôi là chatbot RAG của Học viện Hải quân..."
    default: "..."
```

## Related Code Files

- **Create:** `core/chitchat_gate.py` (~150 LOC)
- **Create:** `config/chitchat.yaml`
- **Create:** `tests/test_chitchat_gate.py`
- **Create:** `tests/test_chitchat_centroid.py`

## TDD Implementation Steps

### Step 1 — Write failing tests for keyword matching
- `test_keyword_match_detects_greeting`
- `test_keyword_match_case_insensitive_and_diacritic_robust` (xin chao = xin chào)
- `test_keyword_match_rejects_non_chitchat_question`
- `test_keyword_match_short_query_with_keyword`

### Step 2 — Implement keyword matcher
- Normalize query (lowercase, strip accents optional, whitespace).
- Set lookup against keywords from yaml.
- Run tests — pass.

### Step 3 — Write failing tests for centroid distance
- `test_centroid_built_from_samples`
- `test_centroid_distance_below_threshold_for_greeting`
- `test_centroid_distance_above_threshold_for_legitimate_question`
- `test_centroid_handles_empty_samples_gracefully` (returns +inf)

### Step 4 — Implement centroid logic
- Compute mean embedding của samples once at init.
- Cosine distance to query_emb.
- Run tests — pass.

### Step 5 — Write failing tests for is_chitchat dispatcher
- `test_is_chitchat_keyword_short_circuits_returns_true`
- `test_is_chitchat_keyword_miss_falls_back_to_centroid`
- `test_is_chitchat_neither_match_returns_false`
- `test_is_chitchat_protects_against_short_query_false_positive` (e.g., "Điều 15?" must NOT be chitchat)

### Step 6 — Implement dispatcher
- Run tests — pass.

### Step 7 — Write failing tests for response template
- `test_get_response_picks_greeting_for_xin_chao`
- `test_get_response_picks_thanks_for_cam_on`
- `test_get_response_falls_back_to_default`

### Step 8 — Implement response template selector
- Simple regex/keyword → template_key mapping.
- Run tests — pass.

### Step 9 — Manual smoke test
- Run with 20 hand-crafted chitchat + non-chitchat queries.
- Measure: 0 false-positive cho legitimate question.

## Success Criteria

- [ ] All ≥14 tests pass
- [ ] False-positive rate < 2% on 50 non-chitchat queries
- [ ] False-negative rate < 10% on 30 chitchat queries
- [ ] Bypass overhead P95 < 50ms

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Short legitimate query mistakenly classified chitchat | Centroid threshold tuned conservative (lean toward false-negative); keyword-only is more aggressive |
| Diacritic normalization breaks Vietnamese semantics | Reuse existing `unicodedata.normalize` helper (`core/search.py:68`); test both diacritic + non-diacritic forms in keyword set |
| Canned responses feel robotic | OK for MVP — admin can enrich yaml later |
| Centroid stale after embedding model change | Reuse Phase 3's `embedding_model_hash` check |
