"""
RRF Fusion module for RAG query fusion.
Implements RAG Fusion with Reciprocal Rank Fusion scoring.
"""
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Tuple

from core.prompt_safety import escape_user_query

logger = logging.getLogger(__name__)

QUERY_GEN_PROMPT = """Tạo {n} câu hỏi khác nhau từ câu hỏi gốc.
Mỗi câu hỏi phải giữ ý nghĩa nhưng dùng từ ngữ/góc nhìn khác.

Câu hỏi gốc: {query}

Trả về JSON array: ["query1", "query2", ...]"""

# Vietnamese legal term synonyms for rule-based expansion
LEGAL_SYNONYMS = {
    "quy định": ["điều lệ", "quy chế"],
    "nghĩa vụ": ["trách nhiệm", "bổn phận"],
    "điều kiện": ["yêu cầu", "tiêu chuẩn"],
    "giảng viên": ["nhà giáo", "giáo viên"],
    "sinh viên": ["học viên", "người học"],
    "bổ nhiệm": ["phong", "cử"],
    "kỷ luật": ["xử lý", "kỷ cương"],
    "chức vụ": ["chức danh", "vị trí"],
}


def generate_query_variants_llm(
    query: str,
    llm: Any,
    n: int = 2
) -> List[str]:
    """
    Generate query variants using LLM.

    Args:
        query: Original user query
        llm: LLM instance with create_chat_completion method
        n: Number of variants to generate (excluding original)

    Returns:
        List of queries including original
    """
    query = escape_user_query(query)
    prompt = QUERY_GEN_PROMPT.format(n=n, query=query)
    try:
        from core.model_initializer import call_llm_locked
        response = call_llm_locked(
            llm,
            messages=[
                {"role": "system", "content": "Trả lời bằng JSON array."},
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
            # Include original query first
            return [query] + [v for v in variants[:n] if v != query]
    except Exception as e:
        logger.warning(f"LLM query expansion failed: {e}")

    return [query]


def generate_query_variants_rules(query: str, max_variants: int = 3) -> List[str]:
    """
    Rule-based query expansion using synonyms.
    CPU-friendly fallback when LLM is unavailable.

    Args:
        query: Original user query
        max_variants: Maximum number of variants to return

    Returns:
        List of query variants including original
    """
    query = escape_user_query(query)
    queries = [query]
    q_lower = query.lower()

    for term, synonyms in LEGAL_SYNONYMS.items():
        if term in q_lower and len(queries) < max_variants:
            # Replace term with first synonym
            variant = query.replace(term, synonyms[0])
            if variant not in queries:
                queries.append(variant)

    return queries[:max_variants]


def fuse_with_rrf(
    all_results: List[List[Dict]],
    k: int = 60,
    top_n: int = 10
) -> List[Dict]:
    """
    Fuse multiple ranked lists using Reciprocal Rank Fusion.

    Formula: score(d) = SUM(1 / (k + rank))

    Args:
        all_results: List of ranked result lists from each query variant
        k: Smoothing constant (default 60, prevents high scores for top ranks)
        top_n: Number of results to return

    Returns:
        Fused and sorted list of unique documents
    """
    # Dict mapping doc_id -> (cumulative_score, doc_dict)
    doc_scores: Dict[Tuple, Tuple[float, Dict]] = {}

    for results in all_results:
        for rank, doc in enumerate(results, 1):
            # Unique key from source + per-article order + sub-chunk index.
            # chunk_index separates sub-chunks of one long article (they share
            # `order`); .get(..., 0) keeps legacy indexes (no chunk_index) working.
            meta = doc.get("meta", {})
            doc_id = (
                meta.get("source", ""),
                meta.get("order", 0),
                meta.get("chunk_index", 0),
            )

            rrf_score = 1.0 / (k + rank)

            if doc_id in doc_scores:
                # Accumulate score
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

    # Return top N docs with RRF score attached
    result = []
    for score, doc in sorted_docs[:top_n]:
        doc_copy = doc.copy()
        doc_copy["rrf_score"] = score
        result.append(doc_copy)

    return result


def rag_fusion_search(
    query: str,
    hybrid_search_fn: Callable,
    index: Any,
    bm25: Any,
    chunks: List[Dict],
    emb_model: Any,
    llm: Optional[Any] = None,
    top_k: int = 10,
    rrf_k: int = 60,
    use_llm: bool = True,
    max_variants: int = 3,
    session_id: Optional[str] = None,
    rag_logger: Optional[Any] = None
) -> List[Dict]:
    """
    RAG Fusion search with RRF merging.

    Generates multiple query variants, retrieves in parallel,
    and merges results using Reciprocal Rank Fusion.

    Args:
        query: Original user query
        hybrid_search_fn: Reference to hybrid_search function
        index: FAISS index
        bm25: BM25 index
        chunks: Document chunks
        emb_model: Embedding model
        llm: LLM for query generation (optional)
        top_k: Results per query variant
        rrf_k: RRF smoothing constant
        use_llm: Whether to use LLM for query variants
        max_variants: Maximum query variants to generate
        session_id: Debug session ID
        rag_logger: Logger instance

    Returns:
        Fused list of documents
    """
    # Step 1: Generate query variants
    if use_llm and llm is not None:
        queries = generate_query_variants_llm(query, llm, n=max_variants - 1)
    else:
        queries = generate_query_variants_rules(query, max_variants)

    if rag_logger:
        rag_logger.step_debugging(f"RAG Fusion queries: {queries}")

    # Step 2: Parallel retrieval for each variant
    def search_variant(q: str) -> List[Dict]:
        return hybrid_search_fn(
            q, index, bm25, chunks, emb_model,
            top_k=top_k, session_id=session_id
        )

    # Use ThreadPoolExecutor for parallel search
    max_workers = min(len(queries), 4)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        all_results = list(executor.map(search_variant, queries))

    # Step 3: Fuse results with RRF
    fused = fuse_with_rrf(all_results, k=rrf_k, top_n=top_k * 2)

    if rag_logger:
        rag_logger.step_debugging(
            f"RAG Fusion merged: {len(fused)} docs from {len(queries)} queries"
        )

    return fused
