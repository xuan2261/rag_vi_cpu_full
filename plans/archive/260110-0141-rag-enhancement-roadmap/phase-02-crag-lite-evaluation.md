# Phase 2: CRAG-lite Relevance Evaluation

## Context Links

- [Research: CRAG & Graph RAG](./research/researcher-02-crag-graph-rag.md)
- [Scout: RAG Pipeline](./scout/scout-01-rag-pipeline.md)
- [Phase 1: RAG Fusion](./phase-01-rag-fusion-rrf.md)
- [Main Plan](./plan.md)

## Overview

Implement CRAG-lite (Corrective RAG without web search): LLM evaluates retrieved document relevance, filters low-score docs, and triggers query rewriting for KB fallback expansion. Target: reduce hallucinations by filtering irrelevant context before LLM generation.

## Key Insights from Research

1. **Relevance scoring**: LLM grades each doc 0.0-1.0 scale
2. **Threshold filtering**: Remove docs below 0.5 (tunable)
3. **Query rewriting**: If all docs fail, rewrite query and re-retrieve
4. **Offline adaptation**: No web search fallback, use KB expansion instead
5. **Batch grading**: Grade multiple docs in single LLM call for efficiency

## Requirements

### Functional
- FR-1: LLM-based relevance scoring (0.0-1.0) for each retrieved doc
- FR-2: Filter documents below configurable threshold
- FR-3: Query rewriting when all docs fail relevance check
- FR-4: KB fallback expansion (search related KBs)
- FR-5: Feature flag to enable/disable
- FR-6: Log evaluation metrics for debugging

### Non-Functional
- NFR-1: Latency increase <3s per query (batch grading)
- NFR-2: Backwards compatible with existing pipeline
- NFR-3: Configurable threshold via environment

## Architecture Diagram

```
                    ┌─────────────────────┐
                    │   rerank_passages() │  <- existing, line 955
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  CRAG-lite Filter   │  <- NEW: insert here
                    │                     │
                    │  ┌───────────────┐  │
                    │  │ LLM Relevance │  │
                    │  │   Scoring     │  │
                    │  └───────┬───────┘  │
                    │          │          │
                    │          ▼          │
                    │  ┌───────────────┐  │
                    │  │   Threshold   │  │
                    │  │    Filter     │  │
                    │  │   (≥0.5)      │  │
                    │  └───────┬───────┘  │
                    │          │          │
                    │     ┌────┴────┐     │
                    │     │ Pass?   │     │
                    │     └────┬────┘     │
                    │    Yes   │   No     │
                    │    ┌─────┴─────┐    │
                    │    │           │    │
                    │    ▼           ▼    │
                    │ Return    ┌───────┐ │
                    │ Filtered  │Rewrite│ │
                    │ Docs      │ Query │ │
                    │           └───┬───┘ │
                    │               │     │
                    │               ▼     │
                    │         Re-retrieve │
                    │         (max 1x)    │
                    └─────────────────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │ format_context()    │  <- existing
                    └─────────────────────┘
```

## Related Code Files

| File | Line | Function | Integration |
|------|------|----------|-------------|
| `index_and_run.py` | 955-1000 | `rerank_passages()` | Insert CRAG AFTER this |
| `index_and_run.py` | 704 | `format_context_with_token_limit()` | Receives filtered results |
| `index_and_run.py` | 720-952 | `hybrid_search()` | Called for re-retrieval |
| `core/query.py` | 216-234 | `decompose_query()` | Reference for LLM prompting |
| `core/config_values.py` | 66-68 | Config section | Add CRAG config |
| `core/search.py` | 60-91 | `reorder_context()` | Runs after CRAG filter |
| `routes/ask.py` | - | `/ask` endpoint | Main pipeline integration |

## Implementation Steps

### Step 1: Add Configuration (core/config_values.py)

```python
# Line ~72, after existing hybrid config
self.USE_CRAG_EVALUATION = self._safe_bool("USE_CRAG_EVALUATION", False)
self.CRAG_THRESHOLD = self._safe_float("CRAG_THRESHOLD", 0.5)
self.CRAG_MAX_RETRIES = self._safe_int("CRAG_MAX_RETRIES", 1)
self.CRAG_BATCH_SIZE = self._safe_int("CRAG_BATCH_SIZE", 5)  # Grade N docs per LLM call
```

### Step 2: Create CRAG Module (core/crag_evaluation.py)

