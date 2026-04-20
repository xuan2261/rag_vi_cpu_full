# Explore Report: LLM Model Loading & Architecture

**Date**: 2026-04-04  
**Project**: RAG System Tiếng Việt - CPU Full  
**Scope**: Model initialization, loading strategy, inference engine, configuration

---

## 1. LLM Model Loading Overview

### Model Format
- **Format**: GGUF (Quantized binary format optimized for CPU/GPU inference)
- **Quantization Scheme**: Q4_K_M (4-bit quantization, medium variant)
- **Alternative Quantization**: IQ4_XS (4-bit variant, extreme short)
- **Available Models**:
  - `qwen2.5-1.5b-instruct-q4_k_m.gguf` (1.1 GB)
  - `Arcee-VyLinh.Q4_K_M.gguf` (2.0 GB)
  - `Arcee-VyLinh.IQ4_XS.gguf` (1.8 GB)
  - `vi-qwen2-1.5b-rag-q4_k_m.gguf` (941 MB)

### Directory Structure
```
models/
├── model/                          # LLM (GGUF) models
│   ├── *.gguf                     # Quantized GGUF files
├── embedding/                      # Embedding models
│   └── vietnamese-bi-encoder/     # HuggingFace format
└── bge-reranker-v2-m3/           # Reranker model
```

---

## 2. Inference Engine

### LLM Inference
- **Library**: `llama-cpp-python` (v0.3.16)
- **Class**: `Llama` from `llama_cpp` module
- **File**: `core/model_initializer.py:load_llm()`
- **Approach**: Direct GGUF model loading with llama-cpp backend

### Embedding Model
- **Library**: `sentence-transformers` (via FlagEmbedding v1.2.10)
- **Class**: `SentenceTransformer`
- **File**: `core/model_initializer.py:load_emb()`
- **Format**: HuggingFace model directory structure

### Reranker
- **Library**: `FlagEmbedding` (v1.2.10)
- **Class**: `FlagReranker`
- **File**: `core/model_initializer.py:load_reranker()`
- **Fallback**: Graceful degradation if FlagEmbedding not installed

---

## 3. Model Loading Code Patterns

### LLM Loading (Lines 70-191 in model_initializer.py)

Key initialization with configuration:
- `n_ctx`: 16384 tokens context window (from CTX_LEN config)
- `n_gpu_layers`: 0 by default (CPU-only)
- `n_threads`: CPU count or 4
- `n_batch`: 8192 (optimized for batch processing)
- `use_mmap`: True (memory-map for faster loading)
- `use_mlock`: True (prevent RAM swapping)
- Warmup phase: Executes sample Vietnamese query post-load

### Embedding Loading (Lines 194-238)
- Direct SentenceTransformer initialization from path
- Loads model from `models/embedding/vietnamese-bi-encoder` by default
- Thread-safe singleton caching

### Reranker Loading (Lines 241-292)
- FlagReranker with device selection (CPU/CUDA)
- FP16 support when GPU available
- Graceful fallback if FlagEmbedding not installed

---

## 4. Configuration Parameters

### File: `core/config_values.py`

**LLM Runtime Configuration**
- `GGUF_PATH`: Default `models/model/qwen2.5-3b-instruct.Q4_K_M.gguf`
- `CTX_LEN`: 16384 tokens context window
- `N_GPU_LAYERS`: 0 (CPU-only by default)
- `N_THREADS`: os.cpu_count() or 4

**LLM Optimization (CPU-targeted)**
- `LLM_N_BATCH`: 8192 (prompt processing batch size)
- `LLM_USE_MMAP`: True (memory-map for faster loading)
- `LLM_USE_MLOCK`: True (lock in RAM, prevent swap)
- `LLM_OFFLOAD_KVCACHE`: True (GPU offload if N_GPU_LAYERS > 0)

**LLM Generation Parameters**
- `MAX_TOKENS`: 1500 (max response length)
- `TEMPERATURE`: 0.1 (low = deterministic)
- `TOP_P`: 0.9 (nucleus sampling)
- `REPEAT_PENALTY`: 1.15 (prevent token repetition)

