# Phase 1: RAG Fusion with Reciprocal Rank Fusion (RRF)

## Context Links

- [Research: RAG Fusion RRF](./research/researcher-01-rag-fusion-rrf.md)
- [Scout: RAG Pipeline](./scout/scout-01-rag-pipeline.md)
- [Main Plan](./plan.md)

## Overview

Implement RAG Fusion: generate 2-3 query variants via LLM, run parallel hybrid_search for each, merge results using RRF scoring. Target: improve retrieval diversity and handle ambiguous Vietnamese queries.

## Key Insights from Research

1. **RRF Formula**: `score(d) = SUM(1/(k + rank))` with k=60 default
2. **Query variants**: LLM-based for semantic diversity, rule-based as fallback
3. **Parallel retrieval**: ThreadPoolExecutor with max 4 workers
4. **Batch embedding**: Encode all variants in single call for 30-50% speedup

## Requirements

### Functional
- FR-1: Generate 2-3 query variants from original query
- FR-2: Run parallel hybrid_search for each variant
- FR-3: Merge results using RRF scoring algorithm
- FR-4: Return unified ranked list to reranker
- FR-5: Feature flag to enable/disable

### Non-Functional
- NFR-1: Latency increase <2s per query
- NFR-2: Backwards compatible with existing pipeline
- NFR-3: Configurable via environment variables

## Architecture Diagram

```
                    ┌─────────────────┐
                    │   User Query    │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │  expand_query() │  <- existing
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
    ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
    │ Query Var 1 │  │ Query Var 2 │  │ Query Var 3 │  <- NEW: LLM generation
    │  (original) │  │  (synonym)  │  │  (rephrase) │
    └──────┬──────┘  └──────┬──────┘  └──────┬──────┘
           │                │                │
           ▼                ▼                ▼
    ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
    │hybrid_search│  │hybrid_search│  │hybrid_search│  <- parallel execution
    └──────┬──────┘  └──────┬──────┘  └──────┬──────┘
           │                │                │
           └────────────────┼────────────────┘
                            │
                            ▼
                   ┌─────────────────┐
                   │   RRF Fusion    │  <- NEW: merge ranked lists
                   │  k=60 default   │
                   └────────┬────────┘
                            │
                            ▼
                   ┌─────────────────┐
                   │ rerank_passages │  <- existing
                   └─────────────────┘
```

## Related Code Files

| File | Line | Function | Integration |
|------|------|----------|-------------|
| `index_and_run.py` | 720-952 | `hybrid_search()` | Call per query variant |
| `index_and_run.py` | 744 | `expand_query(query)` | Insert fusion AFTER this |
| `index_and_run.py` | 955-1000 | `rerank_passages()` | Receives fused results |
| `core/query.py` | 108-160 | `expand_query()` | Reference for expansion logic |
| `core/query.py` | 216-234 | `decompose_query()` | Reference for LLM query gen |
| `core/config_values.py` | 66-68 | `HYBRID_*` config | Add RRF config here |
| `core/search.py` | 94-133 | `calculate_hybrid_score()` | Reference for scoring |

## Implementation Steps

### Step 1: Add Configuration (core/config_values.py)

```python
# Line ~68, after HYBRID_POOL
self.USE_RAG_FUSION = self._safe_bool("USE_RAG_FUSION", False)
self.RRF_K = self._safe_int("RRF_K", 60)
self.MAX_QUERY_VARIANTS = self._safe_int("MAX_QUERY_VARIANTS", 3)
self.USE_LLM_QUERY_EXPANSION = self._safe_bool("USE_LLM_QUERY_EXPANSION", True)
```

### Step 2: Create RRF Fusion Module (core/rrf_fusion.py)