```python
"""
CRAG-lite: Corrective RAG without web search.
Evaluates document relevance and filters before generation.
"""
import json
from typing import Callable, Dict, List, Optional, Tuple

RELEVANCE_PROMPT = """Danh gia muc do lien quan cua tai lieu voi cau hoi (0.0-1.0).

Cau hoi: {query}

Tai lieu:
{doc_text}

Tieu chi:
- 1.0: Tra loi truc tiep cau hoi
- 0.7-0.9: Chua thong tin lien quan
- 0.4-0.6: Lien quan mot phan
- 0.1-0.3: Lien quan gian tiep
- 0.0: Khong lien quan

Tra ve JSON: {{"score": float, "reason": "giai thich ngan"}}"""

BATCH_RELEVANCE_PROMPT = """Danh gia muc do lien quan cua cac tai lieu voi cau hoi (0.0-1.0).

Cau hoi: {query}

Cac tai lieu:
{docs_text}

Tra ve JSON array: [{{"doc_id": 1, "score": float}}, ...]"""

REWRITE_PROMPT = """Viet lai cau hoi de tim kiem tot hon trong co so kien thuc.
Cau hoi goc: {query}
Van de: Cac tai lieu tim duoc khong lien quan.

Tao 2 cau hoi thay the, tap trung vao:
- Tu khoa khac
- Pham vi rong/hep hon
- Thuat ngu phap ly Viet Nam (Dieu, Khoan, quy dinh)

Tra ve JSON: {{"rewrites": ["query1", "query2"]}}"""


def grade_relevance_single(
    llm,
    query: str,
    doc: Dict,
    max_doc_chars: int = 1500
) -> float:
    """Grade single document relevance using LLM."""
    doc_text = doc.get("text", "")[:max_doc_chars]
    prompt = RELEVANCE_PROMPT.format(query=query, doc_text=doc_text)

    try:
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": "Tra loi bang JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=128
        )
        text = response["choices"][0]["message"]["content"]
        # Parse JSON
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            result = json.loads(text[start:end])
            return float(result.get("score", 0.5))
    except Exception:
        pass
    return 0.5  # Default mid-score on failure


def grade_relevance_batch(
    llm,
    query: str,
    docs: List[Dict],
    max_doc_chars: int = 800
) -> List[float]:
    """
    Grade multiple documents in single LLM call.
    More efficient than single grading.
    """
    if not docs:
        return []

    # Format docs for batch prompt
    docs_text = "\n\n".join([
        f"[Tai lieu {i+1}]:\n{doc.get('text', '')[:max_doc_chars]}"
        for i, doc in enumerate(docs)
    ])

    prompt = BATCH_RELEVANCE_PROMPT.format(query=query, docs_text=docs_text)

    try:
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": "Tra loi bang JSON array."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=256
        )
        text = response["choices"][0]["message"]["content"]

        # Parse JSON array
        start = text.find("[")
        end = text.rfind("]") + 1
        if start >= 0 and end > start:
            results = json.loads(text[start:end])
            # Map results to scores
            scores = [0.5] * len(docs)
            for r in results:
                doc_id = r.get("doc_id", 0) - 1  # 1-indexed to 0-indexed
                if 0 <= doc_id < len(docs):
                    scores[doc_id] = float(r.get("score", 0.5))
            return scores
    except Exception:
        pass

    return [0.5] * len(docs)


def rewrite_query(llm, query: str) -> List[str]:
    """Generate alternative queries when docs fail relevance check."""
    prompt = REWRITE_PROMPT.format(query=query)

    try:
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": "Tra loi bang JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=256
        )
        text = response["choices"][0]["message"]["content"]

        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            result = json.loads(text[start:end])
            return result.get("rewrites", [])
    except Exception:
        pass

    return []


def crag_lite_filter(
    llm,
    query: str,
    docs: List[Dict],
    threshold: float = 0.5,
    batch_size: int = 5,
    logger=None
) -> Tuple[List[Dict], Optional[List[str]]]:
    """
    CRAG-lite document filtering.

    Args:
        llm: LLM instance for grading
        query: User query
        docs: Retrieved documents
        threshold: Minimum relevance score
        batch_size: Documents per batch grading call
        logger: Optional logger

    Returns:
        Tuple of (filtered_docs, rewrite_queries or None)
    """
    if not docs:
        return [], None

    # Grade documents in batches
    all_scores = []
    for i in range(0, len(docs), batch_size):
        batch = docs[i:i + batch_size]
        batch_scores = grade_relevance_batch(llm, query, batch)
        all_scores.extend(batch_scores)

    # Attach scores to docs
    for doc, score in zip(docs, all_scores):
        doc["crag_score"] = score

    if logger:
        score_preview = [(i+1, round(s, 2)) for i, s in enumerate(all_scores[:5])]
        logger.step_debugging(f"CRAG scores: {score_preview}")

    # Filter by threshold
    relevant = [doc for doc in docs if doc.get("crag_score", 0) >= threshold]

    if not relevant:
        # All docs failed - trigger query rewriting
        if logger:
            logger.step_debugging(f"CRAG: All docs below threshold {threshold}, rewriting query")
        rewrites = rewrite_query(llm, query)
        return [], rewrites

    # Sort by CRAG score descending
    relevant_sorted = sorted(
        relevant,
        key=lambda d: d.get("crag_score", 0),
        reverse=True
    )

    if logger:
        logger.step_debugging(f"CRAG: {len(relevant_sorted)}/{len(docs)} docs passed threshold")

    return relevant_sorted, None


def crag_lite_pipeline(
    query: str,
    docs: List[Dict],
    llm,
    retrieve_fn: Callable,
    threshold: float = 0.5,
    max_retries: int = 1,
    batch_size: int = 5,
    session_id: str = None,
    logger=None
) -> List[Dict]:
    """
    Full CRAG-lite pipeline with retry.

    Args:
        query: Original user query
        docs: Initial retrieved documents
        llm: LLM for grading and rewriting
        retrieve_fn: Function to re-retrieve with new query
        threshold: Relevance threshold
        max_retries: Max query rewrite attempts
        batch_size: Docs per batch grading
        session_id: Debug session ID
        logger: Logger instance

    Returns:
        Filtered documents
    """
    current_query = query
    current_docs = docs

    for attempt in range(max_retries + 1):
        filtered, rewrites = crag_lite_filter(
            llm=llm,
            query=current_query,
            docs=current_docs,
            threshold=threshold,
            batch_size=batch_size,
            logger=logger
        )

        if filtered:
            if logger:
                logger.step_debugging(
                    f"CRAG: Returning {len(filtered)} docs after attempt {attempt + 1}"
                )
            return filtered

        if rewrites and attempt < max_retries:
            # Try first rewritten query
            current_query = rewrites[0]
            if logger:
                logger.step_debugging(f"CRAG: Retrying with rewritten query: {current_query}")

            # Re-retrieve with new query
            current_docs = retrieve_fn(current_query, session_id=session_id)
        else:
            break

    # Fallback: return original docs sorted by any available score
    if logger:
        logger.warning("CRAG", "All attempts failed, returning original docs")

    return sorted(
        docs,
        key=lambda d: d.get("rerank_score", d.get("crag_score", 0)),
        reverse=True
    )
```

