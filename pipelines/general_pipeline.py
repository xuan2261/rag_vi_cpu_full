"""General purpose pipeline - default fallback for unclassified queries."""

from typing import Any, Dict

from pipelines.base_pipeline import execute_rag_pipeline


def general_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_default",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    Default pipeline for general queries.

    Uses balanced search parameters suitable for most queries.
    """
    config = search_config or {"alpha": 0.75, "top_k": 5, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs,
    )