```python
"""
RRF Fusion module for RAG query fusion
"""
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, List, Tuple
import json

QUERY_GEN_PROMPT = """Tao {n} cau hoi khac nhau tu cau hoi goc.
Moi cau hoi phai giu y nghia nhung dung tu ngu/goc nhin khac.

Cau hoi goc: {query}

Tra ve JSON: ["query1", "query2", ...]"""


def generate_query_variants_llm(
    query: str,
    llm,
    n: int = 2
) -> List[str]:
    """Generate query variants using LLM"""
    prompt = QUERY_GEN_PROMPT.format(n=n, query=query)
    try:
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": "Tra loi bang JSON array."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=256
        )
        text = response["choices"][0]["message"]["content"]
        # Extract JSON from response
        start = text.find("[")
        end = text.rfind("]") + 1
        if start >= 0 and end > start:
            variants = json.loads(text[start:end])
            return [query] + variants[:n]
    except Exception:
        pass
    return [query]


def generate_query_variants_rules(query: str) -> List[str]:
    """Rule-based query expansion (CPU-friendly fallback)"""
    queries = [query]
    synonyms = {
        "quy dinh": "dieu le",
        "nghia vu": "trach nhiem",
        "dieu kien": "yeu cau tieu chuan",
        "giang vien": "nha giao giao vien",
    }
    q_lower = query.lower()
    for word, syn in synonyms.items():
        if word in q_lower:
            queries.append(query.replace(word, syn))
            if len(queries) >= 3:
                break
    return queries[:3]


def fuse_with_rrf(
    all_results: List[List[Dict]],
    k: int = 60,
    top_n: int = 10
) -> List[Dict]:
    """
    Fuse multiple ranked lists using Reciprocal Rank Fusion.

    Args:
        all_results: List of ranked result lists from each query variant
        k: Smoothing constant (default 60)
        top_n: Number of results to return

    Returns:
        Fused and sorted list of unique documents
    """
    doc_scores: Dict[str, Tuple[float, Dict]] = {}

    for results in all_results:
        for rank, doc in enumerate(results, 1):
            # Use (source, order) as unique key
            doc_id = (doc["meta"].get("source", ""), doc["meta"].get("order", 0))
            rrf_score = 1.0 / (k + rank)

            if doc_id in doc_scores:
                doc_scores[doc_id] = (
                    doc_scores[doc_id][0] + rrf_score,
                    doc_scores[doc_id][1]
                )
            else:
                doc_scores[doc_id] = (rrf_score, doc)

    # Sort by RRF score descending
    sorted_docs = sorted(
        doc_scores.values(),
        key=lambda x: x[0],
        reverse=True
    )

    return [doc for _, doc in sorted_docs[:top_n]]


def rag_fusion_search(
    query: str,
    hybrid_search_fn: Callable,
    index, bm25, chunks, emb_model,
    llm=None,
    top_k: int = 10,
    rrf_k: int = 60,
    use_llm: bool = True,
    max_variants: int = 3,
    session_id: str = None,
    logger=None
) -> List[Dict]:
    """
    RAG Fusion search with RRF merging.

    Args:
        query: Original user query
        hybrid_search_fn: Reference to hybrid_search function
        index, bm25, chunks, emb_model: Search components
        llm: LLM for query generation (optional)
        top_k: Results per query variant
        rrf_k: RRF smoothing constant
        use_llm: Whether to use LLM for query variants
        max_variants: Maximum query variants to generate
        session_id: Debug session ID
        logger: Logger instance

    Returns:
        Fused list of documents
    """
    # Step 1: Generate query variants
    if use_llm and llm is not None:
        queries = generate_query_variants_llm(query, llm, n=max_variants-1)
    else:
        queries = generate_query_variants_rules(query)

    if logger:
        logger.step_debugging(f"RAG Fusion queries: {queries}")

    # Step 2: Parallel retrieval
    def search_variant(q):
        return hybrid_search_fn(
            q, index, bm25, chunks, emb_model,
            top_k=top_k, session_id=session_id
        )

    with ThreadPoolExecutor(max_workers=min(len(queries), 4)) as executor:
        all_results = list(executor.map(search_variant, queries))

    # Step 3: RRF fusion
    fused = fuse_with_rrf(all_results, k=rrf_k, top_n=top_k * 2)

    if logger:
        logger.step_debugging(f"RAG Fusion merged: {len(fused)} docs from {len(queries)} queries")

    return fused
```

### Step 3: Integrate into index_and_run.py