**Model Profiles** (auto-detected from path):
- `arcee-vylinh`: temp=0.25, max_tokens=1024, penalty=1.1
- `vi-qwen2`: temp=0.1, max_tokens=1024, penalty=1.15

**Embedding & Reranker Config**
- `EMB_MODEL`: `models/embedding/vietnamese-bi-encoder`
- `RERANKER_PATH`: `models/bge-reranker-v2-m3`
- `RERANKER_USE_GPU`: False (CPU by default)
- `RERANKER_USE_FP16`: True (when GPU available)
- `RERANKER_BATCH_SIZE`: 16

---

## 5. Model Initialization Flow

### Startup Sequence (index_and_run.py)

1. Load Config → `get_config()` reads .env + defaults
2. Init Paths → `init_model_paths(llm_path, emb_path)` sets globals
3. Load LLM → `load_llm()` creates Llama instance + warmup
4. Load Embedding → `load_emb()` loads SentenceTransformer
5. Load Reranker → `load_reranker()` loads FlagReranker (optional)
6. Performance Tracking → ModelInfo registered with metrics

### Caching Strategy
- Thread-safe singleton pattern using `threading.Lock()`
- Global variables: `_llm_cache`, `_emb_cache`, `_reranker_cache`
- Cache invalidation: When model path changes, old model unloaded
- Warmup phase: Post-load execution of sample Vietnamese query

---

## 6. Model-Related Constraints

### CPU-Only Configuration (Default)
- `N_GPU_LAYERS = 0` → All layers on CPU
- No CUDA dependencies in default config
- Memory optimization: mmap + mlock, Q4_K_M quantization (~2GB)

### Memory & Performance Trade-offs
- `CHUNK_SIZE`: 1200 chars (retrieval precision vs context)
- `MAX_CONTEXT_TOKENS`: 4096 (prompt limit for 16384 context)
- `TOP_K_DEFAULT`: 5 (retrieved passages)
- `HYBRID_POOL`: 50 (candidates before reranking)

### Model Size Requirements
- **LLM**: 0.9-2 GB (Q4_K_M quantization)
- **Embedding**: ~500 MB
- **Reranker**: ~500 MB
- **Total**: ~3.5 GB loaded

---

## 7. Dependencies & Versions

- `llama-cpp-python` v0.3.16: GGUF inference engine
- `sentence-transformers` via FlagEmbedding: Embedding models
- `FlagEmbedding` v1.2.10: Reranking + embedding
- `rank-bm25` v0.2.2: Keyword search
- `faiss-cpu` v1.8.0.post1: Vector search (CPU)
- `fastapi` v0.111.0: Web server

---

## 8. Key Takeaways

### ✅ Strengths
1. GGUF Format: Efficient CPU inference without conversion
2. llama-cpp-python: Direct C++ backend for performance
3. Configuration-driven: All params in config_values.py
4. Thread-safe caching: Singleton pattern prevents duplicate loads
5. Model profiles: Auto-detect optimal params based on model name
6. Warmup phase: Ensures model ready before serving
7. Graceful fallbacks: Reranker optional, embedding always available

### ⚠️ Considerations
1. CPU-only default: N_GPU_LAYERS=0 slower on high-end GPU systems
2. Model path normalization: May have edge cases
3. No dynamic model swapping: Requires cache reset
4. Memory overhead: mlock + model = 3-4GB RAM minimum

### 📊 Inference Path
```
Query → Embedding (SentenceTransformer) → FAISS/BM25 → 
  Reranking (FlagReranker) → Context Format → 
  LLM Response (Llama-cpp) → Output
```

---

## 9. File References

| File | Purpose |
|------|---------|
| `core/model_initializer.py` | Main model loader |
| `core/config_values.py` | Config singleton |
| `core/pipeline_executor.py` | Inference pipeline |
| `index_and_run.py` | Entry point |
| `core/model_loader.py` | Path normalization |

---

## Unresolved Questions

1. What are optimal N_THREADS values for different CPU counts?
2. Can n_batch > 8192 improve throughput on systems with >64GB RAM?
3. How often does warmup phase help vs cold start?
4. What's actual inference speed per token on CPU?
5. Can concurrent requests share model cache safely?