### Step 3: Integrate into index_and_run.py

```python
# At imports section (~line 50)
from core.crag_evaluation import crag_lite_pipeline

# After rerank_passages() call (around line 1000-1010), before format_context:
# BEFORE:
#   items = rerank_passages(query, items, top_k=top_k, session_id=session_id)
#   context = format_context_with_token_limit(items)
#
# AFTER:
items = rerank_passages(query, items, top_k=top_k, session_id=session_id)

if config.USE_CRAG_EVALUATION:
    def _retrieve_for_crag(q, session_id=None):
        """Re-retrieve function for CRAG retry"""
        raw = hybrid_search(
            q, index, bm25, chunks, emb_model,
            top_k=top_k, session_id=session_id
        )
        return rerank_passages(q, raw, top_k=top_k, session_id=session_id)

    items = crag_lite_pipeline(
        query=query,
        docs=items,
        llm=llm,
        retrieve_fn=_retrieve_for_crag,
        threshold=config.CRAG_THRESHOLD,
        max_retries=config.CRAG_MAX_RETRIES,
        batch_size=config.CRAG_BATCH_SIZE,
        session_id=session_id,
        logger=rag_logger
    )

# Continue with existing code
items = reorder_context(items, logger=rag_logger)
context = format_context_with_token_limit(items, logger=rag_logger)
```

### Step 4: Add Debug Breakpoints

```python
# In crag_lite_filter, after scoring:
rag_debugger.breakpoint(
    "crag_evaluation",
    session_id=session_id,
    query=query,
    doc_count=len(docs),
    scores=[round(d.get("crag_score", 0), 2) for d in docs],
    threshold=threshold,
    passed_count=len(relevant),
    rewrite_triggered=rewrites is not None
)
```

