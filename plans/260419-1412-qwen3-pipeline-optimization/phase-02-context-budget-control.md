# Phase 2: Context Budget & Passage Control

**Priority:** 🔴 Critical | **Effort:** 2 giờ | **Status:** ⬜ Pending

## Context

Root cause lớn nhất của TTFT 18s: context 13K chars (3,250 tokens) → prefill tuyến tính ~18s trên CPU. Cần enforce **model-specific context budget** và **hard passage cap** trong Qwen3 profile.

## Key Insights

- Prefill rate Qwen3-1.7B trên CPU ≈ 180 tokens/s
- Target TTFT < 6s → max ~1,080 tokens context → ~4,300 chars
- Hiện tại: `MAX_CONTEXT_TOKENS = 4096` (config), `format_context_with_token_limit()` đã enforce nhưng quá cao
- Model profile có thể override context budget per-model

## Files To Modify

| File | Change |
|------|--------|
| `core/config_values.py` | Thêm `max_context_tokens`, `max_passages` vào Qwen3 profile |
| `core/config_values.py` | Thêm `get_context_budget_for_model()` method |
| `core/search.py` | `format_context_with_token_limit()` dùng model budget |
| `routes/ask.py` | Pass model path khi gọi format_context |
| `core/pipeline_executor.py` | Wrapper cập nhật signature |

## Implementation Steps

### 2.1 Thêm Context Budget Vào Qwen3 Profile

**File:** `core/config_values.py` (MODEL_PROFILES section, line 109-117)

```python
"qwen3": {
    "temperature": 0.7,
    "top_p": 0.8,
    "top_k": 20,
    "repeat_penalty": 1.1,
    "max_tokens": 1500,
    "system_prompt_file": "system_prompt_qwen3.txt",
    "strip_thinking": True,
    # Context budget — target TTFT < 6s trên CPU
    "max_context_tokens": 1500,   # ~6K chars, prefill ≈ 8s
    "max_passages": 4,            # Hard cap passages trước format
},
```

### 2.2 Method Lấy Context Budget

**File:** `core/config_values.py` — thêm method mới trong class RAGConfig:

```python
def get_context_budget_for_model(self, llm_path: str = "") -> dict:
    """Lấy context budget dựa trên model profile.
    
    Returns:
        dict: {max_context_tokens: int, max_passages: int}
    """
    defaults = {
        "max_context_tokens": getattr(self, "MAX_CONTEXT_TOKENS", 4096),
        "max_passages": 10,  # Không giới hạn mặc định
    }
    
    if not llm_path:
        return defaults
    
    llm_lower = llm_path.lower()
    for key, profile in self.MODEL_PROFILES.items():
        if key in llm_lower:
            return {
                "max_context_tokens": profile.get("max_context_tokens", defaults["max_context_tokens"]),
                "max_passages": profile.get("max_passages", defaults["max_passages"]),
            }
    
    return defaults
```

### 2.3 Integrate Budget Vào Format Context

**File:** `core/search.py` — `format_context_with_token_limit()` (line 45-110)

Sửa hàm nhận thêm `max_passages` param:

```python
def format_context_with_token_limit(
    items: List[Dict], max_tokens: int = None, logger=None, max_passages: int = None
) -> str:
    config = get_config()
    if max_tokens is None:
        max_tokens = getattr(config, "MAX_CONTEXT_TOKENS", 2048)
    max_passage_chars = getattr(config, "MAX_PASSAGE_CHARS", 800)
    
    # Apply passage cap TRƯỚC khi format
    if max_passages is not None and len(items) > max_passages:
        if logger:
            logger.step_debugging(
                f"Passage cap applied: {len(items)} → {max_passages} passages"
            )
        items = items[:max_passages]
    
    # ... rest of function unchanged
```

### 2.4 Wire Up Trong Ask Route

**File:** `routes/ask.py` — tại nơi gọi `format_context_with_token_limit`

Tìm nơi format context (approx line 365-375) và thêm budget:

```python
# Trước khi gọi format_context_with_token_limit:
from core.config_values import get_config
config = get_config()
llm_path = req.llm_model or state.current_llm_path or ""
budget = config.get_context_budget_for_model(llm_path)

context = format_context_with_token_limit(
    ctx_items, 
    max_tokens=budget["max_context_tokens"],
    max_passages=budget["max_passages"],
)
```

### 2.5 Update Pipeline Executor Wrapper

**File:** `core/pipeline_executor.py` — `format_context_with_token_limit` wrapper (line 33-35)

```python
def format_context_with_token_limit(items, max_tokens=6000, max_passages=None):
    """Wrapper for core format_context_with_token_limit with rag_logger."""
    return core_format_context_with_token_limit(
        items, max_tokens, logger=rag_logger, max_passages=max_passages
    )
```

## Expected Impact

| Metric | Before | After | Change |
|--------|--------|-------|--------|
| Context chars (long query) | 12,976 | ~5,200 | -60% |
| Context tokens (long query) | ~3,250 | ~1,300 | -60% |
| TTFT (long query) | 18.1s | ~7.2s | -60% |
| Passages used (long) | 5 | 4 max | -20% |
| tok/s (long query) | 7.6 | ~9.5 | +25% |

## Todo List

- [ ] 2.1 Thêm `max_context_tokens: 1500`, `max_passages: 4` vào Qwen3 profile
- [ ] 2.2 Implement `get_context_budget_for_model()` method
- [ ] 2.3 Update `format_context_with_token_limit()` nhận `max_passages` param
- [ ] 2.4 Wire budget vào ask.py tại context format call
- [ ] 2.5 Update pipeline_executor.py wrapper
- [ ] Chạy test suite: `pytest tests/ -v`
- [ ] Test 3 query types: ngắn/dài/multi-hop — verify TTFT < 6s

## Success Criteria

- Context tokens ≤ 1500 cho Qwen3 model (verify qua debug trace)
- Max 4 passages cho Qwen3 (verify qua debug trace)
- TTFT < 6s cho long queries
- Chất lượng trả lời: vẫn có citation, nội dung chính xác
- Test suite: 364 tests pass

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Context quá ngắn → thiếu info | Medium | High | Min 2 passages, benchmark 5 query types |
| Model khác bị ảnh hưởng | Low | Medium | Budget chỉ áp dụng khi profile match |
| Passage cap cắt relevant passages | Low | Medium | Passages đã sort theo rerank score |

## Security Considerations

Không có — chỉ thay đổi internal pipeline flow.
