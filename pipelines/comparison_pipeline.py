"""Comparison queries pipeline."""

from typing import Any, Dict

from pipelines.base_pipeline import execute_rag_pipeline


def comparison_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_comparison",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    Pipeline for comparison questions.

    Features:
    - Higher top_k (10) to retrieve info about both entities
    - Balanced alpha for mixed keyword/semantic matching
    - Uses qa_comparison template for structured comparison output
    """
    config = search_config or {"alpha": 0.75, "top_k": 10, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs,
    )
