"""
RAG pipeline execution: hybrid search, reranking, context formatting wrappers.
"""

import time
from pathlib import PurePath, PureWindowsPath
from typing import Dict, List

import numpy as np

from core.config_values import get_config
from core.query import (
    detect_role_from_query,
    expand_query,
    decompose_query as core_decompose_query,
)
from core.search import (
    format_context_with_token_limit as core_format_context_with_token_limit,
    reorder_context as core_reorder_context,
)
from core.rrf_fusion import rag_fusion_search
from core.async_search import parallel_search_sync
from core.text_processing import (
    nice_title,
    normalize_text,
    tokenize_vi,
)
from core.qa import try_canonical_answer as core_try_canonical_answer
from core.rag_debugger import rag_debugger
from core.rag_logger import rag_logger


def _select_with_article_cap(
    ranked: List[tuple], chunks: List[Dict], top_k: int, max_per_article: int = 2
) -> List[tuple]:
    """Select top_k entries while capping sub-chunks per (source_basename, article_number)."""
    selected: List[tuple] = []
    overflow: List[tuple] = []
    counts: Dict[tuple, int] = {}
    for entry in ranked:
        cid = entry[0]
        meta = chunks[cid].get("meta", {}) if 0 <= cid < len(chunks) else {}
        art_num = str(meta.get("article_number") or "").strip().lower()
        if art_num:
            src = str(meta.get("source") or "")
            basename = (PureWindowsPath(src).name or PurePath(src).name).lower()
            key = (basename, art_num)
            if counts.get(key, 0) >= max_per_article:
                overflow.append(entry)
                continue
            counts[key] = counts.get(key, 0) + 1
        selected.append(entry)
        if len(selected) >= top_k:
            return selected
    for entry in overflow:
        selected.append(entry)
        if len(selected) >= top_k:
            break
    return selected


def format_context_with_token_limit(
    items, max_tokens=6000, max_passages=None, query=None, kept_items_out=None
):
    """Wrapper for core format_context_with_token_limit with rag_logger."""
    return core_format_context_with_token_limit(
        items,
        max_tokens,
        logger=rag_logger,
        max_passages=max_passages,
        query=query,
        kept_items_out=kept_items_out,
    )


def reorder_context(items: List[Dict]) -> List[Dict]:
    """Wrapper for core reorder_context with rag_logger."""
    return core_reorder_context(items, logger=rag_logger)


def adaptive_passage_selection(
    passages: List[Dict],
    max_k: int = 5,
    min_passages: int = 2,
    score_ratio: float = 0.3,
    gap_threshold: float = 0.3,
) -> List[Dict]:
    """AdaGReS-style adaptive passage selection.

    Cuts passages where:
    - Score drops below top_score * score_ratio
    - Gap between consecutive scores exceeds gap_threshold

    Always returns at least min_passages (or all if fewer exist).

    Args:
        passages: List sorted by rerank_score descending
        max_k: Maximum passages to return
        min_passages: Minimum passages to return
        score_ratio: Min ratio of top score to keep
        gap_threshold: Max gap between consecutive scores

    Returns:
        Filtered list of passages
    """
    if not passages:
        return []

    passages = passages[:max_k]

    if len(passages) <= min_passages:
        return passages

    if not any("rerank_score" in p or "score" in p for p in passages):
        # Reranker off or missing: only RRF ranks exist and they carry no
        # confidence, so there is nothing to cut on.
        return passages

    top_score = passages[0].get("rerank_score", passages[0].get("score", 0))
    if top_score <= 0:
        return passages[:min_passages]

    min_acceptable = top_score * score_ratio
    cut_index = len(passages)

    for i in range(1, len(passages)):
        current_score = passages[i].get("rerank_score", passages[i].get("score", 0))
        prev_score = passages[i - 1].get("rerank_score", passages[i - 1].get("score", 0))

        # Skip cuts before min_passages
        if i < min_passages:
            continue

        # Gap-based cut
        gap = prev_score - current_score
        if gap > gap_threshold:
            cut_index = i
            rag_logger.debug(
                "ADAPTIVE", f"Gap cut at position {i}: gap={gap:.3f} > {gap_threshold}"
            )
            break

        # Ratio-based cut
        if current_score < min_acceptable:
            cut_index = i
            rag_logger.debug(
                "ADAPTIVE", f"Ratio cut at position {i}: score={current_score:.3f} < {min_acceptable:.3f}"
            )
            break

    result = passages[:max(cut_index, min_passages)]
    if len(result) < len(passages):
        rag_logger.info(
            "ADAPTIVE",
            f"Passage selection: {len(passages)} → {len(result)} "
            f"(top={top_score:.3f}, cut_at={cut_index})",
        )
    return result


