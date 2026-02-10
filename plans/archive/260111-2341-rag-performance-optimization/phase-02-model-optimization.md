# Phase 2: Model Optimization

## Context

After Phase 1 config tuning (~65-70s), LLM generation remains the bottleneck. Current model Arcee-VyLinh 7B runs at 4.7 TPS on CPU. Smaller models (3B) can achieve 10-15 TPS, reducing generation time by 50-70%.

**Effort:** 2-4 hours
**Expected Impact:** 65-70s → 20-25s

---

## Overview

1. Benchmark candidate models for Vietnamese quality vs speed
2. Optimize llama.cpp parameters for CPU inference
3. Preload reranker at startup (eliminate 1.1s cold start)
4. Select optimal model for production

---

## Requirements

- Download candidate models (2-4GB each)
- Create benchmark script
- Access to modify `index_and_run.py`
- Test queries for quality evaluation

---

## Candidate Models

| Model | Size | Quant | Est. TPS | Vietnamese | Download |
|-------|------|-------|----------|------------|----------|
| **Qwen2.5-3B-Instruct** | 3B | Q4_K_M | 12-15 | Good | ⭐⭐⭐ Priority |
| **Vistral-7B-Chat** | 7B | Q4_K_M | 5-7 | Excellent | ⭐⭐⭐ Compare |
| **Phi-3-mini-4k** | 3.8B | Q5_K_M | 10-12 | Moderate | ⭐⭐ |
| **SeaLLMs-v3-7B** | 7B | Q3_K_M | 6-8 | Excellent | ⭐⭐ |
| **Gemma-2-2B-IT** | 2B | Q5_K_M | 18-22 | Basic | ⭐ |

### Download URLs (HuggingFace)

```bash
# Qwen2.5-3B (recommended first try)
# https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF

# Vistral-7B (Vietnamese-optimized)
# https://huggingface.co/vilm/vistral-7b-chat-gguf

# Phi-3-mini
# https://huggingface.co/microsoft/Phi-3-mini-4k-instruct-gguf
```

---

## Implementation Steps

### Step 1: Download Candidate Models

```bash
cd models/model

# Download Qwen2.5-3B (primary candidate)
# Use huggingface-cli or manual download
huggingface-cli download Qwen/Qwen2.5-3B-Instruct-GGUF \
  qwen2.5-3b-instruct-q4_k_m.gguf \
  --local-dir .

# Download Vistral-7B (Vietnamese comparison)
huggingface-cli download vilm/vistral-7b-chat-gguf \
  vistral-7b-chat.Q4_K_M.gguf \
  --local-dir .
```

### Step 2: Create Benchmark Script

**File:** `scripts/benchmark_models.py`

```python
#!/usr/bin/env python3
"""
Model Benchmark Script for RAG Performance Optimization
Compares inference speed and response quality across models.
"""

import json
import time
from pathlib import Path
from llama_cpp import Llama

# Configuration
MODELS_DIR = Path("models/model")
RESULTS_FILE = Path("benchmark_results.json")

# Test queries (Vietnamese legal domain)
TEST_QUERIES = [
    "Điều kiện thăng cấp bậc hàm sĩ quan là gì?",
    "Quyền hạn của chỉ huy trưởng bao gồm những gì?",
    "Quy định về kỷ luật quân đội?",
]

# Models to benchmark
MODELS = [
    {"name": "Arcee-VyLinh-7B", "file": "Arcee-VyLinh.Q4_K_M.gguf"},
    {"name": "Qwen2.5-3B", "file": "qwen2.5-3b-instruct-q4_k_m.gguf"},
    {"name": "Vistral-7B", "file": "vistral-7b-chat.Q4_K_M.gguf"},
]

# llama.cpp settings
LLAMA_PARAMS = {
    "n_ctx": 4096,
    "n_threads": 8,
    "n_batch": 512,
    "verbose": False,
}

def benchmark_model(model_path: Path) -> dict:
    """Benchmark a single model."""
    print(f"\n{'='*60}")
    print(f"Benchmarking: {model_path.name}")
    print(f"{'='*60}")

    # Load model
    load_start = time.perf_counter()
    llm = Llama(model_path=str(model_path), **LLAMA_PARAMS)
    load_time = time.perf_counter() - load_start
    print(f"Load time: {load_time:.2f}s")

    results = {
        "model": model_path.name,
        "load_time": load_time,
        "queries": [],
    }

    total_tokens = 0
    total_time = 0

    for query in TEST_QUERIES:
        print(f"\nQuery: {query[:50]}...")

        start = time.perf_counter()
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": "Trả lời ngắn gọn bằng tiếng Việt."},
                {"role": "user", "content": query},
            ],
            max_tokens=300,
            temperature=0.1,
        )
        gen_time = time.perf_counter() - start

        answer = response["choices"][0]["message"]["content"]
        tokens = response.get("usage", {}).get("completion_tokens", len(answer.split()))
        tps = tokens / gen_time if gen_time > 0 else 0

        print(f"  Tokens: {tokens}, Time: {gen_time:.2f}s, TPS: {tps:.1f}")
        print(f"  Answer: {answer[:100]}...")

        results["queries"].append({
            "query": query,
            "tokens": tokens,
            "time": gen_time,
            "tps": tps,
            "answer": answer[:200],
        })

        total_tokens += tokens
        total_time += gen_time

    results["avg_tps"] = total_tokens / total_time if total_time > 0 else 0
    results["total_time"] = total_time

    print(f"\nAverage TPS: {results['avg_tps']:.1f}")

    # Cleanup
    del llm

    return results

def main():
    """Run benchmarks for all models."""
    all_results = []

    for model in MODELS:
        model_path = MODELS_DIR / model["file"]
        if not model_path.exists():
            print(f"SKIP: {model['name']} not found at {model_path}")
            continue

        result = benchmark_model(model_path)
        all_results.append(result)

    # Save results
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    # Summary
    print("\n" + "="*60)
    print("BENCHMARK SUMMARY")
    print("="*60)
    print(f"{'Model':<25} {'Avg TPS':>10} {'Total Time':>12}")
    print("-"*60)
    for r in sorted(all_results, key=lambda x: x["avg_tps"], reverse=True):
        print(f"{r['model']:<25} {r['avg_tps']:>10.1f} {r['total_time']:>10.1f}s")

    print(f"\nResults saved to: {RESULTS_FILE}")

if __name__ == "__main__":
    main()
```

