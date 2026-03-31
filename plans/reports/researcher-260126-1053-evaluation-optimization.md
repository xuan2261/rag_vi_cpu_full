# RAG Evaluation Frameworks & Optimization Research (2024-2025)

**Date:** 2026-01-26
**Researcher:** Antigravity Agent
**Project:** HVHQ RAG Assistant v2.5
**Current System:** CRAG-lite evaluation, basic confidence scoring, Prometheus metrics

---

## Executive Summary

Nghiên cứu này phân tích các framework đánh giá RAG hàng đầu (RAGAS, TruLens, DeepEval, Arize Phoenix, LangSmith) và kỹ thuật tối ưu hóa (DSPy, context optimization). Khuyến nghị: tích hợp **DeepEval** cho unit testing CI/CD, **RAGAS metrics** cho offline evaluation, và **DSPy** cho prompt optimization. Vietnamese-specific challenges cần custom evaluation pipelines.

---

## 1. Evaluation Frameworks Comparison

### 1.1 RAGAS (Retrieval-Augmented Generation Assessment)

**Overview:** Framework đánh giá định lượng RAG, sử dụng LLM cho "reference-free" evaluation.

**Core Metrics:**
| Metric | Description | Use Case |
|--------|-------------|----------|
| **Faithfulness** | Độ chính xác thực tế của answer so với context | Phát hiện hallucination |
| **Context Relevancy** | Signal-to-noise ratio của retrieved context | Đánh giá retrieval quality |
| **Context Recall** | Đã retrieve đủ thông tin cần thiết chưa | Cần ground truth labels |
| **Answer Relevancy** | Answer có trả lời đúng câu hỏi không | End-to-end quality |

**Pros:**
- Reference-free (không cần ground truth cho nhiều metrics)
- Tập trung vào RAG-specific aspects (không như BLEU/ROUGE)
- Open-source, dễ tích hợp

**Cons:**
- Phụ thuộc LLM evaluator (cost + latency)
- Context Recall cần human annotation
- Thiếu explainability trong một số trường hợp

**Integration Effort:** Medium - cần setup LLM evaluator

---

### 1.2 TruLens

**Overview:** Open-source framework cho LLM app evaluation và tracking, tập trung production monitoring.

**Key Features:**
- **Feedback Functions:** Context Relevance, Groundedness, Answer Relevance, Comprehensiveness, Toxicity detection
- **Systematic Tracking:** Track experiments (prompts, models, retrievers)
- **OpenTelemetry Support:** Interoperable tracing
- **Modular Architecture (v1, Aug 2024):** `trulens-core`, `trulens-dashboard`, `trulens-apps-*`

**Packages Structure:**
```
trulens-core          # Core evaluation
trulens-dashboard     # Web UI
trulens-apps-langchain # LangChain integration
trulens-feedback      # Feedback functions
trulens-providers-*   # LLM provider integrations
```

**Pros:**
- Production-ready monitoring
- Leaderboard so sánh các versions
- Tích hợp tốt với LangChain/LlamaIndex

**Cons:**
- Heavier setup than RAGAS
- Dashboard requires persistent storage
- Learning curve cho modular architecture mới

**Integration Effort:** Medium-High - cần dashboard setup

---

### 1.3 DeepEval

**Overview:** Open-source LLM unit testing framework, tương tự Pytest nhưng cho LLMs.

**Key Features:**
- **Pytest Integration:** CI/CD friendly, `pytest tests/` workflow
- **RAG Metrics:** Answer Relevancy, Faithfulness, Contextual Recall/Precision/Relevancy
- **G-Eval & Custom Metrics:** Flexible evaluation criteria
- **Explainability:** Debug verbose cho failed tests
- **Confident AI Platform:** Cloud regression testing, red teaming

**Comparison vs RAGAS:**
| Aspect | DeepEval | RAGAS |
|--------|----------|-------|
| Focus | Production CI/CD | Lightweight experimentation |
| Testing | Unit test framework | Metric library |
| Platform | Confident AI cloud | Standalone |
| Debugging | Verbose explanations | Limited |

**Pros:**
- Native CI/CD integration
- Comprehensive ecosystem
- Better explainability than RAGAS

**Cons:**
- Cloud platform lock-in risk (Confident AI)
- Heavier than pure RAGAS

**Integration Effort:** Low-Medium - Pytest-based

---

### 1.4 Arize Phoenix

**Overview:** Open-source AI observability platform, focus on tracing và inference analysis.

**Key Features:**
- **OpenTelemetry Tracing:** Inputs, outputs, timings, metadata
- **Embedding Analysis:** Dimensionality reduction, clustering, drift detection
- **RAGAS Integration:** Benchmark với RAGAS metrics
- **LangChain/LlamaIndex Support:** Out-of-box instrumentation

