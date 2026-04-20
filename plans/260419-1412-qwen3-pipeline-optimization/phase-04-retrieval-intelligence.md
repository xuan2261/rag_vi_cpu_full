# Phase 4: Retrieval Intelligence

**Priority:** 🟡 High | **Effort:** 3 giờ | **Status:** ⬜ Pending

## Context

Reranker hiện score 15 candidates, filter bằng fixed threshold (min_score 0.2), rồi sort và cắt top_k=5. Kết quả:
- Session 1: passage #1 score 0.977, passage #2 score 0.002 → 5 passages nhưng chỉ 1 relevant
- Session 2: 5 passages đều > 0.9 → cả 5 relevant

Cần **adaptive selection** dựa trên score distribution thay vì fixed top_k.

## Key Insights

- Research AdaGReS (2025): Dynamic K selection tăng efficiency 30-50% không mất quality
- Score gap detection: nếu drop > 50% giữa 2 passages liên tiếp → stop selecting
- Score ratio threshold: chỉ giữ passages có score ≥ 30% top passage
- Kết hợp với context budget (Phase 2) → TTFT giảm mạnh cho simple queries

## Files To Modify

| File | Change |
|------|--------|
| `core/pipeline_executor.py` | Thêm `adaptive_passage_selection()` sau rerank |
| `core/config_values.py` | Thêm adaptive config params |
| `core/pipeline_executor.py` | Integrate vào `rerank_passages()` |

## Implementation Steps

### 4.1 Adaptive Passage Selection Function

**File:** `core/pipeline_executor.py` — thêm function mới:

```python
def adaptive_passage_selection(
    passages: List[Dict],
    max_k: int = 5,
    min_passages: int = 2,
    score_ratio: float = 0.3,
    gap_threshold: float = 0.3,
) -> List[Dict]:
    """Select passages adaptively based on score distribution.
    
    Strategy:
    1. Luôn giữ ≥ min_passages (default 2)
    2. Stop khi score < score_ratio * top_score (default 30%)  
    3. Stop khi score gap > gap_threshold giữa consecutive passages
    4. Max max_k passages
    
    Args:
        passages: Sorted by rerank_score descending
        max_k: Maximum passages to return
        min_passages: Minimum passages (override other rules)
        score_ratio: Min ratio vs top score to include
        gap_threshold: Max allowed gap between consecutive passages
    
    Returns:
        Selected passages
    """
    if not passages:
        return []
    if len(passages) <= min_passages:
        return passages
    
    top_score = passages[0].get("rerank_score", 0)
    if top_score <= 0:
        return passages[:min_passages]
    
    min_acceptable_score = top_score * score_ratio
    selected = [passages[0]]  # Luôn giữ top-1
    
    for i in range(1, min(max_k, len(passages))):
        score = passages[i].get("rerank_score", 0)
        prev_score = passages[i-1].get("rerank_score", 0)
        gap = prev_score - score
        
        # Rule enforcement (chỉ áp dụng SAU min_passages)
        if i >= min_passages:
            if score < min_acceptable_score:
                rag_logger.step_debugging(
                    f"Adaptive cut at {i}: score {score:.3f} < "
                    f"{min_acceptable_score:.3f} (ratio threshold)"
                )
                break
            if gap > gap_threshold:
                rag_logger.step_debugging(
                    f"Adaptive cut at {i}: gap {gap:.3f} > "
                    f"{gap_threshold:.3f} between positions {i-1} and {i}"
                )
                break
        
        selected.append(passages[i])
    
    rag_logger.step_debugging(
        f"Adaptive selection: {len(passages)} candidates → "
        f"{len(selected)} selected (top={top_score:.3f}, "
        f"min_selected={selected[-1].get('rerank_score', 0):.3f})"
    )
    
    return selected
```

### 4.2 Config Params

**File:** `core/config_values.py` — thêm trong `__init__`:

```python
# Adaptive retrieval
self.ADAPTIVE_RETRIEVAL = safe_bool("ADAPTIVE_RETRIEVAL", True)
self.ADAPTIVE_SCORE_RATIO = safe_float("ADAPTIVE_SCORE_RATIO", 0.3)
self.ADAPTIVE_GAP_THRESHOLD = safe_float("ADAPTIVE_GAP_THRESHOLD", 0.3)
self.ADAPTIVE_MIN_PASSAGES = safe_int("ADAPTIVE_MIN_PASSAGES", 2)
```

### 4.3 Integrate Vào Rerank Flow

**File:** `core/pipeline_executor.py` — trong `rerank_passages()`, sau dedup (line 412):

```python
    out = deduped

    # Adaptive selection: chọn passages dựa trên score distribution
    _cfg = get_config()
    if _cfg.ADAPTIVE_RETRIEVAL and len(out) > 1:
        out = adaptive_passage_selection(
            out,
            max_k=top_k,
            min_passages=_cfg.ADAPTIVE_MIN_PASSAGES,
            score_ratio=_cfg.ADAPTIVE_SCORE_RATIO,
            gap_threshold=_cfg.ADAPTIVE_GAP_THRESHOLD,
        )

    rerank_time = rag_logger.end_timer("reranking", log_result=False)
```

> **Lưu ý:** `adaptive_passage_selection()` được gọi SAU dedup nhưng TRƯỚC timer end → timing bao gồm adaptive step.

### 4.4 Score-Gap Reranker Output Early Termination

**File:** `core/pipeline_executor.py` — trong `rerank_passages()`, sau line 389 (sort + top_k cắt):

Thay đổi top_k logic:

```python
# Thay vì fixed top_k:
# out = sorted(filtered_passages, key=..., reverse=True)[:top_k]

# Dùng generous initial selection, adaptive sẽ trim sau:
initial_k = top_k * 2 if _cfg.ADAPTIVE_RETRIEVAL else top_k
out = sorted(filtered_passages, key=lambda p: p.get("rerank_score", 0), reverse=True)[:initial_k]
```

> **Lưu ý:** Lấy dư 2x top_k ban đầu để adaptive có đủ data phân tích score gap. Adaptive function sẽ trim lại.

## Expected Impact

| Scenario | Before (passages) | After (passages) | TTFT Impact |
|----------|-------------------|-------------------|-------------|
| Simple query (1 match) | 5 | 2 | -60% |
| Medium query (3 matches) | 5 | 3 | -40% |
| Complex query (5 matches) | 5 | 4-5 | 0% |

## Todo List

- [ ] 4.1 Implement `adaptive_passage_selection()` function
- [ ] 4.2 Thêm adaptive config params
- [ ] 4.3 Integrate vào `rerank_passages()` flow
- [ ] 4.4 Adjust initial_k selection logic
- [ ] Test: query có 1 passage rõ ràng → verify chỉ 2 passages selected
- [ ] Test: query phức tạp → verify 4-5 passages giữ nguyên
- [ ] Test: `ADAPTIVE_RETRIEVAL=false` → behavior cũ
- [ ] Chạy test suite: `pytest tests/ -v`

## Success Criteria

- Simple queries: 2 passages selected → TTFT giảm thêm
- Complex queries: 4-5 passages → quality giữ nguyên
- Config flag `ADAPTIVE_RETRIEVAL=false` disable hoàn toàn
- Test suite pass
- Debug trace log adaptive decisions

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Cắt quá aggressive → thiếu info | Medium | High | min_passages=2 safety net |
| Score ratio 0.3 quá cao/thấp | Medium | Medium | Config-tunable, benchmark |
| Gap threshold nhạy với domain | Medium | Medium | 0.3 là conservative |