### Step 3: Run Benchmarks

```bash
cd d:\NCKH_2025\rag_vi_cpu_full
python scripts/benchmark_models.py
```

**Expected Output:**
```
Model                     Avg TPS    Total Time
------------------------------------------------------------
Qwen2.5-3B               12.5         24.0s
Vistral-7B                5.8         51.7s
Arcee-VyLinh-7B           4.7         63.8s
```

### Step 4: Optimize llama.cpp Parameters

**Update in `index_and_run.py`** (LLM initialization section):

```python
# Current (around line where Llama is initialized)
llm = Llama(
    model_path=model_path,
    n_ctx=8192,
    n_gpu_layers=0,
    n_threads=8,
    n_batch=64,
    verbose=False,
)

# Optimized
llm = Llama(
    model_path=model_path,
    n_ctx=4096,        # Reduced from 8192
    n_gpu_layers=0,
    n_threads=8,       # Keep at physical core count
    n_batch=512,       # Increased from 64
    verbose=False,
    use_mmap=True,     # Memory-map model for faster loading
    use_mlock=False,   # Don't lock in RAM
)
```

**Parameter Rationale:**
| Parameter | Before | After | Why |
|-----------|--------|-------|-----|
| `n_ctx` | 8192 | 4096 | Matches Phase 1 context reduction |
| `n_batch` | 64 | 512 | Larger batches = faster on CPU |
| `use_mmap` | - | True | Faster model loading |

### Step 5: Preload Reranker at Startup

**Location:** `index_and_run.py` - after LLM preload section

**Current code** (search for "Pre-loading" comments):
```python
rag_logger.info("PRELOAD", "Pre-loading embedding model...")
get_emb()  # Preload embedding
rag_logger.info("PRELOAD", "Pre-loading LLM model...")
get_llm()  # Preload LLM
# Reranker NOT preloaded!
```

**Add reranker preload:**
```python
rag_logger.info("PRELOAD", "Pre-loading embedding model...")
get_emb()
rag_logger.info("PRELOAD", "Pre-loading LLM model...")
get_llm()
# NEW: Preload reranker
rag_logger.info("PRELOAD", "Pre-loading reranker model...")
load_reranker()  # Add this call
rag_logger.info("PRELOAD", "All models pre-loaded successfully")
```

### Step 6: Update Model Path in Config

After benchmarking, update `app_config.json` with best model:

```json
{
  "model_settings": {
    "llm_model_path": "D:\\NCKH_2025\\rag_vi_cpu_full\\models\\model\\qwen2.5-3b-instruct-q4_k_m.gguf",
    "context_length": 4096
  }
}
```

---

## Todo List

- [ ] Download Qwen2.5-3B-Instruct.Q4_K_M.gguf
- [ ] Download Vistral-7B-Chat.Q4_K_M.gguf (comparison)
- [ ] Create scripts/benchmark_models.py
- [ ] Run benchmark on all candidate models
- [ ] Evaluate Vietnamese quality of top 2 models
- [ ] Update llama.cpp params: n_ctx=4096, n_batch=512
- [ ] Add use_mmap=True to Llama initialization
- [ ] Add reranker preload in index_and_run.py
- [ ] Update app_config.json with selected model path
- [ ] Restart and validate response time ~20-25s
- [ ] Quality check: compare answers before/after

---

## Success Criteria

| Metric | Before Phase 2 | Target | Validation |
|--------|----------------|--------|------------|
| Response Time | 65-70s | 20-25s | Single query test |
| Tokens/Second | 4.7 TPS | 10-15 TPS | Debug logs |
| Reranker Cold Start | 1.1s | 0s | First query timing |
| Answer Quality | Baseline | ≥85% | Human review |

---

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| 3B model lower quality | Medium | High | Compare with 7B, fallback option |
| Vietnamese degradation | Medium | High | Test with domain-specific queries |
| Memory increase from preload | Low | Low | Monitor RSS at startup |
| Model download fails | Low | Low | Manual download option |

---

## Quality Evaluation Rubric

For each test query, rate answers 1-5:

| Score | Criteria |
|-------|----------|
| 5 | Complete, accurate, well-formatted |
| 4 | Mostly complete, minor omissions |
| 3 | Acceptable, some missing info |
| 2 | Incomplete or partially incorrect |
| 1 | Wrong or unusable |

**Minimum acceptable:** Average score ≥3.5 across test queries

---

## Rollback Plan

If selected model quality is insufficient:

```bash
# Revert to original model
# Update app_config.json:
"llm_model_path": "D:\\NCKH_2025\\rag_vi_cpu_full\\models\\model\\Arcee-VyLinh.Q4_K_M.gguf"

# Restart server
python index_and_run.py
```

Keep both models available for A/B comparison.
