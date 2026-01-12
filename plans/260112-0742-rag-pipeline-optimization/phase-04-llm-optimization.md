# Phase 4: LLM Optimization

## Context
- **Parent Plan**: [plan.md](plan.md)
- **Dependencies**: Phase 1 (context reduction)
- **Effort**: 4 hours
- **Priority**: P1 (highest impact)
- **Status**: completed (2026-01-12)

## Overview
Optimize LLM generation from 75.35s to <20s (CPU) or <3s (GPU). This is the critical bottleneck (94.5% of total time). GPU offload provides 10-50x speedup.

## Key Insights (from research)
- Current: 2.73 tok/s on CPU, 75.35s for 205 tokens
- n_gpu_layers=-1 offloads ALL layers to GPU (biggest impact)
- Q4_K_M quantization: best quality/speed balance
- Context 4096 sufficient for RAG (currently 16384)
- Smaller model option: Qwen2.5-3B for simple queries (2x faster)
- Speculative decoding can add 25-50% throughput

## Requirements
1. Make n_gpu_layers configurable (0=CPU, -1=full GPU)
2. Reduce n_ctx from 16384 to 8192 (sufficient for RAG)
3. Add smaller model option for simple queries
4. Context compression for long passages
5. Optimize batch size and threading

## Related Code Files

### `index_and_run.py` (L151-200)
```python
# LLM config constants:
CTX_LEN = _safe_int("CTX_LEN", 16384)        # -> 8192
N_GPU_LAYERS = _safe_int("N_GPU_LAYERS", 0)  # -> configurable
N_THREADS = _safe_int("N_THREADS", os.cpu_count() or 4)
```

### `index_and_run.py` (L225-265)
```python
@lru_cache(maxsize=1)
def load_llm(path=None):
    # Current: loads with fixed params
    llm = Llama(
        model_path=str(p),
        n_ctx=CTX_LEN,
        n_gpu_layers=N_GPU_LAYERS,
        n_threads=N_THREADS,
        ...
    )
```

### `core/config_values.py` (L57-59)
```python
self.CTX_LEN = self._safe_int("CTX_LEN", 16384)
self.N_GPU_LAYERS = self._safe_int("N_GPU_LAYERS", 0)
self.N_THREADS = self._safe_int("N_THREADS", os.cpu_count() or 4)
```

### `routes/ask.py` (L817-827)
```python
# LLM generation call:
out = llm.create_chat_completion(
    messages=[...],
    temperature=0.1,
    max_tokens=1200,  # Could reduce for simple queries
    ...
)
```

## Implementation Steps

### Step 1: Add comprehensive LLM config
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/config_values.py`

```python
# Replace L57-59 and add more options:

# LLM config - Core
self.CTX_LEN = self._safe_int("CTX_LEN", 8192)           # was 16384
self.N_GPU_LAYERS = self._safe_int("N_GPU_LAYERS", 0)    # -1 for full GPU
self.N_THREADS = self._safe_int("N_THREADS", os.cpu_count() or 4)

# LLM config - Advanced
self.LLM_N_BATCH = self._safe_int("LLM_N_BATCH", 512)    # Batch size for prompt
self.LLM_USE_MMAP = self._safe_bool("LLM_USE_MMAP", True)
self.LLM_USE_MLOCK = self._safe_bool("LLM_USE_MLOCK", False)
self.LLM_OFFLOAD_KVCACHE = self._safe_bool("LLM_OFFLOAD_KVCACHE", True)  # GPU only

# Model variants
self.LLM_FAST_MODEL = os.environ.get("LLM_FAST_MODEL", "")  # Smaller model path
self.LLM_USE_FAST_FOR_SIMPLE = self._safe_bool("LLM_USE_FAST_FOR_SIMPLE", False)
```

### Step 2: Update load_llm with new params
**File**: `d:/NCKH_2025/rag_vi_cpu_full/index_and_run.py`

```python
# Replace load_llm() around L225:

_llm_cache = {}
_llm_lock = threading.Lock()

