# Phase 03: Configuration

## Context Links
- Parent: [plan.md](plan.md)
- Previous: [Phase 02](phase-02-models-download.md)
- Docs: [INSTALLATION.md](../../docs/INSTALLATION.md#3-cấu-hình)

## Overview

| Field | Value |
|-------|-------|
| Date | 2026-01-10 |
| Priority | P1 - Required |
| Effort | 10 min |
| Implementation Status | ⬜ Pending |
| Review Status | ⬜ Pending |

Tạo và cấu hình file `.env` với các biến môi trường.

## Related Code Files

- `core/config_values.py` - RAGConfig singleton
- `.env` - Environment configuration

## Implementation Steps

### Step 1: Create .env File

```bash
# Windows
copy NUL .env

# Linux/macOS
touch .env
```

### Step 2: Add Configuration (CPU Only)

```env
# ============================================
# HVHQ RAG Assistant - CPU Configuration
# ============================================

# --- Model Paths ---
GGUF_PATH=./models/model/qwen2.5-3b-instruct.Q4_K_M.gguf
EMB_MODEL=./models/embedding/vietnamese-bi-encoder
RERANKER_PATH=./models/bge-reranker-v2-m3

# --- LLM Configuration ---
CTX_LEN=8192
N_GPU_LAYERS=0
N_THREADS=4

# --- Hybrid Search ---
HYBRID_ALPHA=0.9
BM25_BOOST=0.7
HYBRID_POOL=60
TOP_K_DEFAULT=5

# --- Processing ---
CHUNK_SIZE=1200
STRICT_MODE=false

# --- Server ---
HOST=0.0.0.0
PORT=8686

# --- Logging ---
LOG_LEVEL=INFO
DEBUG_MODE=false
```

### Step 3: Adjust for Your Hardware

**16GB RAM:**
```env
CTX_LEN=4096
N_THREADS=4
TOP_K_DEFAULT=3
```

**32GB RAM:**
```env
CTX_LEN=8192
N_THREADS=8
TOP_K_DEFAULT=5
```

### Step 4: Verify Configuration

```bash
# Check .env exists
cat .env | head -20
```

## Key Variables Explained

| Variable | Description | Default |
|----------|-------------|---------|
| `GGUF_PATH` | Path to LLM model | Required |
| `EMB_MODEL` | Path to embedding model | Required |
| `CTX_LEN` | Context window size | 8192 |
| `N_GPU_LAYERS` | GPU layers (0=CPU) | 0 |
| `N_THREADS` | CPU threads | 4 |
| `PORT` | Server port | 8686 |

## Todo List

- [ ] Create .env file
- [ ] Add configuration values
- [ ] Adjust for hardware specs
- [ ] Verify paths match downloaded models

## Success Criteria

- [ ] `.env` file exists in root directory
- [ ] `GGUF_PATH` points to valid model file
- [ ] `EMB_MODEL` points to valid model directory

## Risk Assessment

| Risk | Mitigation |
|------|------------|
| Wrong model paths | Double-check paths match Phase 02 |
| CTX_LEN too high | Reduce if OOM errors occur |

## Next Steps

→ [Phase 04: Knowledge Base & Index](phase-04-knowledge-base-index.md)
