# Brainstorm: Multi-Type RAG Architectures for HVHQ RAG System

**Date:** 2026-01-10
**Project:** HVHQ RAG Assistant - Học viện Hải quân
**Status:** Research Complete

---

## 1. Problem Statement

### Current Implementation Analysis
Dự án HVHQ RAG hiện có các tính năng:
- **Hybrid Search**: FAISS (semantic) + BM25 (keyword) với alpha=0.9
- **BGE Reranker v2**: Cross-encoder reranking
- **Multi-hop Context**: Query decomposition cho câu hỏi phức tạp
- **Role-based Filtering**: Context filtering theo role/rank
- **Lost in the Middle Reordering**: Đặt chunks quan trọng ở đầu/cuối

### Limitations Identified
1. Không có validation chất lượng của retrieved documents
2. Không có self-reflection/correction mechanism
3. Knowledge graph relationships chưa được khai thác
4. Query expansion đơn giản, chưa dùng LLM-generated hypothetical docs
5. Fusion score đơn giản (linear combination)

---

## 2. RAG Types Research Summary

### 2.1 RAG Types Evaluated

| Type | Description | Complexity | CPU-Friendly |
|------|-------------|------------|--------------|
| **Simple RAG** | Basic retrieve-then-generate | Low | ✅ |
| **Hybrid RAG** | FAISS + BM25 *(current)* | Medium | ✅ |
| **HyDE** | Hypothetical Document Embedding | Medium | ⚠️ |
| **RAG Fusion** | Multiple queries + RRF | Medium | ✅ |
| **Corrective RAG (CRAG)** | Self-reflective retrieval evaluation | Medium-High | ⚠️ |
| **Self-RAG** | LLM-driven adaptive retrieval | High | ❌ |
| **Agentic RAG** | Multi-agent retrieval | High | ❌ |
| **Graph RAG** | Knowledge graph-based | High | ⚠️ |
| **Modular RAG** | Composable pipeline | Medium | ✅ |
| **Adaptive RAG** | Dynamic retrieval at generation time | High | ⚠️ |

### 2.2 Detailed Analysis per Type

#### A. HyDE (Hypothetical Document Embedding)
**Concept**: Generate hypothetical answer → embed → retrieve similar real docs

**Pros:**
- Better semantic matching cho vague queries
- Zero-shot retrieval improvement
- Captures query intent

**Cons:**
- Extra LLM call per query (+latency)
- CPU inference expensive cho GGUF models
- Hypothetical doc quality depends on LLM

**Applicability to HVHQ:** ⭐⭐⭐ (3/5)
- Hữu ích cho legal document queries
- Latency concern trên CPU-only

---

#### B. RAG Fusion (Reciprocal Rank Fusion)
**Concept**: Generate multiple query variants → parallel retrieve → RRF merge

**Pros:**
- Overcomes ambiguous queries
- Diverse document coverage
- Simple to implement

**Cons:**
- N queries = N× retrieval time
- Query generation requires LLM

**Applicability to HVHQ:** ⭐⭐⭐⭐ (4/5)
- **Highly recommended**
- Current multi-hop đã decompose queries
- RRF scoring easy to add

---

#### C. Corrective RAG (CRAG)
**Concept**: Evaluate retrieved docs → correct if irrelevant → web search fallback

**Pros:**
- Reduces hallucinations
- Quality assurance before generation
- Adaptive fallback

**Cons:**
- Extra LLM evaluation call
- Web search not applicable (offline system)
- Complex workflow

**Applicability to HVHQ:** ⭐⭐⭐ (3/5)
- Evaluation component useful
- Remove web search fallback
- Implement local KB expansion fallback

---

#### D. Self-RAG
**Concept**: LLM generates reflection tokens for self-critique

**Pros:**
- Autonomous retrieval decisions
- Self-correction mechanism
- Fine-grained control

