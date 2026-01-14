"""Definition queries pipeline."""

from typing import Any, Dict

from pipelines.base_pipeline import execute_rag_pipeline


def definition_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_default",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    Pipeline for definition/concept questions.

    Features:
    - Higher alpha (0.85) for semantic understanding of concepts
    - Lower top_k (4) as definitions are usually concise
    - Uses default template as definitions don't need special format
    """
    config = search_config or {"alpha": 0.85, "top_k": 4, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs,
    )
