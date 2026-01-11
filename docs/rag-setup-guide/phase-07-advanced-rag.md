# Phase 07: Advanced RAG Features (Optional)

## Context Links
- Parent: [plan.md](plan.md)
- Previous: [Phase 06](phase-06-gpu-setup.md)
- Docs: [INSTALLATION.md](../../docs/INSTALLATION.md#12-advanced-rag-features)

## Overview

| Field | Value |
|-------|-------|
| Date | 2026-01-10 |
| Priority | P3 - Optional |
| Effort | 15 min |
| Implementation Status | ⬜ Pending |
| Review Status | ⬜ Pending |

Bật các tính năng RAG nâng cao: RAG Fusion, CRAG-lite, Graph RAG.

## Architecture

```
┌─────────────┐
│ User Query  │
└──────┬──────┘
       │
       ▼
┌──────────────────┐
│  RAG Fusion      │ ← Query expansion + RRF
│  (Phase 1)       │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│  CRAG-lite       │ ← Context quality check
│  (Phase 2)       │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│  Graph RAG       │ ← Knowledge graph traversal
│  (Phase 3)       │
└────────┬─────────┘
         │
         ▼
┌─────────────┐
│   LLM       │
└─────────────┘
```

## Implementation Steps

### Step 1: Enable RAG Fusion

Add to `.env`:
```env
# RAG Fusion (Phase 1)
USE_RAG_FUSION=true
RRF_K=60                      # RRF parameter
MAX_QUERY_VARIANTS=3          # Number of query variants
USE_LLM_QUERY_EXPANSION=true  # Use LLM for expansion
```

**What it does:**
- Generates multiple query variants
- Runs parallel searches for each
- Combines results using Reciprocal Rank Fusion

**Trade-off:** +100-200% latency, +10% quality

### Step 2: Enable CRAG-lite

Add to `.env`:
```env
# CRAG-lite (Phase 2)
USE_CRAG_EVALUATION=true
CRAG_THRESHOLD=0.5     # Relevance threshold (0-1)
CRAG_MAX_RETRIES=1     # Retry count if context poor
CRAG_BATCH_SIZE=5      # Passages per batch
```

**What it does:**
- Evaluates retrieved context quality
- Filters out irrelevant passages
- Retries search if threshold not met

**Trade-off:** +50-100% latency, reduces hallucination

### Step 3: Enable Graph RAG (Experimental)

Add to `.env`:
```env
# Graph RAG (Phase 3) - Experimental
USE_GRAPH_RAG=true
GRAPH_HOPS=2           # Graph traversal depth
GRAPH_TOP_K=5          # Entities to return
GRAPH_MERGE_WEIGHT=0.3 # Weight for merging
```

**Note:** Graph RAG requires:
- Separate graph index build (not auto)
- Higher RAM for graph storage
- Entity extraction pipeline

### Step 4: Restart Server

```bash
python index_and_run.py
```

### Step 5: Verify Features Enabled

Check logs for:
```
[INFO] RAG Fusion: enabled (k=60, variants=3)
[INFO] CRAG Evaluation: enabled (threshold=0.5)
```

## Comparison Table

| Feature | Latency | Quality | RAM | Use Case |
|---------|---------|---------|-----|----------|
| Baseline | - | ★★★☆☆ | - | Default |
| RAG Fusion | +100-200% | ★★★★☆ | +10% | Ambiguous queries |
| CRAG-lite | +50-100% | ★★★★☆ | +5% | High accuracy needs |
| Graph RAG | +200-300% | ★★★★★ | +50% | Multi-hop reasoning |

## Recommended Configurations

**Quality-focused (slower):**
```env
USE_RAG_FUSION=true
USE_CRAG_EVALUATION=true
USE_GRAPH_RAG=false
```

**Speed-focused (faster):**
```env
USE_RAG_FUSION=false
USE_CRAG_EVALUATION=false
USE_GRAPH_RAG=false
```

**Balanced:**
```env
USE_RAG_FUSION=true
USE_CRAG_EVALUATION=false
USE_GRAPH_RAG=false
```

## Todo List

- [ ] Decide which features to enable
- [ ] Add configuration to .env
- [ ] Restart server
- [ ] Verify features in logs
- [ ] Test query quality improvement

## Success Criteria

- [ ] Server starts with features enabled
- [ ] Logs show feature status
- [ ] Query responses show improved quality

## Risk Assessment

| Risk | Mitigation |
|------|------------|
| Too slow | Disable features one by one |
| OOM with Graph RAG | Disable or reduce GRAPH_HOPS |
| Poor quality with CRAG | Adjust CRAG_THRESHOLD |

## Next Steps

→ [Phase 08: Monitoring](phase-08-monitoring.md)