**Cons:**
- Requires fine-tuned LLM
- High computational cost
- Not compatible with off-the-shelf GGUF

**Applicability to HVHQ:** ⭐ (1/5)
- Not practical for CPU-only
- Requires special model training

---

#### E. Graph RAG
**Concept**: Knowledge graph as retrieval layer → explicit entity relationships

**Pros:**
- Multi-hop reasoning over relationships
- Explainable retrieval paths
- Entity disambiguation

**Cons:**
- Requires KG construction
- LLM entity extraction expensive
- Graph DB infrastructure (Neo4j)

**Applicability to HVHQ:** ⭐⭐⭐ (3/5)
- Legal documents có structured entities
- Có thể build lightweight graph từ article/điều khoản relationships
- Consider: in-memory NetworkX thay vì Neo4j

---

#### F. Agentic RAG
**Concept**: Multi-agent collaboration for retrieval

**Pros:**
- Specialized agents per task
- Complex reasoning workflows
- Autonomous problem-solving

**Cons:**
- Very high complexity
- Multiple LLM calls
- Not suitable for latency-sensitive apps

**Applicability to HVHQ:** ⭐ (1/5)
- Overkill cho use case hiện tại
- CPU latency prohibitive

---

#### G. Modular RAG
**Concept**: Composable, linear pipeline architecture

**Pros:**
- Flexible component swapping
- Easy A/B testing
- Clear separation of concerns

**Cons:**
- Requires refactoring
- More code to maintain

**Applicability to HVHQ:** ⭐⭐⭐⭐⭐ (5/5)
- **Perfect fit**
- Current code already somewhat modular
- Enables incremental improvements

---

## 3. Recommended RAG Enhancements

### Priority 1: RAG Fusion với RRF (Low Effort, High Impact)
```
Current:  query → hybrid_search → rerank → generate
Enhanced: query → [expand_queries] → [parallel_hybrid_search] → RRF_merge → rerank → generate
```

**Implementation Steps:**
1. LLM generate 2-3 query variants
2. Parallel retrieve với each variant
3. Apply Reciprocal Rank Fusion: `score(d) = Σ 1/(k + rank_i(d))`
4. Merge top-N unique docs
5. Continue with existing reranker

**Estimate:** ~100 LoC changes

---

### Priority 2: Lightweight CRAG Evaluation (Medium Effort)
```
After retrieval: evaluate_relevance(query, docs) → filter low-score → expand if needed
```

**Implementation Steps:**
1. Use LLM to score relevance (0-1) per doc
2. Filter docs below threshold (e.g., 0.3)
3. If too few docs remain, expand search to related KB
4. Log evaluation metrics for debugging

**Estimate:** ~150 LoC changes

---

### Priority 3: Legal Document Graph (High Effort, High Value)
```
Build graph: Articles → references → Điều khoản relationships
Query: entity_extraction → graph_traversal → combine with vector search
```

**Implementation Steps:**
1. Parse legal docs for article references (Điều X, Khoản Y)
2. Build in-memory graph (NetworkX)
3. Entity extraction from query
4. Graph neighborhood retrieval
5. Merge with FAISS results

**Estimate:** ~500 LoC, new module

---

### Priority 4: HyDE for Complex Queries (Medium Effort)
```
If query_complexity > threshold:
    hypothetical_doc = LLM(query)
    hyde_embedding = embed(hypothetical_doc)
    retrieve with hyde_embedding
```

**Implementation Steps:**
1. Query complexity detection (length, multi-part)
2. Generate hypothetical answer document
3. Embed and retrieve
4. Merge with standard retrieval

**Estimate:** ~120 LoC changes

---

## 4. Architecture Recommendation

