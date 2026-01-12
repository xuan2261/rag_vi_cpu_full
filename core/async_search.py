"""
=============================================================================
                    ASYNC/PARALLEL SEARCH UTILITIES
                    RAG Vietnamese System - Phase 5
=============================================================================

Parallel search utilities for running FAISS and BM25 search concurrently.
Uses ThreadPoolExecutor for synchronous parallel execution.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple, Any
import numpy as np

from core.text_processing import tokenize_vi


def _faiss_search(
    index,
    q_emb: np.ndarray,
    effective_pool: int,
) -> Dict[int, float]:
    """
    Execute FAISS vector search.

    Args:
        index: FAISS index
        q_emb: Query embedding (1, dim)
        effective_pool: Number of results to retrieve

    Returns:
        Dict mapping chunk_id to similarity score
    """
    D, I = index.search(q_emb, effective_pool)
    faiss_ids = I[0].tolist()
    faiss_scores = D[0].tolist()

    # Filter invalid IDs (FAISS returns -1 for missing)
    return {
        cid: sc for cid, sc in zip(faiss_ids, faiss_scores) if cid >= 0
    }


def _bm25_search(
    bm25,
    q_aug: str,
    effective_pool: int,
) -> Dict[int, float]:
    """
    Execute BM25 keyword search.

    Args:
        bm25: BM25 index (can be None)
        q_aug: Augmented query string
        effective_pool: Number of results to retrieve

    Returns:
        Dict mapping chunk_id to BM25 score
    """
    if bm25 is None:
        return {}

    token_q = tokenize_vi(q_aug)
    if not token_q:
        return {}

    scores = bm25.get_scores(token_q)

    # Use numpy for faster top-k selection
    if len(scores) <= effective_pool:
        top_indices = np.arange(len(scores))
    else:
        top_indices = np.argpartition(scores, -effective_pool)[-effective_pool:]

    return {
        int(i): float(scores[i])
        for i in top_indices
        if scores[i] > 0
    }


def parallel_search_sync(
    index,
    bm25,
    q_emb: np.ndarray,
    q_aug: str,
    effective_pool: int,
    max_workers: int = 2,
) -> Tuple[Dict[int, float], Dict[int, float]]:
    """
    Run FAISS and BM25 search in parallel using ThreadPoolExecutor.

    This is a synchronous wrapper that blocks until both searches complete.
    Uses threads (not processes) since both FAISS and BM25 release GIL.

    Args:
        index: FAISS index
        bm25: BM25 index (can be None)
        q_emb: Query embedding array (1, dim)
        q_aug: Augmented query string for BM25
        effective_pool: Number of results to retrieve from each
        max_workers: Number of threads (default 2 for FAISS+BM25)

    Returns:
        Tuple of (faiss_scores_dict, bm25_scores_dict)

    Example:
        >>> faiss_scores, bm25_scores = parallel_search_sync(
        ...     index, bm25, q_emb, "query text", 40
        ... )
    """
    faiss_result: Dict[int, float] = {}
    bm25_result: Dict[int, float] = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit both tasks
        futures = {
            executor.submit(_faiss_search, index, q_emb, effective_pool): "faiss",
            executor.submit(_bm25_search, bm25, q_aug, effective_pool): "bm25",
        }

        # Collect results as they complete
        for future in as_completed(futures):
            task_name = futures[future]
            try:
                result = future.result()
                if task_name == "faiss":
                    faiss_result = result
                else:
                    bm25_result = result
            except Exception as e:
                # Log error but continue with empty result
                import logging
                logging.warning(f"Parallel search {task_name} failed: {e}")

    return faiss_result, bm25_result


def get_top_results(
    scores_dict: Dict[int, float],
    top_n: int = 5,
) -> List[Tuple[int, float]]:
    """
    Get top N results from a scores dictionary.

    Args:
        scores_dict: Dict mapping chunk_id to score
        top_n: Number of top results

    Returns:
        List of (chunk_id, score) tuples, sorted by score descending
    """
    sorted_items = sorted(scores_dict.items(), key=lambda x: x[1], reverse=True)
    return sorted_items[:top_n]