def load_llm(path=None, force_reload=False):
    """Load LLM with GPU acceleration support."""
    from core.config_values import get_config
    config = get_config()

    if path is None:
        path = GGUF_PATH
    p = Path(path)

    cache_key = str(p)
    with _llm_lock:
        if cache_key in _llm_cache and not force_reload:
            return _llm_cache[cache_key]

        if not p.exists():
            rag_logger.error("LLM", f"Model not found: {p}")
            raise FileNotFoundError(f"Model not found: {p}")

        rag_logger.info("LLM", f"Loading model: {p.name}")
        rag_logger.info("LLM", f"Config: n_gpu_layers={config.N_GPU_LAYERS}, n_ctx={config.CTX_LEN}")

        try:
            llm = Llama(
                model_path=str(p),
                n_ctx=config.CTX_LEN,
                n_gpu_layers=config.N_GPU_LAYERS,
                n_threads=config.N_THREADS,
                n_batch=config.LLM_N_BATCH,
                use_mmap=config.LLM_USE_MMAP,
                use_mlock=config.LLM_USE_MLOCK,
                offload_kqv=config.LLM_OFFLOAD_KVCACHE if config.N_GPU_LAYERS != 0 else False,
                verbose=False,
            )

            # Warm up with a simple completion
            rag_logger.info("LLM", "Warming up model...")
            _ = llm.create_chat_completion(
                messages=[{"role": "user", "content": "Hi"}],
                max_tokens=1,
            )

            _llm_cache[cache_key] = llm
            rag_logger.info("LLM", f"Model loaded successfully: {p.name}")
            return llm

        except Exception as e:
            rag_logger.error("LLM", f"Failed to load: {e}")
            raise

def load_fast_llm():
    """Load smaller/faster model for simple queries."""
    from core.config_values import get_config
    config = get_config()

    if not config.LLM_FAST_MODEL:
        return None

    fast_path = Path(config.LLM_FAST_MODEL)
    if not fast_path.exists():
        rag_logger.warning("LLM", f"Fast model not found: {fast_path}")
        return None

    return load_llm(str(fast_path))
```

### Step 3: Add query complexity classifier
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/query.py`

```python
# Add at end of file:

def classify_query_complexity(query: str) -> str:
    """
    Classify query as 'simple' or 'complex'.

    Simple: Direct factual questions, single entity
    Complex: Multi-hop, comparison, reasoning required

    Returns: 'simple' or 'complex'
    """
    query_lower = query.lower()

    # Complex indicators
    complex_patterns = [
        "so sánh", "khác nhau", "giống nhau",  # Comparison
        "tại sao", "vì sao", "nguyên nhân",     # Reasoning
        "và", "hoặc", "cùng với",               # Multiple entities
        "như thế nào", "cách nào",              # Process
        "liên quan", "ảnh hưởng",               # Relationships
    ]

    # Check for complex patterns
    for pattern in complex_patterns:
        if pattern in query_lower:
            return "complex"

    # Check query length (long queries often complex)
    if len(query) > 100:
        return "complex"

    # Check for multiple question marks or clauses
    if query.count("?") > 1 or query.count(",") > 2:
        return "complex"

    return "simple"
```

### Step 4: Integrate complexity-based model selection
**File**: `d:/NCKH_2025/rag_vi_cpu_full/routes/ask.py`

```python
# At top, add import:
from core.query import classify_query_complexity

# In api_ask() around L677, modify LLM loading:

# Check if we can use fast model for simple queries
from core.config_values import get_config
config = get_config()

query_complexity = classify_query_complexity(req.question)
rag_logger.info("ASK", f"Query complexity: {query_complexity}")

if (config.LLM_USE_FAST_FOR_SIMPLE and
    query_complexity == "simple" and
    not req.multi_hop):
    # Try fast model
    fast_llm = state.load_fast_llm()
    if fast_llm:
        llm = fast_llm
        rag_logger.info("ASK", "Using fast model for simple query")
    else:
        llm = state.get_llm(req.llm_model) if req.llm_model else state.get_llm()
else:
    llm = state.get_llm(req.llm_model) if req.llm_model else state.get_llm()
```

### Step 5: Add context compression for long passages
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/context.py`

```python
# Add new function:

