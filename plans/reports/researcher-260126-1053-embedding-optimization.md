# Embedding & Retrieval Optimization Research Report

**Date:** 2026-01-26 | **Author:** Researcher Agent

---

## Executive Summary

Nghien cuu 7 ky thuat toi uu embedding/retrieval cho Vietnamese RAG system hien tai (vietnamese-bi-encoder + FAISS + BM25). Ket qua: **BGE-M3** va **Contextual Embeddings** la uu tien cao nhat cho CPU environment, **HyDE** va **Query Expansion** de tich hop nhat.

---

## Current System Analysis

| Component | Current | Notes |
|-----------|---------|-------|
| Embedding | vietnamese-bi-encoder | SentenceTransformer, ~500MB |
| Vector Search | FAISS | CPU-optimized |
| Keyword Search | BM25Okapi | rank_bm25 library |
| Hybrid Alpha | 0.75 | Blending weight |
| Reranker | BGE-reranker-v2-m3 | Cross-encoder |

---

## Technique Comparison Matrix

| Technique | Accuracy Gain | CPU Cost | Vietnamese Support | Integration Difficulty | Priority |
|-----------|---------------|----------|-------------------|----------------------|----------|
| BGE-M3 | +15-25% | Medium | Excellent (native) | Low | **HIGH** |
| Contextual Embeddings | +49% retrieval | High (LLM call) | Good | Medium | **HIGH** |
| HyDE | +10-20% | High (LLM call) | Good | Low | **MEDIUM** |
| Query Expansion | +5-15% | Low-Medium | Good | Low | **MEDIUM** |
| ColBERT | +10-15% | High | Limited | High | LOW |
| Matryoshka | Memory savings | Low | Depends on model | Medium | LOW |
| ColPali | +20-30% (visual) | Very High | Limited | Very High | NOT RECOMMENDED |

---

## 1. BGE-M3 (Multi-lingual, Multi-task, Multi-grained)

### Overview
- Released Feb 2024 by BAAI
- Supports 100+ languages including Vietnamese
- 8192 token max length
- Three retrieval modes: dense, sparse, multi-vector

### Vietnamese Support
- Native multilingual training includes Vietnamese
- Fine-tuned version exists: `Vietnamese_Embedding` (300k triplets)
- Output dim: 1024 (vs current 768)

### CPU Performance
```
Model Size: ~2GB
Inference: ~50-100ms/query (CPU)
Memory: 4-6GB RAM
```

### Integration with FAISS
```python
# Direct replacement for vietnamese-bi-encoder
from FlagEmbedding import BGEM3FlagModel

model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=False)  # CPU mode
embeddings = model.encode(texts)['dense_vecs']

# Use with existing FAISS index (requires rebuild)
faiss_index.add(embeddings)
```

### Recommendation
**ADOPT** - Drop-in replacement, native Vietnamese, multi-granularity bonus.

---

## 2. Contextual Embeddings (Anthropic Method)

### Overview
- Introduced Sep 2024 by Anthropic
- Prepend document context to each chunk before embedding
- Reduces top-20 retrieval failure by 49%
- Combined with Contextual BM25: 67% improvement

### How It Works
```
Original chunk: "Dieu 5: Quy dinh ve..."
Contextualized: "Van ban: Luat Giao duc 2019. Chuong 2: To chuc.
                 Dieu 5: Quy dinh ve..."
```

### CPU Performance
- Requires LLM call for context generation (one-time at indexing)
- Embedding cost same as before
- Indexing time: 2-5x longer

### Integration
```python
def contextualize_chunk(chunk, doc_metadata):
    context = f"Van ban: {doc_metadata['title']}. "
    context += f"Chuong: {doc_metadata.get('chapter', 'N/A')}. "
    return context + chunk

# During indexing
contextualized = contextualize_chunk(chunk, metadata)
embedding = embed_model.encode(contextualized)
```

### Recommendation
**ADOPT** - High impact, compatible with current FAISS setup.

---

## 3. HyDE (Hypothetical Document Embeddings)

### Overview
- Use LLM to generate hypothetical answer
- Embed the hypothetical document instead of query
- Better intent capture for vague queries

### Flow
```
Query: "Quy dinh ve tuoi nghi huu?"
    |
    v
LLM generates: "Theo Luat Lao dong, tuoi nghi huu la 60
               voi nam va 55 voi nu..."
    |
    v
Embed hypothetical -> Search FAISS -> Return real docs
```

### CPU Performance
- +200-500ms latency (LLM generation)
- Can use smaller LLM (Qwen2.5-1.5B) for speed

### Integration
```python
def hyde_transform(query, llm):
    prompt = f"Hay viet mot doan van ngan tra loi: {query}"
    hypothetical = llm.generate(prompt, max_tokens=150)
    return hypothetical

# In search pipeline
hyde_doc = hyde_transform(query, llm)
query_embedding = embed_model.encode(hyde_doc)
results = faiss_index.search(query_embedding, k=10)
```

### Recommendation
**ADOPT (Optional)** - Good for complex queries, add as toggle feature.

---

## 4. Query Expansion/Rewriting

### Overview
- LLM rewrites query for better retrieval
- Generate multiple query variants
- Already partially implemented (RRF Fusion in v2.3)

### Techniques
1. **Synonym expansion**: "nghi huu" -> "ve huu, thoi viec"
2. **Query decomposition**: Split complex into sub-queries
3. **Keyword extraction**: Focus on key terms

### CPU Performance
- Low overhead with SLM
- Microsoft's approach: fine-tuned SLM for ~10 variants

### Integration
```python
# Already have RRF Fusion - enhance it
def expand_query_llm(query, llm):
    prompt = f"""Viet lai cau hoi sau theo 3 cach khac nhau:
    Cau hoi: {query}
    """
    variants = llm.generate(prompt).split('\n')
    return [query] + variants[:3]
```