**Use Cases:**
- Debug latency issues
- Identify token usage patterns
- Visualize embedding clusters
- Detect performance degradation

**Pros:**
- Excellent observability
- Visual debugging
- Vendor-agnostic

**Cons:**
- More observability than evaluation
- Overhead cho tracing
- Cần separate evaluation framework

**Integration Effort:** Medium - OpenTelemetry setup

---

### 1.5 LangSmith

**Overview:** LangChain's DevOps platform cho LLM apps, production-grade.

**Key Features:**
- **Complete Tracing:** Prompts, outputs, retriever steps, errors
- **Dashboard UI:** Visualize execution traces
- **RAG-Specific Metrics:** Retrieval quality, groundedness
- **Team Collaboration:** Prompt iteration workflow
- **Pre/Post-Ship Evaluation:** Expert feedback loop

**Pros:**
- Tight LangChain ecosystem integration
- Production-ready
- Team collaboration features

**Cons:**
- LangChain lock-in
- Commercial pricing tiers
- Requires external service

**Integration Effort:** Low (nếu đã dùng LangChain) / High (otherwise)

---

## 2. Framework Recommendation Matrix

### For HVHQ RAG Assistant v2.5:

| Requirement | Recommended | Reason |
|-------------|-------------|--------|
| **CI/CD Unit Tests** | DeepEval | Pytest integration, explainability |
| **Offline Batch Eval** | RAGAS | Lightweight, comprehensive metrics |
| **Production Monitoring** | Arize Phoenix | OpenTelemetry, tracing |
| **LangChain Adapter** | LangSmith | Native integration (đã có adapter) |

### Integration Priority:
1. **Phase 1:** DeepEval cho test suite (extends existing 260 tests)
2. **Phase 2:** RAGAS metrics cho offline evaluation
3. **Phase 3:** Phoenix tracing (optional, nếu cần observability)

---

## 3. Retrieval Metrics (Custom Implementation)

### Core Metrics:

| Metric | Formula | Description |
|--------|---------|-------------|
| **Hit Rate** | `hits / total_queries` | % queries có relevant doc trong top-k |
| **MRR** | `mean(1/rank_of_first_relevant)` | Vị trí trung bình của kết quả đúng đầu tiên |
| **NDCG@k** | Normalized DCG | Chất lượng ranking có graded relevance |
| **Precision@k** | `relevant_in_k / k` | Tỷ lệ relevant trong top-k |
| **Recall@k** | `relevant_in_k / total_relevant` | Coverage của relevant docs |

### Implementation cho HVHQ:

```python
# core/evaluation/retrieval_metrics.py
class RetrievalMetrics:
    def hit_rate(self, retrieved: List[str], relevant: Set[str], k: int = 5) -> float:
        return 1.0 if any(doc in relevant for doc in retrieved[:k]) else 0.0

    def mrr(self, retrieved: List[str], relevant: Set[str]) -> float:
        for i, doc in enumerate(retrieved):
            if doc in relevant:
                return 1.0 / (i + 1)
        return 0.0

    def ndcg_at_k(self, retrieved: List[str], relevance_scores: Dict[str, float], k: int) -> float:
        # DCG / IDCG implementation
        ...
```

---

## 4. Optimization Research

### 4.1 DSPy Prompt Optimization

**Overview:** Framework lập trình (không chỉ prompting) cho LLMs, tự động tối ưu prompts.

**Key Concepts:**
- **Modules:** Tương tự `nn.Module` của PyTorch
- **Optimizers:** BootstrapFewShot, GEPA (Genetic-Pareto)
- **Automatic Few-Shot:** Tự động chọn examples
- **Evaluation-Driven:** Optimize dựa trên metrics

**DSPy cho RAG:**
```python
import dspy

class RAGModule(dspy.Module):
    def __init__(self, retriever, k=3):
        self.retriever = retriever
        self.generate = dspy.ChainOfThought("context, question -> answer")

    def forward(self, question):
        context = self.retriever(question, k=3)
        return self.generate(context=context, question=question)

# Optimize
optimizer = dspy.BootstrapFewShot(metric=answer_relevancy)
optimized_rag = optimizer.compile(RAGModule(), trainset=train_data)
```

**Application cho HVHQ:**
- Tối ưu `prompts/templates.yaml` tự động
- Bootstrap few-shot examples cho Vietnamese
- GEPA optimizer cho multi-objective (accuracy + latency)

**Integration Effort:** High - requires restructuring prompt system

---

### 4.2 Context Length Optimization

**Research Findings (2024):**

