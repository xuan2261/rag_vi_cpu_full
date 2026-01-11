# llama.cpp CPU Optimization Research

**Date:** 2026-01-11 | **Context:** RAG Vietnamese CPU-only system (3B-7B models)

---

## 1. Core Parameter Settings

### n_threads (CPU Threads)
- **Recommendation:** Set to **physical core count** (not logical/hyperthreaded)
- 4-8 threads often optimal even on 16-core CPUs due to memory bandwidth limits
- Default `-1` auto-detects; good starting point
- RAM speed more impactful than thread count for CPU inference

### n_batch (Batch Size)
- Controls **prompt ingestion speed only** (not token generation)
- Recommended: **512** (default) for most cases
- Higher values = faster prompt processing, no effect on generation
- Must fit within available RAM; reduce if OOM errors occur

### n_ctx (Context Size)
- **For 3B models:** 2048-4096 tokens reasonable
- **For 7B models:** 4096-8192 tokens (requires 16GB+ RAM)
- Each 1K context needs ~100-200MB RAM for 7B Q4 models
- Current project uses 16384 - may be excessive for CPU; consider reducing

---

## 2. Quantization Speed/Quality Tradeoffs

| Quant | Size (7B) | Quality | Speed | Recommendation |
|-------|-----------|---------|-------|----------------|
| Q5_K_M | ~4.8 GB | Best | Slower | Quality priority |
| **Q4_K_M** | ~4.1 GB | Good | **Best balance** | **Recommended** |
| Q3_K_M | ~3.3 GB | Acceptable | Fastest | Memory constrained |
| Q3_K_S | ~2.9 GB | Poor | Fastest | Not recommended |

**Key findings:**
- Q4_K_M = best quality/size/speed balance for CPU
- K_M variants superior to K_S
- Q3 and below: significant quality degradation
- For 3B models: Q5_K_M viable due to smaller base size

---

## 3. Flash Attention on CPU

**Status:** Not beneficial for CPU-only inference

- Flash Attention optimizes GPU VRAM<->RAM transfers via tiling
- CPU inference doesn't benefit from this optimization
- No performance gain; may cause slight overhead
- **Recommendation:** Disable or ignore for CPU deployments

---

## 4. Speculative Decoding

**Potential gain:** 25-60% faster token generation

**How it works:**
1. Small draft model (0.5B) generates candidate tokens quickly
2. Target model (7B) validates in parallel
3. Reduces memory bandwidth bottleneck impact

**CPU implementation:**
- Requires separate draft model (adds complexity)
- Best draft models: ~0.5B params (TinyLlama, Qwen-0.5B)
- Diminishing returns with larger draft models
- **Trade-off:** Added memory (~1-2GB) for draft model

**Recommendation:** Consider if generation speed critical; adds deployment complexity

---

## 5. Best Practices for 3B-7B on CPU

### Hardware Requirements
| Model | Min RAM | Recommended RAM | CPU Threads |
|-------|---------|-----------------|-------------|
| 3B Q4 | 8 GB | 16 GB | 4-6 |
| 7B Q4 | 16 GB | 32 GB | 6-8 |

### Optimization Checklist
1. **Use Q4_K_M quantization** - best balance
2. **Set n_threads = physical cores** (not logical)
3. **Reduce n_ctx if possible** - 4096 sufficient for most RAG
4. **Ensure AVX2/AVX512 support** - compile with correct flags
5. **Close background apps** - maximize available RAM bandwidth
6. **Consider smaller models** - 3B often sufficient for RAG QA

### llama-cpp-python Settings
```python
Llama(
    model_path="model-Q4_K_M.gguf",
    n_ctx=4096,          # Reduced from 16384
    n_threads=6,         # Physical cores
    n_batch=512,         # Default, good for prompts
    n_gpu_layers=0,      # CPU only
    verbose=False
)
```

---

## 6. Actionable Recommendations for Project

| Current | Recommended | Impact |
|---------|-------------|--------|
| CTX_LEN=16384 | CTX_LEN=4096-8192 | -50% RAM, faster |
| Auto threads | n_threads=physical cores | +10-20% speed |
| Unknown quant | Q4_K_M | Best balance |
| No spec decode | Optional: add 0.5B draft | +25-50% gen speed |

### Quick Wins (Low effort, high impact)
1. Reduce context length to 4096-8192
2. Explicitly set n_threads to physical core count
3. Ensure using Q4_K_M or Q5_K_M quantization

### Advanced (Higher effort)
1. Implement speculative decoding with TinyLlama draft
2. Enable mmap for faster model loading
3. Profile with llamabench to find optimal thread count

---

## Sources

- [Reddit - llama.cpp optimization discussions](https://reddit.com)
- [Towards Data Science - Quantization comparison](https://towardsdatascience.com)
- [Medium - CPU inference best practices](https://medium.com)
- [GitHub - llama.cpp issues and PRs](https://github.com)
- [NVIDIA - Flash Attention documentation](https://nvidia.com)
- [Puget Systems - LLM benchmarks](https://pugetsystems.com)