@rag_debugger.trace_function()
def hybrid_search(
    query, index, bm25, chunks, emb_model,
    top_k=5, pool=None, alpha=None, bm25_boost=None,
    session_id=None, use_parallel=None, query_embedding=None,
):
    """Hybrid search combining FAISS vector search and BM25 keyword search."""
    t0 = time.perf_counter()
    _cfg = get_config()

    if pool is None:
        pool = _cfg.HYBRID_POOL
    if alpha is None:
        alpha = _cfg.HYBRID_ALPHA
    if bm25_boost is None:
        bm25_boost = _cfg.BM25_BOOST
    if use_parallel is None:
        use_parallel = _cfg.USE_PARALLEL_SEARCH

    effective_pool = min(pool, len(chunks))
    q_norm = normalize_text(query)
    q_aug = expand_query(query)

    rag_debugger.breakpoint(
        "query_preprocessing", session_id=session_id,
        query=query, normalized_query=q_norm,
        augmented_query=q_aug, effective_pool=effective_pool,
        total_chunks=len(chunks), use_parallel=use_parallel,
    )
    rag_logger.retrieval_performance(
        f"query_norm='{q_norm}' | query_expanded='{q_aug}' | chunks={len(chunks)} | pool={effective_pool} | parallel={use_parallel}"
    )

    # Embedding encode with cache (use raw normalized query for dense retrieval)
    rag_logger.start_timer("embedding_encode")
    from core.cache import get_embedding_cache
    emb_cache = get_embedding_cache()
    _emb_model_id = None
    if getattr(emb_cache, "supports_model_id", False):
        import core.model_initializer as _mi
        _emb_model_id = getattr(_mi, "get_current_emb_path", lambda: "")()
    if _emb_model_id is not None:
        cached_emb = emb_cache.get(q_norm, model_id=_emb_model_id)
    else:
        cached_emb = emb_cache.get(q_norm)
    if query_embedding is not None:
        q_emb = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)
        if cached_emb is None:
            if _emb_model_id is not None:
                emb_cache.put(q_norm, q_emb[0], model_id=_emb_model_id)
            else:
                emb_cache.put(q_norm, q_emb[0])
        rag_logger.step_debugging("Using precomputed query embedding")
    elif cached_emb is not None:
        q_emb = np.asarray(cached_emb, dtype=np.float32).reshape(1, -1)
        rag_logger.step_debugging("Embedding cache HIT")
    else:
        q_emb = np.asarray(
            emb_model.encode([q_norm], normalize_embeddings=True),
            dtype=np.float32,
        )
        if _emb_model_id is not None:
            emb_cache.put(q_norm, q_emb[0], model_id=_emb_model_id)
        else:
            emb_cache.put(q_norm, q_emb[0])
        rag_logger.step_debugging("Embedding cache MISS - computed and stored")
    embed_time = rag_logger.end_timer("embedding_encode", log_result=False)

    index_dim = getattr(index, "d", None)
    if isinstance(index_dim, int) and index_dim != q_emb.shape[1]:
        # The search below would fail and quietly continue with BM25 only.
        rag_logger.error(
            "RETRIEVAL",
            f"Index {index_dim} chiều nhưng model embedding {q_emb.shape[1]} chiều: đã đổi model mà "
            "chưa build lại index. Đang chỉ tìm theo từ khóa. Hãy build lại KB này.",
        )

    bm25_time = 0
    if use_parallel:
        rag_logger.start_timer("parallel_search")
        fa_map, bm_map = parallel_search_sync(
            index=index, bm25=bm25, q_emb=q_emb, q_aug=q_aug,
            effective_pool=effective_pool, max_workers=_cfg.PARALLEL_SEARCH_WORKERS,
        )
        parallel_time = rag_logger.end_timer("parallel_search", log_result=False)
        rag_logger.step_debugging(f"Parallel search completed in {parallel_time:.3f}s")

        top_f = sorted(fa_map.items(), key=lambda x: x[1], reverse=True)[:5]
        top_b = sorted(bm_map.items(), key=lambda x: x[1], reverse=True)[:5]
        rag_logger.step_debugging(f"FAISS top results: {top_f}")
        rag_logger.step_debugging(f"BM25 top results: {top_b}")

        rag_debugger.breakpoint(
            "parallel_search", session_id=session_id, query=q_aug,
            parallel_time=parallel_time, faiss_results_count=len(fa_map),
            bm25_results_count=len(bm_map),
            top_faiss_scores=[s for _, s in top_f],
        )
    else:
        rag_logger.start_timer("faiss_search")
        D, I = index.search(q_emb, effective_pool)
        faiss_ids = I[0].tolist()
        faiss_s = D[0].tolist()
        fa_map = {cid: sc for cid, sc in zip(faiss_ids, faiss_s) if cid >= 0}
        faiss_time = rag_logger.end_timer("faiss_search", log_result=False)

        rag_debugger.breakpoint(
            "embedding_encode", session_id=session_id, query=q_aug,
            embedding_time=embed_time, embedding_shape=q_emb.shape,
            faiss_results_count=len([x for x in faiss_ids if x >= 0]),
            top_faiss_scores=faiss_s[:5],
        )

        top_f = sorted(zip(faiss_ids, faiss_s), key=lambda x: x[1], reverse=True)[:min(5, len(faiss_ids))]
        rag_logger.step_debugging(f"FAISS top results: {top_f}")

        rag_logger.start_timer("bm25_search")
        bm_map = {}
        if bm25 is not None:
            try:
                from core.bm25_index import search_bm25
                bm_map = search_bm25(bm25, q_aug, effective_pool)
                top_b = sorted(bm_map.items(), key=lambda x: x[1], reverse=True)[:min(5, len(bm_map))]
                rag_logger.step_debugging(f"BM25 top results: {top_b}")
            except ImportError:
                token_q = tokenize_vi(q_aug)
                if token_q:
                    scores = bm25.get_scores(token_q)
                    if len(scores) <= effective_pool:
                        top_indices = np.arange(len(scores))
                    else:
                        top_indices = np.argpartition(scores, -effective_pool)[-effective_pool:]
                    bm_map = {int(i): float(scores[i]) for i in top_indices if scores[i] > 0}
                    top_b = sorted(
                        [(int(i), float(scores[i])) for i in top_indices],
                        key=lambda x: x[1], reverse=True,
                    )[:min(5, len(top_indices))]
                    rag_logger.step_debugging(f"BM25 top results: {top_b}")
        bm25_time = rag_logger.end_timer("bm25_search", log_result=False)

        rag_debugger.breakpoint(
            "bm25_search", session_id=session_id, query=q_aug,
            tokenized_query=tokenize_vi(q_aug) if bm25 else None,
            bm25_scores=dict(list(bm_map.items())[:10]),
            bm25_time=bm25_time, bm25_enabled=bm25 is not None,
        )

    # Weighted RRF fusion across FAISS and BM25 rank lists
    rrf_k = getattr(_cfg, "RRF_K", 60)
    fa_ranks = {
        cid: rank
        for rank, (cid, _sc) in enumerate(
            sorted(fa_map.items(), key=lambda x: x[1], reverse=True), start=1
        )
    }
    bm_ranks = {
        cid: rank
        for rank, (cid, _sc) in enumerate(
            sorted(bm_map.items(), key=lambda x: x[1], reverse=True), start=1
        )
    }
    ids = set(fa_ranks.keys()) | set(bm_ranks.keys())
    scores = {
        cid: (
            (alpha / (rrf_k + fa_ranks[cid]) if cid in fa_ranks else 0.0)
            + ((1.0 - alpha) * bm25_boost / (rrf_k + bm_ranks[cid]) if cid in bm_ranks else 0.0)
        )
        for cid in ids
    }

    # Third signal: article titles. Sibling articles share almost the same body,
    # so the title is often the only thing that tells them apart.
    from core.structural_search import pinned_ids, title_scores
    for cid, fit in title_scores(q_norm, chunks).items():
        scores[cid] = scores.get(cid, 0.0) + _cfg.TITLE_WEIGHT * fit / (rrf_k + 1)
    ids = set(scores)

    # Post-filter by role (soft multipliers so reranker retains final authority).
    # Skip on comparison / multi-hop queries so competing roles are never penalized.
    from core.adaptive_fast_path import is_complex_or_comparison_query
    from utils.legal_utils import detect_role_and_rank_from_query
    is_comparison = is_complex_or_comparison_query(query)
    expected_role, expected_rank = (
        (None, None) if is_comparison else detect_role_and_rank_from_query(query)
    )

    if expected_role:
        rag_logger.step_debugging(f"Post-filtering with Role: {expected_role}, Rank: {expected_rank}")
        adjusted_scores = {}
        for cid, score in scores.items():
            if cid < len(chunks):
                chunk_meta = chunks[cid]["meta"]
                chunk_role = chunk_meta.get("role", "khac")
                chunk_rank = chunk_meta.get("rank")
                score_multiplier = 1.0

                if chunk_role == expected_role and expected_rank and chunk_rank == expected_rank:
                    score_multiplier = 1.35
                    rag_logger.step_debugging(
                        f"  Perfect match chunk {cid}: role={chunk_role}, rank={chunk_rank}, boost=1.35x"
                    )
                elif chunk_role == expected_role and not expected_rank:
                    score_multiplier = 1.15
                elif (chunk_role == expected_role and expected_rank
                      and chunk_rank != expected_rank and chunk_rank):
                    score_multiplier = 0.75
                    rag_logger.step_debugging(
                        f"  Wrong rank penalty chunk {cid}: expected={expected_rank}, got={chunk_rank}, penalty=0.75x"
                    )
                elif chunk_role != expected_role:
                    score_multiplier = 0.85

                adjusted_scores[cid] = score * score_multiplier
            else:
                adjusted_scores[cid] = score

        ranked = sorted(adjusted_scores.items(), key=lambda x: x[1], reverse=True)
        top = _select_with_article_cap(ranked, chunks, top_k, max_per_article=2)
        perfect_matches = sum(
            1 for cid, _ in top if cid < len(chunks)
            and chunks[cid]["meta"].get("role") == expected_role
            and chunks[cid]["meta"].get("rank") == expected_rank
        )
        role_matches = sum(
            1 for cid, _ in top if cid < len(chunks)
            and chunks[cid]["meta"].get("role") == expected_role
        )
        rag_logger.step_debugging(
            f"Filtering results: Perfect={perfect_matches}, Role={role_matches}, Total={len(top)}"
        )
    else:
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top = _select_with_article_cap(ranked, chunks, top_k, max_per_article=2)

    # "Điều 45 quy định gì?" / "X là gì?" name their own answer: put it first.
    referenced = pinned_ids(q_norm, chunks)[:top_k]
    if referenced:
        best = max((sc for _, sc in top), default=1.0)
        pinned = [(cid, best * (1.5 - 0.01 * pos)) for pos, cid in enumerate(referenced)]
        top = (pinned + [entry for entry in top if entry[0] not in set(referenced)])[:top_k]

    items = []
    for i, final_sc in top:
        if i < len(chunks):
            item = dict(chunks[i])
            item["rrf_score"] = float(final_sc)
            item["_hybrid_signals"] = {
                "rrf_score": float(final_sc),
                "faiss_score": float(fa_map.get(i, 0.0)),
                "bm25_score": float(bm_map.get(i, 0.0)),
                "faiss_rank": fa_ranks.get(i),
                "bm25_rank": bm_ranks.get(i),
            }
            items.append(item)
    t3 = time.perf_counter()

    rag_debugger.breakpoint(
        "hybrid_fusion", session_id=session_id,
        faiss_results=dict(list(fa_map.items())[:5]),
        bm25_results=dict(list(bm_map.items())[:5]),
        final_scores=dict(top), fusion_alpha=alpha,
        bm25_boost=bm25_boost, total_candidates=len(ids),
    )

    titles = [(i, nice_title(chunks[i]["meta"]["source"])) for i, _ in top if i < len(chunks)]
    rag_logger.retrieval_performance(
        f"hybrid_selected={[(i, round(sc, 4)) for i, sc in top]} | titles={titles}"
    )
    rag_logger.timing_benchmark(
        f"Retrieval timing - embed={embed_time:.3f}s bm25={bm25_time:.3f}s total={t3 - t0:.3f}s"
    )

    rag_logger.track_metric("retrieval_time", t3 - t0, "performance")
    rag_logger.track_metric("embedding_time", embed_time, "performance")
    rag_logger.track_metric("bm25_time", bm25_time, "performance")
    rag_logger.track_metric("chunks_retrieved", len(items), "retrieval")

    return items