### Proposed Modular RAG Pipeline

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER QUERY                                │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  MODULE 1: Query Processing                                      │
│  ├── Query expansion (current)                                   │
│  ├── Query variants generation (RAG Fusion) ← NEW                │
│  └── HyDE hypothetical doc (optional) ← NEW                      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  MODULE 2: Multi-Source Retrieval                                │
│  ├── FAISS semantic search (current)                             │
│  ├── BM25 keyword search (current)                               │
│  ├── Graph traversal (optional) ← NEW                            │
│  └── RRF score fusion ← NEW                                      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  MODULE 3: Quality Assurance                                     │
│  ├── Relevance evaluation (CRAG-lite) ← NEW                      │
│  ├── Role/Rank filtering (current)                               │
│  └── Lost-in-Middle reordering (current)                         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  MODULE 4: Generation                                            │
│  ├── Context formatting (current)                                │
│  ├── LLM generation (current)                                    │
│  └── Citation validation (current)                               │
└─────────────────────────────────────────────────────────────────┘
```

---

## 5. Implementation Roadmap

### Phase 1: Quick Wins (1-2 weeks equivalent work)
- [ ] Implement RAG Fusion với query variants
- [ ] Add RRF scoring function
- [ ] Update hybrid_search to support multiple queries

### Phase 2: Quality Layer (2-3 weeks equivalent work)
- [ ] Implement lightweight CRAG evaluation
- [ ] Add relevance threshold filtering
- [ ] Implement KB fallback expansion

### Phase 3: Advanced Features (4-6 weeks equivalent work)
- [ ] Build legal document relationship graph
- [ ] Implement entity extraction for Vietnamese legal terms
- [ ] Graph-augmented retrieval
- [ ] Optional HyDE for complex queries

---

## 6. Trade-offs & Risks

### Performance Considerations
| Enhancement | Latency Impact | Memory Impact |
|-------------|----------------|---------------|
| RAG Fusion (3 queries) | +200-400ms | Minimal |
| CRAG Evaluation | +300-500ms | Minimal |
| Graph RAG | +100-200ms | +50-100MB |
| HyDE | +500-1000ms | Minimal |

### Risks
1. **CPU Latency**: Each LLM call adds 500ms+ on CPU
2. **Complexity Creep**: More modules = more bugs
3. **Diminishing Returns**: Simple improvements may suffice

### Mitigation
- Feature flags for each enhancement
- A/B testing framework
- Incremental rollout

---

## 7. Success Metrics

| Metric | Current | Target |
|--------|---------|--------|
| Answer relevance (human eval) | ~75% | 85%+ |
| Retrieval precision@5 | ~70% | 80%+ |
| Hallucination rate | ~15% | <5% |
| Average latency | ~2s | <4s |

---

## 8. Conclusion & Recommendation

### Recommended Approach
1. **Start with RAG Fusion**: Highest ROI, lowest risk
2. **Add CRAG-lite evaluation**: Quality assurance layer
3. **Consider Graph RAG later**: For legal document relationships

### NOT Recommended
- Self-RAG: Requires custom model training
- Agentic RAG: Too complex for CPU-only environment
- Full HyDE: Latency concerns on CPU

### Next Steps
- [ ] Decide on Phase 1 implementation
- [ ] Create detailed implementation plan
- [ ] Set up A/B testing infrastructure

---

## References

### Research Sources
- [RAG Types Survey 2025](https://humanloop.com)
- [Advanced RAG Architectures](https://keywordsai.co)
- [Graph RAG Implementation](https://neo4j.com)
- [Corrective RAG](https://towardsai.net)
- [HyDE Technique](https://machinelearningplus.com)
- [RAG Fusion with RRF](https://medium.com)
- [Agentic RAG Systems](https://softude.com)

---

## Unresolved Questions

1. **Query variant generation**: Use LLM hoặc rule-based?
2. **CRAG threshold tuning**: How to determine optimal relevance cutoff?
3. **Graph RAG scope**: Build graph for all KBs or selected ones?
4. **Latency budget**: What is acceptable max latency?
5. **A/B testing**: How to measure improvement objectively?