### Step 5: Add Tests (tests/test_crag_evaluation.py)

```python
import pytest
from unittest.mock import MagicMock
from core.crag_evaluation import crag_lite_filter, grade_relevance_batch

class MockLLM:
    def create_chat_completion(self, messages, **kwargs):
        # Mock response based on prompt content
        return {
            "choices": [{
                "message": {
                    "content": '[{"doc_id": 1, "score": 0.8}, {"doc_id": 2, "score": 0.3}]'
                }
            }]
        }

def test_crag_filter_passes_relevant():
    """Test that relevant docs pass filter"""
    llm = MockLLM()
    docs = [
        {"text": "Relevant document about giang vien", "meta": {}},
        {"text": "Irrelevant document", "meta": {}},
    ]

    filtered, rewrites = crag_lite_filter(
        llm=llm,
        query="dieu kien giang vien",
        docs=docs,
        threshold=0.5
    )

    assert len(filtered) == 1
    assert filtered[0]["crag_score"] == 0.8
    assert rewrites is None

def test_crag_filter_triggers_rewrite():
    """Test query rewrite when all docs fail"""
    class LowScoreLLM:
        def create_chat_completion(self, messages, **kwargs):
            content = messages[-1]["content"]
            if "Danh gia" in content:
                return {"choices": [{"message": {"content": '[{"doc_id": 1, "score": 0.2}]'}}]}
            else:
                return {"choices": [{"message": {"content": '{"rewrites": ["new query"]}'}}]}

    llm = LowScoreLLM()
    docs = [{"text": "Bad doc", "meta": {}}]

    filtered, rewrites = crag_lite_filter(
        llm=llm,
        query="test query",
        docs=docs,
        threshold=0.5
    )

    assert len(filtered) == 0
    assert rewrites == ["new query"]
```

## Todo List

- [ ] Create `core/crag_evaluation.py` module
- [ ] Add config values to `core/config_values.py`
- [ ] Integrate into `index_and_run.py` after rerank_passages()
- [ ] Add debug breakpoints for tracing
- [ ] Create unit tests for CRAG functions
- [ ] Update `.env.example` with CRAG config options
- [ ] Performance testing: measure LLM grading latency
- [ ] Tune threshold on sample queries

## Success Criteria

| Criterion | Measurement | Target |
|-----------|-------------|--------|
| Feature works | Unit tests pass | 100% |
| Latency acceptable | Per-query increase | <3s |
| Hallucination reduced | Manual eval on 20 queries | 50% reduction |
| No regressions | Existing 156 tests pass | 100% |
| Threshold tunable | CRAG_THRESHOLD env works | Yes |
| Rewrite works | Triggers on low-relevance results | Yes |

## Risk Assessment

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| LLM grading adds latency | High | High | Batch grading, limit to 5 docs |
| Over-filtering removes good docs | High | Medium | Conservative threshold (0.4), fallback |
| Query rewrite loops | Medium | Low | Max 1 retry, timeout |
| JSON parse failures | Medium | Medium | Default 0.5 score on failure |
| LLM hallucination in grading | Low | Low | Simple 0-1 scale, structured output |

## Security Considerations

1. **Input validation**: Sanitize doc text before LLM prompt
2. **Prompt injection**: Limit doc chars to prevent prompt manipulation
3. **Resource limits**: Max retries, batch size caps
4. **Logging**: Don't log full doc content in production

## Performance Optimization

1. **Batch grading**: 5 docs per LLM call reduces overhead by 80%
2. **Parallel option**: Grade batches in parallel (future)
3. **Score caching**: Cache scores for repeated queries
4. **Early exit**: Skip grading if rerank scores already high (>0.9)
5. **Async grading**: Non-blocking LLM calls for streaming responses

## Interaction with Phase 1 (RAG Fusion)

- Phase 1 produces merged docs from multiple query variants
- CRAG evaluates these merged docs after reranking
- Query rewriting in CRAG can reuse Phase 1's query variant generation
- Consider: Skip CRAG rewrite if RAG Fusion already generated variants

## Unresolved Questions

1. **Optimal threshold**: 0.5 default, needs corpus-specific tuning
2. **Batch vs single grading**: Quality difference?
3. **Rewrite trigger criteria**: All docs fail OR average below threshold?
4. **KB expansion fallback**: Which KBs to expand to?
5. **Latency budget**: Is 3s acceptable for quality improvement?
