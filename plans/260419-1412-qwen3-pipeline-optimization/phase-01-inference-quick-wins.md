# Phase 1: Inference Infrastructure Quick Wins

**Priority:** 🔴 Critical | **Effort:** 1 giờ | **Status:** ⬜ Pending

## Context

Debug analysis cho thấy throughput giảm 25% (10.2→7.6 tok/s) khi context dài do KV cache lớn và potential CPU cache thrashing từ n_batch quá cao. Các thay đổi ở phase này đều là low-risk, high-impact.

## Key Insights

- KV Cache Q8_0 giảm memory bandwidth ~50%, quality loss minimal cho 1.7B model
- `N_THREADS = os.cpu_count()` bao gồm cả hyperthreads → contention
- `LLM_N_BATCH = 8192` có thể gây CPU cache thrashing trên đơn CPU
- Tất cả thay đổi chỉ trong `model_initializer.py` và `config_values.py`

## Files To Modify

| File | Change |
|------|--------|
| `core/model_initializer.py` | Thêm `type_k`, `type_v` vào llama_kwargs |
| `core/config_values.py` | Thêm `LLM_KV_CACHE_TYPE`, `LLM_N_BATCH` config; sửa N_THREADS logic |

## Implementation Steps

### 1.1 KV Cache Quantization Q8_0

**File:** `core/model_initializer.py` (lines 147-156)

Thêm KV cache type vào `llama_kwargs`:

```python
# Sau line 155 (verbose: False)
llama_kwargs = {
    "model_path": model_path,
    "n_ctx": context_length,
    "n_gpu_layers": config.N_GPU_LAYERS,
    "n_threads": config.N_THREADS,
    "n_batch": n_batch,
    "use_mmap": use_mmap,
    "use_mlock": use_mlock,
    "verbose": False,
    # KV cache quantization — giảm memory bandwidth, tăng throughput
    "type_k": config.LLM_KV_CACHE_TYPE,
    "type_v": config.LLM_KV_CACHE_TYPE,
}
```

**File:** `core/config_values.py`

Thêm config mới trong section `# --- LLM optimization`:

```python
self.LLM_KV_CACHE_TYPE = safe_str("LLM_KV_CACHE_TYPE", "q8_0")
# q8_0 = sweet spot (50% less bandwidth, minimal quality loss)
# f16 = full precision (default trước đây)
# q4_0 = aggressive (dùng khi memory tight)
```

**Validation:** Nếu `llama-cpp-python` version cũ không hỗ trợ `type_k`/`type_v`, wrap trong try/except:

```python
try:
    _llm_cache = Llama(**llama_kwargs)
except TypeError as e:
    if "type_k" in str(e) or "type_v" in str(e):
        rag_logger.warning("MODEL", "KV cache quantization not supported, falling back to f16")
        llama_kwargs.pop("type_k", None)
        llama_kwargs.pop("type_v", None)
        _llm_cache = Llama(**llama_kwargs)
    else:
        raise
```

### 1.2 Thread Count = Physical Cores Only

**File:** `core/config_values.py` (line 81)

Hiện tại:
```python
self.N_THREADS = safe_int("N_THREADS", os.cpu_count() or 4)
```

Sửa thành:
```python
# Physical cores only — hyperthreads gây contention cho LLM inference
try:
    import psutil
    _default_threads = psutil.cpu_count(logical=False) or os.cpu_count() or 4
except ImportError:
    _default_threads = max(1, (os.cpu_count() or 4) // 2)  # Fallback: chia 2
self.N_THREADS = safe_int("N_THREADS", _default_threads)
```

> **Lưu ý:** Không thêm `psutil` vào required dependencies — dùng try/except fallback.

### 1.3 n_batch Config Exposure

**File:** `core/config_values.py`

Đã có `LLM_N_BATCH = safe_int("LLM_N_BATCH", 8192)`. Giảm default:

```python
self.LLM_N_BATCH = safe_int("LLM_N_BATCH", 4096)
# 4096 = sweet spot cho CPU đơn, tránh cache thrashing
# 8192 = tốt cho multi-CPU hoặc RAM bandwidth cao
```

## Todo List

- [ ] 1.1 Thêm KV cache quantization Q8_0 vào model_initializer.py
- [ ] 1.1b Thêm LLM_KV_CACHE_TYPE config vào config_values.py
- [ ] 1.1c Thêm try/except fallback cho llama-cpp version cũ
- [ ] 1.2 Sửa N_THREADS dùng physical cores (psutil fallback)
- [ ] 1.3 Giảm LLM_N_BATCH default từ 8192 → 4096
- [ ] Chạy test suite: `pytest tests/ -v`
- [ ] Restart server, test 2 query (ngắn + dài), so sánh TTFT/tok/s

## Success Criteria

- `type_k` và `type_v` = "q8_0" trong llama_kwargs log
- N_THREADS = physical core count (không phải logical)
- n_batch = 4096 (hoặc env override)
- Test suite: 364 tests pass, 0 fail
- tok/s ≥ 10 cho short query, ≥ 8 cho long query

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| type_k/type_v không được hỗ trợ | Low | None | Try/except fallback tự động |
| psutil không có sẵn | Medium | None | Fallback logic `cpu_count // 2` |
| n_batch 4096 chậm hơn 8192 | Low | Low | Env override `LLM_N_BATCH=8192` |