| Chunk Size | Latency | Accuracy | Use Case |
|------------|---------|----------|----------|
| 300-400 tokens | Low | Medium | Real-time chat |
| 512 tokens | Medium | Good | **Balanced (recommended)** |
| 1000+ tokens | High | Variable | Complex documents |

**Key Insights:**
- Larger context ≠ better performance
- Optimal context window utilization: ~60-70%
- Too small chunks: lose context
- Too large chunks: dilute semantics, increase cost

**Current HVHQ Settings:**
```env
CTX_LEN=16384
MAX_TOKENS=2048
```

**Recommendations:**
1. Keep chunk size ~500-600 tokens (semantic coherence)
2. Limit retrieved context to ~4000-6000 tokens
3. Add document metadata (title, section) per chunk
4. Implement dynamic chunking based on query type

---

### 4.3 Retrieval Threshold Tuning

**Current System:** Hybrid search (FAISS + BM25), BGE Reranker

**Optimization Points:**
| Parameter | Current | Recommended | Impact |
|-----------|---------|-------------|--------|
| Rerank threshold | ? | 0.3-0.5 | Filter low-quality |
| Top-k retrieve | ? | 10-20 | Coverage vs noise |
| Top-n after rerank | ? | 3-5 | Context quality |
| BM25 weight | ? | 0.3-0.4 | Keyword matching |

**Tuning Strategy:**
1. Create evaluation dataset (50-100 Q&A pairs)
2. Grid search: rerank_threshold × top_k × bm25_weight
3. Optimize for MRR + Latency tradeoff
4. A/B test in production

---

### 4.4 Latency Optimization

**Current Bottlenecks (estimated):**
1. LLM generation: 60-70%
2. Embedding computation: 10-15%
3. FAISS search: 5-10%
4. Reranking: 10-15%

**Optimization Techniques:**

| Technique | Impact | Effort |
|-----------|--------|--------|
| **Streaming response** | UX improvement | Already implemented ✓ |
| **KV cache** | -30-50% generation time | Medium |
| **Batch embedding** | -20% for multi-query | Low |
| **Quantized reranker** | -30% rerank time | Medium |
| **Async retrieval** | -10-20% total | Low (đã có async_utils) |

---

## 5. Vietnamese-Specific Evaluation Challenges

### 5.1 Key Challenges

1. **Limited Vietnamese LLM Benchmarks:** Thiếu systematic benchmark datasets
2. **Tokenization Issues:** Vietnamese word segmentation affects metrics
3. **Semantic Similarity:** Vietnamese embeddings quality varies
4. **Ground Truth Annotation:** Expensive, requires domain experts
5. **Metric Calibration:** Standard metrics may not transfer directly

### 5.2 Proposed Solutions

| Challenge | Solution |
|-----------|----------|
| Benchmark gap | Create HVHQ-specific eval dataset (100+ Q&A) |
| Tokenization | Use VnCoreNLP/Underthesea for preprocessing |
| Embedding quality | Evaluate bge-m3 vs vietnamese-bi-encoder |
| Annotation cost | Semi-automated annotation with LLM + human review |
| Metric calibration | Custom F1 with Vietnamese normalization |

### 5.3 Vietnamese Evaluation Pipeline

```python
# core/evaluation/vietnamese_metrics.py
class VietnameseRAGEvaluator:
    def __init__(self):
        self.segmenter = VnCoreNLP()  # or underthesea
        self.normalizer = VietnameseNormalizer()

    def normalize(self, text: str) -> str:
        # Lowercase, diacritics normalization, whitespace cleanup
        return self.normalizer.normalize(text)

    def semantic_similarity(self, pred: str, ref: str) -> float:
        # Use vietnamese-bi-encoder or bge-m3
        ...

    def faithfulness_vi(self, answer: str, context: str) -> float:
        # Extract claims, verify against context
        # Consider Vietnamese-specific patterns
        ...
```

---

## 6. Offline vs Online Evaluation

### 6.1 Offline Evaluation

**Purpose:** Development, CI/CD, regression testing

| Type | Metrics | Dataset | Frequency |
|------|---------|---------|-----------|
| Unit tests | DeepEval assertions | 50-100 test cases | Every commit |
| Batch eval | RAGAS full suite | 200+ Q&A pairs | Weekly |
| Retrieval eval | MRR, NDCG, Hit Rate | Annotated relevance | Per KB update |

### 6.2 Online Evaluation

**Purpose:** Production monitoring, user feedback

| Type | Metrics | Source | Frequency |
|------|---------|--------|-----------|
| User feedback | Thumbs up/down | UI button | Real-time |
| Response quality | Confidence scores | Model output | Per request |
| Latency | p50, p95, p99 | Prometheus | Continuous |
| Error rate | Failed responses | Logging | Continuous |

