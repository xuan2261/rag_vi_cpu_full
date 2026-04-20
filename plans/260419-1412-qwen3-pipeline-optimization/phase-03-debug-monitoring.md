# Phase 3: Debug & Monitoring Optimization

**Priority:** 🟡 High | **Effort:** 1.5 giờ | **Status:** ⬜ Pending

## Context

Debug session files đang 116-182KB do `_serialize_value()` serialize full text strings (1000 chars cap) và `@trace_function` decorator capture toàn bộ `chunks` argument (108 entries). Cần giảm aggressive hơn mà vẫn giữ debugging capability.

## Key Insights

- `_serialize_value()` tại `rag_debugger.py:582-598`: string cap 1000 chars → quá dài
- `trace_function` decorator auto-serialize hàm args → `chunks` list 108 entries × text+meta
- Target: < 30KB/session → cần giảm ~85%
- Giải pháp: truncate string 1000→200, thêm debug verbosity config

## Files To Modify

| File | Change |
|------|--------|
| `core/rag_debugger.py` | Sửa `_serialize_value()` — giảm string cap, thêm nested truncation |
| `core/config_values.py` | Thêm `DEBUG_VERBOSITY` config |
| `core/rag_debugger.py` | Thêm verbosity-aware serialization |

## Implementation Steps

### 3.1 Tightened String/Dict Truncation

**File:** `core/rag_debugger.py` (line 582-598)

Sửa `_serialize_value()`:

```python
def _serialize_value(self, value: Any) -> Any:
    """Serialize value for JSON storage with aggressive truncation."""
    try:
        if isinstance(value, (int, float, bool, type(None))):
            return value
        elif isinstance(value, str):
            # Giảm cap từ 1000 → 200 chars cho compact mode
            max_len = 200 if self._verbosity != "verbose" else 1000
            if len(value) > max_len:
                return value[:max_len] + f"... [{len(value)} chars total]"
            return value
        elif isinstance(value, (list, tuple)):
            max_items = 5 if self._verbosity == "compact" else 10
            serialized = [
                self._serialize_value(item) for item in value[:max_items]
            ]
            if len(value) > max_items:
                serialized.append(f"... [{len(value)} items total]")
            return serialized
        elif isinstance(value, dict):
            max_keys = 5 if self._verbosity == "compact" else 10
            serialized = {}
            for k, v in list(value.items())[:max_keys]:
                serialized[k] = self._serialize_value(v)
            if len(value) > max_keys:
                serialized["_truncated"] = f"{len(value)} keys total"
            return serialized
        else:
            s = str(value)
            return s[:200] + "..." if len(s) > 200 else s
    except Exception:
        return "<serialization_error>"
```

### 3.2 Debug Verbosity Config

**File:** `core/config_values.py` — thêm trong `__init__`:

```python
# Debug settings
self.DEBUG_VERBOSITY = safe_str("DEBUG_VERBOSITY", "standard")
# compact: chỉ scores/timing/metadata keys (production)
# standard: text truncated 200 chars (default)  
# verbose: full dump 1000 chars (development debugging)
```

### 3.3 Wire Verbosity Into Debugger

**File:** `core/rag_debugger.py` — trong `RAGDebugger.__init__()`:

Thêm `_verbosity` attribute:

```python
def __init__(self, ...):
    ...
    # Load verbosity from config (lazy to avoid import cycle)
    self._verbosity = None

@property
def verbosity(self):
    if self._verbosity is None:
        try:
            from core.config_values import get_config
            cfg = get_config()
            self._verbosity = getattr(cfg, "DEBUG_VERBOSITY", "standard")
        except Exception:
            self._verbosity = "standard"
    return self._verbosity
```

Sửa `_serialize_value()` dùng `self.verbosity` thay vì `self._verbosity`:

```python
max_len = 200 if self.verbosity != "verbose" else 1000
```

### 3.4 TTFT Metric Tracking

**File:** `routes/ask_streaming_handler.py` — sau line 113 (time_to_first_token calculation):

Thêm TTFT bucket tracking:

```python
if time_to_first_token is not None:
    # Categorize TTFT cho monitoring
    if time_to_first_token < 3:
        ttft_bucket = "fast"
    elif time_to_first_token < 8:
        ttft_bucket = "normal"
    elif time_to_first_token < 15:
        ttft_bucket = "slow"
    else:
        ttft_bucket = "critical"
    rag_logger.track_metric("ttft_seconds", time_to_first_token, "performance")
    rag_logger.track_metric("ttft_bucket", ttft_bucket, "performance")
```

## Todo List

- [ ] 3.1 Sửa `_serialize_value()` — string cap 200, nested truncation markers
- [ ] 3.2 Thêm `DEBUG_VERBOSITY` config
- [ ] 3.3 Wire verbosity vào RAGDebugger
- [ ] 3.4 Thêm TTFT bucket tracking trong streaming handler
- [ ] Test: chạy query, verify debug file < 30KB
- [ ] Test: `DEBUG_VERBOSITY=verbose` vẫn output full data
- [ ] Chạy test suite: `pytest tests/ -v`

## Success Criteria

- Debug file < 30KB cho standard query
- `DEBUG_VERBOSITY=compact` → debug file < 15KB
- `DEBUG_VERBOSITY=verbose` → full data (backward compatible)
- TTFT metric tracked per request
- Test suite pass

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Truncation ẩn bug info | Low | Medium | verbose mode luôn available |
| Import cycle RAGDebugger→config | Low | Medium | Lazy property pattern |