```python
# At imports section (~line 50)
from core.rrf_fusion import rag_fusion_search

# After line 744 (expand_query call), replace hybrid_search call:
# BEFORE:
#   items = hybrid_search(query, index, bm25, chunks, ...)
#
# AFTER:
if config.USE_RAG_FUSION:
    items = rag_fusion_search(
        query=query,
        hybrid_search_fn=hybrid_search,
        index=index, bm25=bm25, chunks=chunks, emb_model=emb_model,
        llm=llm if config.USE_LLM_QUERY_EXPANSION else None,
        top_k=top_k,
        rrf_k=config.RRF_K,
        use_llm=config.USE_LLM_QUERY_EXPANSION,
        max_variants=config.MAX_QUERY_VARIANTS,
        session_id=session_id,
        logger=rag_logger
    )
else:
    items = hybrid_search(query, index, bm25, chunks, emb_model, ...)
```

### Step 4: Add Debug Breakpoints

```python
# In rag_fusion_search, after fusion:
rag_debugger.breakpoint(
    "rag_fusion",
    session_id=session_id,
    query_variants=queries,
    results_per_variant=[len(r) for r in all_results],
    fused_count=len(fused),
    rrf_k=rrf_k
)
```

### Step 5: Add Tests (tests/test_rrf_fusion.py)

```python
import pytest
from core.rrf_fusion import fuse_with_rrf, generate_query_variants_rules

def test_rrf_fusion_basic():
    """Test RRF fusion with simple ranked lists"""
    list1 = [
        {"meta": {"source": "doc1", "order": 1}, "text": "a"},
        {"meta": {"source": "doc2", "order": 1}, "text": "b"},
    ]
    list2 = [
        {"meta": {"source": "doc2", "order": 1}, "text": "b"},
        {"meta": {"source": "doc3", "order": 1}, "text": "c"},
    ]

    fused = fuse_with_rrf([list1, list2], k=60, top_n=3)

    # doc2 should rank highest (appears in both lists)
    assert fused[0]["meta"]["source"] == "doc2"
    assert len(fused) == 3

def test_query_variants_rules():
    """Test rule-based query expansion"""
    variants = generate_query_variants_rules("dieu kien giang vien")
    assert len(variants) >= 1
    assert variants[0] == "dieu kien giang vien"
```

## Todo List

- [ ] Create `core/rrf_fusion.py` module
- [ ] Add config values to `core/config_values.py`
- [ ] Integrate into `index_and_run.py` main pipeline
- [ ] Add debug breakpoints for tracing
- [ ] Create unit tests for RRF functions
- [ ] Update `.env.example` with new config options
- [ ] Performance testing with latency measurements
- [ ] A/B testing infrastructure (optional)

## Success Criteria

| Criterion | Measurement | Target |
|-----------|-------------|--------|
| Feature works | Unit tests pass | 100% |
| Latency acceptable | Per-query increase | <2s |
| Retrieval improved | Manual eval on 20 queries | 10%+ improvement |
| No regressions | Existing 156 tests pass | 100% |
| Feature toggleable | USE_RAG_FUSION=false works | Yes |

## Risk Assessment

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| LLM query gen adds latency | High | Medium | Rule-based fallback, feature flag |
| Parallel search overloads CPU | Medium | Low | Limit workers to 4 |
| RRF degrades for small result sets | Low | Low | Fallback to single-query if <3 results |
| Query variants irrelevant | Medium | Medium | Tune LLM prompt, add validation |

## Security Considerations

1. **Input validation**: Sanitize LLM-generated query variants
2. **Resource limits**: Cap ThreadPoolExecutor workers
3. **Logging**: Don't log sensitive query content in production
4. **Timeout**: Add timeout to parallel searches (30s max)

## Performance Optimization

1. **Batch embeddings**: Encode all query variants in single call
2. **Result caching**: LRU cache for repeated queries
3. **Early termination**: Skip fusion if first query returns high-confidence results
4. **Async option**: Consider async/await for non-blocking retrieval

## Unresolved Questions

1. **Optimal k value**: Start with k=60, needs A/B testing for Vietnamese legal docs
2. **LLM vs rule-based**: Which provides better variant quality on this corpus?
3. **Interaction with reranker**: Does RRF before reranking help or hurt?
4. **Query complexity threshold**: Should simple queries skip fusion?