### 6.3 Evaluation Pipeline Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Evaluation System                     │
├────────────────────┬────────────────────────────────────┤
│   OFFLINE          │   ONLINE                           │
├────────────────────┼────────────────────────────────────┤
│ DeepEval Tests     │ Prometheus Metrics                 │
│ ├─ CI/CD pytest    │ ├─ query_latency_seconds           │
│ └─ Assertions      │ ├─ retrieval_hit_rate              │
│                    │ └─ llm_generation_time             │
│ RAGAS Batch Eval   │                                    │
│ ├─ Faithfulness    │ User Feedback                      │
│ ├─ Relevancy       │ ├─ satisfaction_score              │
│ └─ Context Quality │ └─ explicit_ratings                │
│                    │                                    │
│ Custom Retrieval   │ Analytics Dashboard                │
│ ├─ MRR             │ ├─ Popular queries                 │
│ ├─ NDCG@k          │ ├─ Topic distribution              │
│ └─ Hit Rate        │ └─ Error patterns                  │
└────────────────────┴────────────────────────────────────┘
```

---

## 7. Benchmarking Methodology

### 7.1 Dataset Creation

**Structure:**
```yaml
# eval_dataset.yaml
questions:
  - id: q001
    question: "Điều kiện tuyển sinh vào Học viện Hải quân?"
    ground_truth: "Theo Điều 5 Quy chế tuyển sinh..."
    relevant_docs: ["doc_001", "doc_015"]
    category: "admission"
    difficulty: "easy"
```

**Categories for HVHQ:**
- Admission (tuyển sinh)
- Training (đào tạo)
- Regulations (quy định)
- Technical (kỹ thuật)
- General (tổng hợp)

### 7.2 Evaluation Protocol

```python
# scripts/run_evaluation.py
def run_full_evaluation():
    # 1. Load dataset
    dataset = load_eval_dataset("eval_dataset.yaml")

    # 2. Run retrieval evaluation
    retrieval_metrics = evaluate_retrieval(dataset)

    # 3. Run generation evaluation (RAGAS)
    generation_metrics = evaluate_generation(dataset)

    # 4. Run end-to-end evaluation
    e2e_metrics = evaluate_end_to_end(dataset)

    # 5. Generate report
    generate_report({
        "retrieval": retrieval_metrics,
        "generation": generation_metrics,
        "e2e": e2e_metrics,
        "timestamp": datetime.now()
    })
```

### 7.3 Success Criteria

| Metric | Target | Current (estimated) |
|--------|--------|---------------------|
| Hit Rate@5 | ≥ 0.85 | ? |
| MRR | ≥ 0.70 | ? |
| NDCG@5 | ≥ 0.75 | ? |
| Faithfulness | ≥ 0.80 | ? |
| Answer Relevancy | ≥ 0.85 | ? |
| p95 Latency | ≤ 5s | ? |

---

## 8. Implementation Roadmap

### Phase 1: Foundation (Week 1-2)
- [ ] Create evaluation dataset (50 Q&A pairs)
- [ ] Integrate DeepEval với existing test suite
- [ ] Implement basic retrieval metrics (MRR, Hit Rate)

### Phase 2: Comprehensive Eval (Week 3-4)
- [ ] Add RAGAS metrics (Faithfulness, Relevancy)
- [ ] Vietnamese-specific normalization
- [ ] Evaluation reporting script

### Phase 3: Optimization (Week 5-6)
- [ ] Threshold tuning experiments
- [ ] Context length optimization
- [ ] Latency benchmarking

### Phase 4: Production Integration (Week 7-8)
- [ ] Online metrics in Prometheus
- [ ] User feedback collection
- [ ] A/B testing framework

---

## 9. Unresolved Questions

1. **Ground Truth Creation:** Ai sẽ annotate? Expert domain hay crowdsource?
2. **LLM Evaluator Cost:** Dùng local LLM hay API cho RAGAS metrics?
3. **DSPy Integration:** Có cần restructure prompt system hay adapter?
4. **Vietnamese Benchmark:** Có existing Vietnamese QA benchmark phù hợp không?
5. **Metric Weights:** Cân bằng Faithfulness vs Relevancy như thế nào?

---

## Sources

- [RAGAS Documentation](https://medium.com)
- [TruLens Official](https://trulens.org)
- [TruLens GitHub](https://github.com)
- [DeepEval](https://deepeval.com)
- [Confident AI](https://confident-ai.com)
- [Arize Phoenix GitHub](https://github.com)
- [LangSmith](https://langchain.com)
- [DSPy GitHub](https://github.com)
- [DSPy AI](https://dspy.ai)
- [Vietnamese NLP Research](https://aclanthology.org)
- [Multilingual RAG Research](https://arxiv.org)
