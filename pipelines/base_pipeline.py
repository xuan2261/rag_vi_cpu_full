"""
Base pipeline utilities for RAG execution.

Provides common RAG pipeline logic used by all specialized pipelines.
"""

import logging
import time
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def execute_rag_pipeline(
    query: str,
    kb_name: str,
    template_name: str,
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    Execute standard RAG pipeline with configurable parameters.

    Args:
        query: User query
        kb_name: Knowledge base name
        template_name: Prompt template to use
        history: Conversation history
        search_config: Search parameters (alpha, top_k, use_rerank)
        **kwargs: Additional arguments

    Returns:
        Dict with response, citations, metrics
    """
    from routes.state import get_app_state
    from core.prompt_manager import get_prompt_manager

    state = get_app_state()
    prompt_manager = get_prompt_manager()

    # Default search config
    config = search_config or {}
    alpha = config.get("alpha", 0.75)
    top_k = config.get("top_k", 5)
    use_rerank = config.get("use_rerank", True)

    # Get index and models
    index, chunks, bm25 = state.get_index(kb_name)
    emb_model = state.get_emb()
    llm = state.get_llm()

    # Hybrid search
    search_start = time.perf_counter()
    fetch_k = top_k * 2 if use_rerank else top_k

    results = state.hybrid_search(
        query,
        index,
        bm25,
        chunks,
        emb_model,
        top_k=fetch_k,
        pool=state.hybrid_pool,
        alpha=alpha,
    )

    # Rerank if enabled
    if use_rerank and results:
        results = state.rerank_passages(query, results, top_k=top_k)
        results = state.reorder_context(results)
    else:
        results = results[:top_k]

    retrieval_time = time.perf_counter() - search_start

    # Format context
    context = state.format_context(results)

    # Get and render template
    template = prompt_manager.get_template(template_name)

    render_kwargs = {"context": context, "question": query}
    if history:
        render_kwargs["history"] = history

    rendered = template.render(**render_kwargs)

    # Generate response
    gen_start = time.perf_counter()
    out = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": rendered["system"]},
            {"role": "user", "content": rendered["user"]},
        ],
        temperature=0.1,
        max_tokens=1200,
        top_p=0.9,
        repeat_penalty=1.05,
    )
    generation_time = time.perf_counter() - gen_start

    response = out["choices"][0]["message"]["content"] or ""
    response = state.clean_response_text(response)

    # Build citations
    citations: List[Dict[str, Any]] = []
    for i, r in enumerate(results):
        meta = r.get("meta", {})
        citations.append(
            {
                "source": meta.get("source", "unknown"),
                "title": state.nice_title(meta.get("source", "")),
                "article": meta.get("article", ""),
                "citation_number": i + 1,
                "score": r.get("score", 0),
            }
        )

    return {
        "response": response,
        "citations": citations,
        "metrics": {
            "retrieval_time": retrieval_time,
            "generation_time": generation_time,
            "context_length": len(context),
            "results_count": len(results),
        },
    }
