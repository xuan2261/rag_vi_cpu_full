"""
CRAG-lite: Corrective RAG without web search.
Evaluates document relevance and filters before generation.
"""
import json
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from core.prompt_safety import escape_user_query

logger = logging.getLogger(__name__)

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
    llm: Any,
    query: str,
    doc: Dict,
    max_doc_chars: int = 1500
) -> float:
    """Grade single document relevance using LLM."""
    query = escape_user_query(query)
    doc_text = doc.get("text", "")[:max_doc_chars]
    prompt = RELEVANCE_PROMPT.format(query=query, doc_text=doc_text)

    try:
        from core.model_initializer import call_llm_locked
        response = call_llm_locked(
            llm,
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
    except Exception as e:
        logger.warning(f"Single relevance grading failed: {e}")
    return 0.5  # Default mid-score on failure


def grade_relevance_batch(
    llm: Any,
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

    query = escape_user_query(query)

    # Format docs for batch prompt
    docs_text = "\n\n".join([
        f"[Tai lieu {i+1}]:\n{doc.get('text', '')[:max_doc_chars]}"
        for i, doc in enumerate(docs)
    ])

    prompt = BATCH_RELEVANCE_PROMPT.format(query=query, docs_text=docs_text)

    try:
        from core.model_initializer import call_llm_locked
        response = call_llm_locked(
            llm,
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
    except Exception as e:
        logger.warning(f"Batch relevance grading failed: {e}")

    return [0.5] * len(docs)


def rewrite_query(llm: Any, query: str) -> List[str]:
    """Generate alternative queries when docs fail relevance check."""
    query = escape_user_query(query)
    prompt = REWRITE_PROMPT.format(query=query)

    try:
        from core.model_initializer import call_llm_locked
        response = call_llm_locked(
            llm,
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
    except Exception as e:
        logger.warning(f"Query rewrite failed: {e}")

    return []


def crag_lite_filter(
    llm: Any,
    query: str,
    docs: List[Dict],
    threshold: float = 0.5,
    batch_size: int = 5,
    rag_logger: Optional[Any] = None
) -> Tuple[List[Dict], Optional[List[str]]]:
    """
    CRAG-lite document filtering.

    Args:
        llm: LLM instance for grading
        query: User query
        docs: Retrieved documents
        threshold: Minimum relevance score
        batch_size: Documents per batch grading call
        rag_logger: Optional logger

    Returns:
        Tuple of (filtered_docs, rewrite_queries or None)
    """
    if not docs:
        return [], None

    query = escape_user_query(query)

    # Grade documents in batches
    all_scores = []
    for i in range(0, len(docs), batch_size):
        batch = docs[i:i + batch_size]
        batch_scores = grade_relevance_batch(llm, query, batch)
        all_scores.extend(batch_scores)

    # Attach scores to shallow copies — the input dicts are shared with the
    # rest of the retrieval pipeline and must not be mutated in place.
    scored_docs = []
    for doc, score in zip(docs, all_scores):
        doc_copy = dict(doc)
        doc_copy["crag_score"] = score
        scored_docs.append(doc_copy)

    if rag_logger:
        score_preview = [(i+1, round(s, 2)) for i, s in enumerate(all_scores[:5])]
        rag_logger.step_debugging(f"CRAG scores: {score_preview}")

    # Filter by threshold
    relevant = [doc for doc in scored_docs if doc.get("crag_score", 0) >= threshold]

    if not relevant:
        # All docs failed - trigger query rewriting
        if rag_logger:
            rag_logger.step_debugging(
                f"CRAG: All docs below threshold {threshold}, rewriting query"
            )
        rewrites = rewrite_query(llm, query)
        return [], rewrites

    # Sort by CRAG score descending
    relevant_sorted = sorted(
        relevant,
        key=lambda d: d.get("crag_score", 0),
        reverse=True
    )

    if rag_logger:
        rag_logger.step_debugging(
            f"CRAG: {len(relevant_sorted)}/{len(docs)} docs passed threshold"
        )

    return relevant_sorted, None


def crag_lite_pipeline(
    query: str,
    docs: List[Dict],
    llm: Any,
    retrieve_fn: Callable,
    threshold: float = 0.5,
    max_retries: int = 1,
    batch_size: int = 5,
    session_id: Optional[str] = None,
    rag_logger: Optional[Any] = None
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
        rag_logger: Logger instance

    Returns:
        Filtered documents
    """
    current_query = escape_user_query(query)
    current_docs = docs

    for attempt in range(max_retries + 1):
        filtered, rewrites = crag_lite_filter(
            llm=llm,
            query=current_query,
            docs=current_docs,
            threshold=threshold,
            batch_size=batch_size,
            rag_logger=rag_logger
        )

        if filtered:
            if rag_logger:
                rag_logger.step_debugging(
                    f"CRAG: Returning {len(filtered)} docs after attempt {attempt + 1}"
                )
            return filtered

        if rewrites and attempt < max_retries:
            # Try first rewritten query
            current_query = rewrites[0]
            if rag_logger:
                rag_logger.step_debugging(
                    f"CRAG: Retrying with rewritten query: {current_query}"
                )

            # Re-retrieve with new query
            current_docs = retrieve_fn(current_query, session_id=session_id)
        else:
            break

    # Fallback: return original docs sorted by any available score
    if rag_logger:
        rag_logger.warning("CRAG", "All attempts failed, returning original docs")

    return sorted(
        docs,
        key=lambda d: d.get("rerank_score", d.get("crag_score", 0)),
        reverse=True
    )
