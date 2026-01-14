# LLM Optimization Strategies for llama-cpp-python

**Date:** 2026-01-12 | **Focus:** CPU/GPU optimization for RAG pipeline

---

## 1. GPU Acceleration (n_gpu_layers)

### Key Findings
- `n_gpu_layers` controls how many model layers offload to GPU
- Set `-1` to offload ALL layers (recommended if VRAM allows)
- 7-8B models need minimum 8GB VRAM for full offload
- KV cache also consumes VRAM; leave headroom for context

### Recommended Configuration
```python
# llama-cpp-python config
llm = Llama(
    model_path="model.gguf",
    n_gpu_layers=-1,        # Full GPU offload
    n_ctx=4096,             # Context window
    use_mmap=True,          # Memory-mapped loading
    use_mlock=False         # Don't lock in RAM if using GPU
)
```

### Incremental Approach
1. Start conservative (e.g., 10 layers)
2. Increase until VRAM maxed or performance plateaus
3. Monitor with `nvidia-smi` during inference

**Sources:** [GitHub](https://github.com), [Reddit LocalLLaMA](https://reddit.com/r/LocalLLaMA), [Medium](https://medium.com)

---

## 2. Quantization Formats Comparison

| Format | BPW | Quality | Size | Use Case |
|--------|-----|---------|------|----------|
| Q5_K_M | ~5.5 | Best | Larger | Quality-critical, multilingual |
| Q4_K_M | ~4.5 | Good | Balanced | **Recommended default** |
| Q3_K_M | ~3.5 | Degraded | Small | Memory-constrained only |
| IQ4_NL | ~4.0 | Good | Compact | Alternative to Q4_K_M |
| IQ2_XXS | ~2.0 | Poor | Tiny | Not recommended |

### Key Insights
- **Q4_K_M**: Best quality/size balance for most RAG use cases
- **Q5_K_M**: Prefer for Vietnamese/multilingual (less perplexity loss)
- K-means quants (K_M) > simpler variants (K_S)
- Mixed-precision: critical layers (attention) kept at higher precision
- Aggressive quants (Q2/Q3) drastically hurt instruction-following

### Perplexity Impact
- Q8: ~0.1% degradation
- Q5_K_M: ~0.5% degradation
- Q4_K_M: ~1-2% degradation
- Q3 and below: >5% degradation

**Sources:** [LessWrong](https://lesswrong.com), [Towards Data Science](https://towardsdatascience.com), [Ionio.ai](https://ionio.ai)

---

## 3. Context Window Optimization

### Memory Scaling
- Attention cost is **quadratic** with context length
- Up to 32K tokens: manageable on modern hardware
- Beyond 32K: memory dominated by KV cache, not weights

### Optimization Strategies
1. **8-bit KV Cache**: Halves context memory usage
2. **Chunking**: Process multiple smaller chunks vs one large context
3. **Summarization**: Compress older context recursively
4. **RAG-specific**: Limit retrieved chunks to essential context

### Recommended Config for RAG
```python
llm = Llama(
    n_ctx=4096,             # Sufficient for RAG (query + ~3-5 chunks)
    n_batch=512,            # Batch size for prompt processing
    # For larger contexts:
    # flash_attn=True,      # If supported
)
```

### Trade-offs
| Context Size | Memory | Speed | Use Case |
|--------------|--------|-------|----------|
| 2048 | Low | Fast | Short Q&A |
| 4096 | Medium | Good | **RAG default** |
| 8192 | High | Slower | Multi-doc synthesis |
| 32K+ | Very High | Slow | Long-form only |

**Sources:** [GitHub llama.cpp](https://github.com/ggerganov/llama.cpp), [Reddit](https://reddit.com)

---

## 4. Speculative Decoding

### How It Works
1. Small "draft" model generates N candidate tokens
2. Main model verifies candidates in single forward pass
3. Accepted tokens = speedup; rejected = regenerate

### Performance Gains
- **25-50% throughput increase** on average
- Up to **3x speedup** in ideal conditions
- Best for code generation tasks
- CPU-only: 30-50% improvement reported

### Implementation
```bash
# llama.cpp CLI
./llama-server \
    -m main_model.gguf \
    --draft-model draft_model.gguf \
    --draft-max 8 \
    --draft-min 2 \
    --draft-p-min 0.8
```

### Draft Model Selection
- Use **same model family** (e.g., Qwen-0.5B for Qwen-7B)
- 0.5B draft models work well
- Larger drafts = diminishing returns
- Draft must fit in remaining VRAM

### Trade-offs
- Adds complexity (two models to manage)
- Requires compatible model pairs
- Memory overhead for draft model
- Verification failures reduce gains

**Sources:** [Medium](https://medium.com), [LM Studio](https://lmstudio.ai), [The Register](https://theregister.com)

---

## 5. Vietnamese-Capable Small Models

### Recommended Models

| Model | Size | Vietnamese | Strengths |
|-------|------|------------|-----------|
| **Qwen2.5-7B** | 7B | Excellent | 100+ languages, strong multilingual |
| **Qwen2.5-3B** | 3B | Good | Mobile-friendly, efficient |
| **Phi-3-mini** | 3.8B | Moderate | 128K context, strong reasoning |
| **Qwen2.5-1.5B** | 1.5B | Acceptable | Ultra-light, 32K context |

### Key Findings
- **Qwen2.5 series**: Best Vietnamese support among small models
- Qwen3-8B explicitly noted for Vietnamese applications
- Phi-3: Excellent reasoning but less multilingual focus
- **No VinaLLaMA benchmarks found** in current research

### Recommendations for RAG
1. **Primary**: Qwen2.5-7B-Q4_K_M (~4.5GB VRAM)
2. **Lightweight**: Qwen2.5-3B-Q5_K_M (~2GB VRAM)
3. **Draft model**: Qwen2.5-0.5B for speculative decoding

**Sources:** [Qwen Blog](https://qwenlm.github.io), [SiliconFlow](https://siliconflow.com), [Medium](https://medium.com)

---

## Summary: Recommended Configuration

### For 8GB+ VRAM (GPU)
```python
llm = Llama(
    model_path="qwen2.5-7b-q4_k_m.gguf",
    n_gpu_layers=-1,
    n_ctx=4096,
    n_batch=512,
    use_mmap=True,
)
```

### For CPU-Only
```python
llm = Llama(
    model_path="qwen2.5-3b-q5_k_m.gguf",
    n_gpu_layers=0,
    n_ctx=2048,          # Smaller context for speed
    n_batch=256,
    n_threads=8,         # Match physical cores
)
```

### Priority Optimizations
1. **Max GPU offload** (biggest impact)
2. **Q4_K_M/Q5_K_M quantization** (quality/speed balance)
3. **Right-size context** (4096 sufficient for RAG)
4. **Speculative decoding** (if draft model available)

---

## Unresolved Questions

1. **VinaLLaMA benchmarks**: No comparative data found for Vietnamese tasks
2. **Flash Attention in llama-cpp-python**: Unclear current support status
3. **Qwen2.5 vs Qwen3 for Vietnamese**: Need direct comparison benchmarks
4. **Optimal draft model size**: 0.5B recommended but task-dependent
5. **IQ formats stability**: Newer formats may have compatibility issues
