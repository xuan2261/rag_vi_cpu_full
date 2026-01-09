# RAG Fusion with Reciprocal Rank Fusion (RRF) Research

## 1. RAG Fusion Overview

RAG Fusion combines multi-query generation with rank fusion to improve retrieval quality. Core flow:
1. Generate N query variations from original query (using LLM)
2. Run parallel retrieval for each query
3. Fuse results using RRF algorithm
4. Return unified ranked list to LLM

## 2. RRF Scoring Formula

```python
def rrf_score(doc_id: str, ranked_lists: List[List[str]], k: int = 60) -> float:
    """
    RRF formula: score(d) = Σ 1/(k + rank(d))
    - k: smoothing constant (default 60)
    - rank: 1-based position in each list
    """
    score = 0.0
    for ranked_list in ranked_lists:
        if doc_id in ranked_list:
            rank = ranked_list.index(doc_id) + 1  # 1-based
            score += 1.0 / (k + rank)
    return score
```

### K Parameter Guidelines
| k Value | Effect | Use Case |
|---------|--------|----------|
| 1-20 | High weight on top ranks | When top results are highly reliable |
| 60 (default) | Balanced, robust across datasets | General purpose, recommended start |
| 80-100 | Flatter distribution | When diversity matters more |

**Recommendation**: Start with k=60, tune between 10-100 based on evaluation.

## 3. Query Generation Strategies

### LLM-based Multi-Query Generation
```python
QUERY_GEN_PROMPT = """
Bạn là trợ lý AI. Tạo {n} câu hỏi khác nhau từ câu hỏi gốc.
Mỗi câu hỏi phải giữ ý nghĩa nhưng dùng từ ngữ/góc nhìn khác.

Câu hỏi gốc: {query}

Trả về JSON: ["query1", "query2", ...]
"""

def generate_query_variations(query: str, llm, n: int = 3) -> List[str]:
    prompt = QUERY_GEN_PROMPT.format(n=n, query=query)
    response = llm(prompt, max_tokens=256)
    variations = json.loads(response)
    return [query] + variations  # Include original
```

### Rule-based Expansion (CPU-friendly alternative)
```python
def expand_query_rules(query: str) -> List[str]:
    """Lightweight query expansion without LLM"""
    queries = [query]
    # Synonym expansion
    synonyms = {"quy định": "điều lệ", "nghĩa vụ": "trách nhiệm"}
    for word, syn in synonyms.items():
        if word in query:
            queries.append(query.replace(word, syn))
    return queries[:4]  # Limit to 4 variants
```

## 4. Parallel Retrieval Pattern

```python
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Tuple

def parallel_retrieve(
    queries: List[str],
    retriever_fn,
    top_k: int = 10
) -> List[List[Tuple[str, float]]]:
    """Run retrieval in parallel for multiple queries"""
    with ThreadPoolExecutor(max_workers=min(len(queries), 4)) as executor:
        results = list(executor.map(
            lambda q: retriever_fn(q, top_k=top_k),
            queries
        ))
    return results

def fuse_with_rrf(
    all_results: List[List[Tuple[str, float]]],
    k: int = 60,
    top_n: int = 10
) -> List[Tuple[str, float]]:
    """Fuse multiple ranked lists using RRF"""
    doc_scores: Dict[str, float] = {}

    for results in all_results:
        for rank, (doc_id, _) in enumerate(results, 1):
            if doc_id not in doc_scores:
                doc_scores[doc_id] = 0.0
            doc_scores[doc_id] += 1.0 / (k + rank)

    sorted_docs = sorted(doc_scores.items(), key=lambda x: -x[1])
    return sorted_docs[:top_n]
```

## 5. Integration with Existing Hybrid Search

Current system uses FAISS (semantic) + BM25 (keyword). Integration approach:

```python
def rag_fusion_search(
    query: str,
    index, chunks, bm25,
    embedding_model,
    llm=None,
    top_k: int = 10,
    rrf_k: int = 60,
    use_llm_expansion: bool = False
) -> List[Tuple[int, float]]:
    """
    RAG Fusion with RRF for existing hybrid search
    """
    # Step 1: Generate query variations
    if use_llm_expansion and llm:
        queries = generate_query_variations(query, llm, n=3)
    else:
        queries = expand_query_rules(query)

    # Step 2: Parallel retrieval (each query -> hybrid search)
    all_results = []
    for q in queries:
        # Existing hybrid_search returns [(chunk_idx, score), ...]
        results = hybrid_search(q, index, chunks, bm25, embedding_model, top_k)
        all_results.append(results)

    # Step 3: RRF fusion
    return fuse_with_rrf(all_results, k=rrf_k, top_n=top_k)
```

## 6. CPU Optimization Strategies

| Strategy | Implementation | Benefit |
|----------|---------------|---------|
| Batch embeddings | Encode all query variants in one call | 30-50% faster |
| Thread pooling | `ThreadPoolExecutor(max_workers=4)` | Parallel BM25 |
| Result caching | LRU cache on query->results | Repeated queries |
| Limit variants | Max 3-4 query variations | Balance quality/speed |

```python
# Batch embedding optimization
def batch_embed_queries(queries: List[str], model) -> np.ndarray:
    return model.encode(queries, batch_size=len(queries), normalize_embeddings=True)
```

## 7. Python Libraries

No additional libraries needed. Uses existing:
- `concurrent.futures` (stdlib) - parallel execution
- `numpy` - score aggregation
- Existing: `faiss-cpu`, `rank-bm25`, `sentence-transformers`

## 8. Implementation Recommendation

### Phase 1: Rule-based RRF (No LLM overhead)
1. Add `core/rrf_fusion.py` with RRF functions
2. Integrate with existing `hybrid_search()` in `index_and_run.py`
3. Config: `RRF_K=60`, `MAX_QUERY_VARIANTS=3`

### Phase 2: LLM-based Query Expansion (Optional)
1. Add query generation prompt
2. Enable via config flag `USE_LLM_QUERY_EXPANSION=false`
3. Cache generated queries for repeated questions

## Unresolved Questions

1. Optimal k value for Vietnamese legal documents - needs A/B testing
2. Whether LLM query expansion justifies latency cost on CPU
3. Interaction between RRF and existing reranking step

---
**Sources:**
- [RAG Fusion with RRF - Medium](https://medium.com)
- [RRF in Milvus](https://milvus.io)
- [Microsoft Azure Search RRF](https://microsoft.com)
- [Dev.to RAG Fusion Guide](https://dev.to)
