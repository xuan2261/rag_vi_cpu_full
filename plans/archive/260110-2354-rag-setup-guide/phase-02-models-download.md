# Phase 02: Models Download

## Context Links
- Parent: [plan.md](plan.md)
- Previous: [Phase 01](phase-01-environment-setup.md)
- Docs: [INSTALLATION.md](../../docs/INSTALLATION.md#4-cài-đặt-models)

## Overview

| Field | Value |
|-------|-------|
| Date | 2026-01-10 |
| Priority | P1 - Required |
| Effort | 30 min (tùy tốc độ mạng) |
| Implementation Status | ⬜ Pending |
| Review Status | ⬜ Pending |

Tải 3 models cần thiết: LLM (GGUF), Embedding, Reranker.

## Requirements

- Git LFS installed: `git lfs install`
- ~10GB disk space
- Stable internet connection

## Architecture

```
models/
├── model/                         # LLM (GGUF format)
│   └── qwen2.5-3b-instruct.Q4_K_M.gguf
├── embedding/                     # Embedding model
│   └── vietnamese-bi-encoder/
└── bge-reranker-v2-m3/           # Reranker model
```

## Implementation Steps

### Step 1: Create Directories
```bash
mkdir -p models/model
mkdir -p models/embedding
```

### Step 2: Download LLM Model (Qwen 2.5 3B - Recommended)

**Option A: wget/curl**
```bash
# ~2GB download
wget -O models/model/qwen2.5-3b-instruct.Q4_K_M.gguf \
  "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf"
```

**Option B: huggingface-cli**
```bash
pip install huggingface-hub
huggingface-cli download Qwen/Qwen2.5-3B-Instruct-GGUF \
  qwen2.5-3b-instruct-q4_k_m.gguf \
  --local-dir models/model
```

### Step 3: Download Embedding Model
```bash
git lfs install
git clone https://huggingface.co/bkai-foundation-models/vietnamese-bi-encoder \
  models/embedding/vietnamese-bi-encoder
```

**Alternative (Python):**
```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('bkai-foundation-models/vietnamese-bi-encoder')
model.save('models/embedding/vietnamese-bi-encoder')
```

### Step 4: Download Reranker Model
```bash
git clone https://huggingface.co/BAAI/bge-reranker-v2-m3 \
  models/bge-reranker-v2-m3
```

### Step 5: Verify Downloads
```bash
# Check LLM exists
ls -la models/model/*.gguf

# Check Embedding
ls models/embedding/vietnamese-bi-encoder/

# Check Reranker
ls models/bge-reranker-v2-m3/
```

## Model Comparison Table

| Model | Size | RAM/VRAM | Vietnamese Quality |
|-------|------|----------|-------------------|
| Qwen 2.5 3B Q4 | 2 GB | 4 GB | ★★★★☆ |
| Vistral 7B Q4 | 4 GB | 6 GB | ★★★★★ |
| Llama 3.1 8B Q4 | 5 GB | 8 GB | ★★★☆☆ |

## Todo List

- [ ] Install Git LFS
- [ ] Create model directories
- [ ] Download LLM (GGUF)
- [ ] Download Embedding model
- [ ] Download Reranker model
- [ ] Verify all models exist

## Success Criteria

- [ ] LLM file exists: `models/model/qwen2.5-3b-instruct.Q4_K_M.gguf`
- [ ] Embedding dir exists: `models/embedding/vietnamese-bi-encoder/`
- [ ] Reranker dir exists: `models/bge-reranker-v2-m3/`

## Risk Assessment

| Risk | Mitigation |
|------|------------|
| Download interrupted | Resume with `wget -c` or re-run git clone |
| Git LFS quota exceeded | Use huggingface-cli instead |
| Disk space insufficient | Check with `df -h`, clean up if needed |

## Next Steps

→ [Phase 03: Configuration](phase-03-configuration.md)
