"""Technical documentation pipeline."""

from typing import Any, Dict

from pipelines.base_pipeline import execute_rag_pipeline


def technical_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_technical",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    Pipeline for technical questions.

    Features:
    - More semantic-focused search (higher alpha = 0.8)
    - Moderate top_k for focused technical answers
    - Uses qa_technical template for step-by-step explanations
    """
    config = search_config or {"alpha": 0.8, "top_k": 6, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs,
    )