def retrieval_with_fusion(
    query, index, bm25, chunks, emb_model,
    top_k=5, pool=None, alpha=None, bm25_boost=None, session_id=None,
    query_embedding=None,
):
    """Wrapper for hybrid search with optional RAG Fusion."""
    _cfg = get_config()

    if not _cfg.USE_RAG_FUSION:
        return hybrid_search(
            query, index, bm25, chunks, emb_model,
            top_k=top_k, pool=pool, alpha=alpha,
            bm25_boost=bm25_boost, session_id=session_id,
            query_embedding=query_embedding,
        )

    def _hybrid_search_with_overrides(
        variant_query, index, bm25, chunks, emb_model,
        top_k=5, pool=None, session_id=None,
    ):
        return hybrid_search(
            variant_query, index, bm25, chunks, emb_model,
            top_k=top_k, pool=pool, alpha=alpha,
            bm25_boost=bm25_boost, session_id=session_id,
        )

    rag_logger.info("RAG_FUSION", "RAG Fusion enabled, generating query variants...")

    llm = None
    if _cfg.USE_LLM_QUERY_EXPANSION:
        try:
            from core.model_initializer import load_llm
            llm = load_llm()
        except Exception as e:
            rag_logger.warning("RAG_FUSION", f"LLM not available for query expansion: {e}")

    results = rag_fusion_search(
        query=query, hybrid_search_fn=_hybrid_search_with_overrides,
        index=index, bm25=bm25, chunks=chunks, emb_model=emb_model,
        llm=llm, top_k=top_k, rrf_k=_cfg.RRF_K,
        use_llm=_cfg.USE_LLM_QUERY_EXPANSION and llm is not None,
        max_variants=_cfg.MAX_QUERY_VARIANTS, session_id=session_id,
        rag_logger=rag_logger
    )

    rag_logger.info("RAG_FUSION", f"RAG Fusion returned {len(results)} documents")

    rag_debugger.breakpoint(
        "rag_fusion", session_id=session_id, query=query,
        use_llm=_cfg.USE_LLM_QUERY_EXPANSION and llm is not None,
        max_variants=_cfg.MAX_QUERY_VARIANTS, rrf_k=_cfg.RRF_K,
        results_count=len(results),
        top_rrf_scores=[r.get("rrf_score", 0) for r in results[:5]] if results else []
    )

    return results