### Recommendation
**ENHANCE** - Build on existing RRF Fusion, add LLM-based expansion.

---

## 5. ColBERT (Late Interaction)

### Overview
- Token-level embeddings with MaxSim scoring
- Higher accuracy than bi-encoder
- ColBERTv2: residual compression for storage

### CPU Performance
```
Indexing: 10-50x slower than bi-encoder
Search: 2-5x slower
Storage: 10-20x larger (before compression)
```

### Vietnamese Support
- No native Vietnamese model
- Jina-ColBERT-v2: multilingual but Vietnamese not optimized
- Would require fine-tuning

### Integration Challenges
- FAISS not designed for multi-vector
- Need specialized index (PLAID, RAGatouille)
- Complete architecture change

### Recommendation
**DEFER** - High effort, no Vietnamese model, CPU-heavy.

---

## 6. Matryoshka Embeddings

### Overview
- Nested embeddings: 768 contains 512 contains 256...
- Truncate to smaller dims for faster search
- Nomic Embed v1.5: 768 -> 64 dims

### CPU Performance
- Search speedup: 2-4x with smaller dims
- Memory reduction: 4-12x
- Slight accuracy drop (5-10%)

### Vietnamese Support
- No Vietnamese Matryoshka model exists
- Would require training from scratch

### Integration
```python
# If model supports Matryoshka
full_embedding = model.encode(text)  # 768 dims
truncated = full_embedding[:256]     # Use first 256 dims

# Rebuild FAISS with smaller dims
index = faiss.IndexFlatIP(256)
```

### Recommendation
**DEFER** - No Vietnamese model, training required.

---

## 7. ColPali (Vision-Language)

### Overview
- Embed document pages as images
- Captures visual layout, tables, figures
- Based on PaliGemma VLM

### CPU Performance
```
Extremely slow on CPU (VLM inference)
Memory: 8-16GB minimum
Not practical for CPU-only
```

### Recommendation
**NOT RECOMMENDED** - GPU required, overkill for text documents.

---

## Implementation Roadmap

### Phase 1: Quick Wins (1-2 weeks)
1. **HyDE Toggle** - Add optional HyDE transformation
2. **Query Expansion LLM** - Enhance RRF Fusion with LLM variants

### Phase 2: Model Upgrade (2-4 weeks)
1. **BGE-M3 Migration**
   - Replace vietnamese-bi-encoder
   - Rebuild all indices
   - Benchmark accuracy/speed

### Phase 3: Contextual Embeddings (3-4 weeks)
1. **Indexing Pipeline Update**
   - Add context prepending
   - Regenerate embeddings
   - Update BM25 with contextual text

---

## Code Integration Examples

### HyDE Integration (routes/ask.py)
```python
# Add to search pipeline
if config.USE_HYDE:
    hyde_doc = generate_hypothetical(query, llm)
    query_embedding = embed_model.encode(hyde_doc)
else:
    query_embedding = embed_model.encode(query)
```

### BGE-M3 Integration (core/model_loader.py)
```python
def load_embedding_model(model_path):
    if "bge-m3" in model_path.lower():
        from FlagEmbedding import BGEM3FlagModel
        return BGEM3FlagModel(model_path, use_fp16=False)
    else:
        return SentenceTransformer(model_path)
```

### Contextual Embeddings (core/chunking.py)
```python
def create_contextual_chunk(chunk, doc_info):
    context = f"[Doc: {doc_info['filename']}]"
    if doc_info.get('chapter'):
        context += f" [Chuong: {doc_info['chapter']}]"
    if doc_info.get('article'):
        context += f" [Dieu: {doc_info['article']}]"
    return f"{context}\n{chunk}"
```

---

## Benchmarking Plan

| Metric | Current Baseline | Target |
|--------|-----------------|--------|
| Retrieval Recall@5 | TBD | +20% |
| Retrieval MRR | TBD | +15% |
| Query Latency | ~500ms | <800ms |
| Index Size | ~X MB | <2X MB |

### Test Queries
1. Legal: "Dieu khoan ve boi thuong hop dong"
2. Technical: "Cau truc du lieu trong Python"
3. Vague: "Quy dinh moi nhat"
4. Multi-hop: "So sanh luat 2019 va 2023"

---

## Risk Assessment

| Risk | Mitigation |
|------|------------|
| BGE-M3 slower than current | Benchmark before full migration |
| HyDE adds latency | Make optional, cache results |
| Contextual requires re-index | Plan migration window |
| Model size increase | Monitor RAM usage |

---

## Unresolved Questions

1. **Vietnamese BGE-M3 fine-tuned model** - Use base BGE-M3 or fine-tuned `Vietnamese_Embedding`?
2. **HyDE prompt optimization** - What prompt template works best for Vietnamese legal docs?
3. **Contextual chunk format** - How much context is optimal (title only vs full hierarchy)?
4. **Hybrid alpha re-tuning** - Does BGE-M3 require different alpha than vietnamese-bi-encoder?

---

## Sources

- [IBM - ColBERT RAG](https://ibm.com)
- [Weaviate - Late Interaction](https://weaviate.io)
- [LanceDB - ColBERT](https://lancedb.com)
- [arXiv - Matryoshka Embeddings](https://arxiv.org)
- [Nomic Embed v1.5](https://simonwillison.net)
- [Zilliz - HyDE](https://zilliz.com)
- [Anthropic - Contextual Retrieval](https://anthropic.com)
- [arXiv - BGE-M3](https://arxiv.org)
- [HuggingFace - Vietnamese Embedding](https://huggingface.co)
- [Microsoft - Query Rewriting](https://microsoft.com)
- [arXiv - ColPali](https://arxiv.org)