def compress_passage(text: str, max_chars: int = 800) -> str:
    """
    Compress long passage by keeping start and end.

    For legal docs, key info is often at start (article title)
    and end (specific conditions).
    """
    if len(text) <= max_chars:
        return text

    # Keep first 60% and last 30%
    first_part = int(max_chars * 0.6)
    last_part = int(max_chars * 0.3)

    start = text[:first_part]
    end = text[-last_part:]

    # Find clean break points
    start_break = start.rfind(". ")
    if start_break > first_part * 0.7:
        start = start[:start_break + 1]

    end_break = end.find(". ")
    if end_break > 0 and end_break < len(end) * 0.3:
        end = end[end_break + 2:]

    return f"{start}\n[...]\n{end}"


def compress_context_items(items: list, max_total_chars: int = 6000) -> list:
    """Compress context items to fit within char limit."""
    total_chars = sum(len(item.get("text", "")) for item in items)

    if total_chars <= max_total_chars:
        return items

    # Calculate per-item limit
    per_item_limit = max_total_chars // len(items)

    compressed = []
    for item in items:
        new_item = item.copy()
        new_item["text"] = compress_passage(item.get("text", ""), per_item_limit)
        new_item["compressed"] = len(item.get("text", "")) > per_item_limit
        compressed.append(new_item)

    return compressed
```

### Step 6: Update .env.example with GPU config
**File**: `d:/NCKH_2025/rag_vi_cpu_full/.env.example`

```bash
# =============================================================================
# LLM Configuration
# =============================================================================

# Model path
GGUF_PATH=models/model/qwen2.5-3b-instruct.Q4_K_M.gguf

# GPU Acceleration
# -1 = offload ALL layers to GPU (recommended if 8GB+ VRAM)
# 0 = CPU only
# N = offload N layers to GPU
N_GPU_LAYERS=0

# Context and threading
CTX_LEN=8192
N_THREADS=8
LLM_N_BATCH=512

# Memory options
LLM_USE_MMAP=true
LLM_USE_MLOCK=false
LLM_OFFLOAD_KVCACHE=true

# Fast model for simple queries (optional)
# LLM_FAST_MODEL=models/model/qwen2.5-1.5b-instruct.Q4_K_M.gguf
# LLM_USE_FAST_FOR_SIMPLE=true
```

## Success Criteria
- [ ] n_gpu_layers configurable and working
- [ ] GPU mode achieves 30-50 tok/s
- [ ] CPU mode achieves 8-10 tok/s (with optimizations)
- [ ] Context compression working
- [ ] Fast model option available
- [ ] All tests pass

## Validation Commands
```bash
# Test CPU mode
N_GPU_LAYERS=0 python -c "
from index_and_run import load_llm
import time
llm = load_llm()
t0 = time.perf_counter()
out = llm.create_chat_completion(
    messages=[{'role': 'user', 'content': 'Xin chào'}],
    max_tokens=50
)
elapsed = time.perf_counter() - t0
tokens = out['usage']['completion_tokens']
print(f'Time: {elapsed:.2f}s, Tokens: {tokens}, TPS: {tokens/elapsed:.1f}')
"

# Test GPU mode (if available)
N_GPU_LAYERS=-1 python -c "..."

# Check GPU memory usage
nvidia-smi
```

## Risk Assessment
- **Risk Level**: Medium-High
- **Rollback**: Set N_GPU_LAYERS=0 to revert to CPU
- **Side Effects**:
  - GPU mode requires VRAM (~4-8GB for 7B model)
  - Smaller model may reduce answer quality
  - Context compression may lose important details
- **Mitigation**:
  - Auto-fallback to CPU if GPU fails
  - A/B test quality with different models
  - Only compress passages over threshold

## Performance Targets

| Scenario | Current | Target | Config |
|----------|---------|--------|--------|
| CPU only | 2.73 tok/s | 8-10 tok/s | n_gpu_layers=0, n_batch=512 |
| Partial GPU | - | 15-25 tok/s | n_gpu_layers=20 |
| Full GPU | - | 30-50 tok/s | n_gpu_layers=-1 |
| Fast model | - | 15-20 tok/s | qwen2.5-1.5b |

## Unresolved Questions
1. Optimal n_gpu_layers for partial offload (need to test incrementally)
2. Qwen2.5-1.5B quality for Vietnamese legal domain
3. Whether context compression affects answer accuracy
4. Speculative decoding setup (requires draft model)
