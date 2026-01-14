"""Legal document pipeline with citation focus."""

from typing import Any, Dict

from pipelines.base_pipeline import execute_rag_pipeline


def legal_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_legal",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    Pipeline optimized for legal document queries.

    Features:
    - More keyword-focused search (lower alpha = 0.7)
    - Higher top_k for comprehensive coverage of legal citations
    - Uses qa_legal template for proper citation format
    """
    config = search_config or {"alpha": 0.7, "top_k": 8, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs,
    )