def rerank_passages(query, passages, top_k=5, session_id=None, min_score=None):
    """Rerank passages with threshold filtering using cross-encoder model with batching.

    Copies passage dicts before mutating rerank_score / low_confidence so
    concurrent requests reranking shared chunk lists in the same worker
    process can't corrupt each other's scores (in-worker race fix).
    """
    from core.model_initializer import load_reranker

    rag_logger.start_timer("reranking")
    rr = load_reranker()
    _cfg = get_config()

    if rr is None or not passages:
        rag_logger.info(
            "RERANK",
            f"Bỏ qua reranking: reranker_exists={rr is not None}, passages_count={len(passages) if passages else 0}",
        )
        return [dict(p) for p in passages[:top_k]]

    passages = [dict(p) for p in passages]

    batch_size = _cfg.RERANKER_BATCH_SIZE
    if min_score is None:
        min_score = _cfg.RERANKER_MIN_SCORE

    from core.cache import get_rerank_cache
    rerank_cache = get_rerank_cache()

    from core.chunking import get_chunk_rerank_text

    use_contextual_rerank = _cfg.CONTEXTUAL_RERANKING_ENABLED
    doc_texts = [get_chunk_rerank_text(p, use_contextual_rerank) for p in passages]
    _rr_model_id = None
    if getattr(rerank_cache, "supports_model_id", False):
        import core.model_initializer as _mi
        _rr_model_id = getattr(_mi, "get_current_reranker_path", lambda: "")()
    if _rr_model_id is not None:
        cached_scores = rerank_cache.batch_get(query, doc_texts, model_id=_rr_model_id)
    else:
        cached_scores = rerank_cache.batch_get(query, doc_texts)

    uncached_indices = [i for i in range(len(passages)) if i not in cached_scores]
    cache_hits = len(cached_scores)
    cache_misses = len(uncached_indices)
    rag_logger.step_debugging(f"Rerank cache: {cache_hits} hits, {cache_misses} misses")

    if uncached_indices:
        uncached_pairs = [
            (query, get_chunk_rerank_text(passages[i], use_contextual_rerank))
            for i in uncached_indices
        ]
        all_uncached_scores = []
        for batch_start in range(0, len(uncached_pairs), batch_size):
            batch_end = min(batch_start + batch_size, len(uncached_pairs))
            batch_pairs = uncached_pairs[batch_start:batch_end]
            batch_scores = rr.compute_score(batch_pairs, normalize=True)
            if isinstance(batch_scores, (int, float)):
                all_uncached_scores.append(batch_scores)
            else:
                all_uncached_scores.extend(batch_scores)

        uncached_texts = [
            get_chunk_rerank_text(passages[i], use_contextual_rerank)
            for i in uncached_indices
        ]
        if _rr_model_id is not None:
            rerank_cache.batch_put(
                query, uncached_texts, all_uncached_scores, model_id=_rr_model_id
            )
        else:
            rerank_cache.batch_put(query, uncached_texts, all_uncached_scores)

        for idx, score in zip(uncached_indices, all_uncached_scores):
            cached_scores[idx] = score

    scores = [cached_scores.get(i, 0.0) for i in range(len(passages))]
    for p, s in zip(passages, scores):
        p["rerank_score"] = s

    min_passages = _cfg.RERANKER_MIN_PASSAGES
    filtered_passages = [p for p in passages if p.get("rerank_score", 0) >= min_score]
    sorted_all = sorted(passages, key=lambda p: p.get("rerank_score", 0), reverse=True)

    if len(filtered_passages) < min_passages:
        filtered_passages = sorted_all[:max(min_passages, len(filtered_passages))]
        rag_logger.info(
            "RERANK",
            f"Expanded to {len(filtered_passages)} passages (min_passages={min_passages}, top_score={sorted_all[0].get('rerank_score', 0):.3f})",
        )

    # Low-confidence guard: when best passage scores below threshold,
    # mark all passages so LLM prompt can warn about weak context
    LOW_CONFIDENCE_THRESHOLD = 0.35
    if sorted_all and sorted_all[0].get("rerank_score", 0) < LOW_CONFIDENCE_THRESHOLD:
        rag_logger.warning(
            "RERANK",
            f"Low-confidence retrieval: best_score={sorted_all[0].get('rerank_score', 0):.3f} < {LOW_CONFIDENCE_THRESHOLD}",
        )
        for p in filtered_passages:
            p["low_confidence"] = True

    # Title-match boost: when query contains school-type keywords,
    # boost passages whose article title matches to improve relevance ordering
    _SCHOOL_KEYWORDS = [
        "học viện", "đại học", "cao đẳng", "trung cấp", "sĩ quan",
        "quân khu", "quân đoàn", "quốc phòng",
    ]
    query_lower = query.lower()
    for p in filtered_passages:
        title = p.get("meta", {}).get("article_title", "").lower()
        for kw in _SCHOOL_KEYWORDS:
            if kw in query_lower and kw in title:
                old_score = p.get("rerank_score", 0)
                p["rerank_score"] = min(1.0, old_score * 1.12)
                rag_logger.step_debugging(
                    f"Title boost: '{kw}' matched in Art.{p.get('meta', {}).get('article_number', '?')} "
                    f"({old_score:.3f} → {p['rerank_score']:.3f})"
                )
                break

    out = sorted(filtered_passages, key=lambda p: p.get("rerank_score", 0), reverse=True)[:top_k]

    # Removed content-aware dedup by article_number to prevent removing valid context

    rerank_time = rag_logger.end_timer("reranking", log_result=False)

    preview = [
        (nice_title(p["meta"]["source"]), round(p.get("rerank_score", 0), 3))
        for p in out[:min(5, len(out))]
    ]
    rag_logger.retrieval_performance(f"Rerank preview: {preview}")
    rag_logger.timing_benchmark(f"Reranking time: {rerank_time:.3f}s (batch_size={batch_size})")

    rag_debugger.breakpoint(
        "reranking", session_id=session_id, query=query,
        input_passages_count=len(passages), output_passages_count=len(out),
        reranking_time=rerank_time, reranker_model="FlagEmbedding",
        top_scores=scores[:5] if len(scores) >= 5 else scores,
        score_improvement=max(scores) - min(scores) if scores else 0,
        rerank_preview=preview[:3], batch_size=batch_size,
    )

    rag_logger.track_metric("rerank_time", rerank_time, "performance")
    rag_logger.track_metric("passages_reranked", len(passages), "retrieval")

    return out


def try_canonical_answer(q_text: str, emb_model, threshold=0.85, query_embedding=None):
    """Wrapper for core try_canonical_answer."""
    cfg = get_config()
    return core_try_canonical_answer(
        q_text, emb_model, cfg.CANON_QA, threshold, query_embedding=query_embedding
    )


def decompose_query(llm, q):
    """Wrapper for core decompose_query with rag_logger."""
    return core_decompose_query(llm, q, rag_logger)
