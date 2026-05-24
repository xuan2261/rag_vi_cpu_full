"""
Semantic Router for directing queries to appropriate pipelines.

Routes queries based on intent classification to specialized pipelines
with optimized search parameters.
"""

import logging
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from core.intent_classifier import ClassificationResult, get_intent_classifier

logger = logging.getLogger(__name__)


@dataclass
class RouteResult:
    """Result from semantic routing."""

    intent: str
    confidence: float
    pipeline_name: str
    response: str
    citations: List[Dict[str, Any]]
    session_id: Optional[str]
    metadata: Dict[str, Any] = field(default_factory=dict)


class SemanticRouter:
    """
    Routes queries to specialized pipelines based on intent.

    Usage:
        router = SemanticRouter()
        result = router.route(query="Dieu 15 la gi?", session_id="abc")
    """

    def __init__(self):
        self.classifier = get_intent_classifier()
        self.pipelines: Dict[str, Callable] = {}
        self._register_default_pipelines()

    def _register_default_pipelines(self) -> None:
        """Register default pipeline handlers."""
        try:
            from pipelines import (
                comparison_pipeline,
                definition_pipeline,
                general_pipeline,
                legal_pipeline,
                technical_pipeline,
            )

            self.pipelines = {
                "legal": legal_pipeline,
                "technical": technical_pipeline,
                "comparison": comparison_pipeline,
                "definition": definition_pipeline,
                "general": general_pipeline,
            }
            logger.info(f"Registered {len(self.pipelines)} pipelines")
        except ImportError as e:
            logger.warning(f"Could not import pipelines: {e}")
            # Will be registered lazily when first used
            self.pipelines = {}

    def register_pipeline(self, name: str, handler: Callable) -> None:
        """Register a custom pipeline handler."""
        self.pipelines[name] = handler
        logger.info(f"Registered custom pipeline: {name}")

    def route(
        self,
        query: str,
        session_id: Optional[str] = None,
        kb_name: str = "default",
        **kwargs,
    ) -> RouteResult:
        """
        Route query to appropriate pipeline.

        Args:
            query: User query
            session_id: Session ID for conversation memory
            kb_name: Knowledge base to search
            **kwargs: Additional arguments for pipeline

        Returns:
            RouteResult with response and metadata
        """
        start_time = time.perf_counter()

        # Step 1: Classify intent
        classification = self.classifier.classify(query)
        logger.info(
            f"Intent: {classification.intent} "
            f"(conf={classification.confidence:.2f}, "
            f"keywords={classification.matched_keywords})"
        )

        # Step 2: Get conversation history if session provided
        history = ""
        session = None
        if session_id:
            try:
                from core.conversation_memory import get_conversation_manager

                conv_manager = get_conversation_manager()
                session = conv_manager.get_or_create_session(session_id)
                history = session.get_context(max_turns=5)
            except Exception as e:
                logger.warning(f"Could not get conversation history: {e}")

        # Step 3: Determine template
        template_name = classification.prompt_template
        if history:
            template_name = "qa_with_history"

        # Step 4: Get pipeline handler
        pipeline_name = classification.pipeline
        pipeline = self.pipelines.get(pipeline_name)

        if pipeline is None:
            logger.warning(f"Pipeline '{pipeline_name}' not found, using general")
            pipeline = self.pipelines.get("general")
            pipeline_name = "general"

        if pipeline is None:
            # Fallback: lazy import general pipeline
            try:
                from pipelines.general_pipeline import general_pipeline

                pipeline = general_pipeline
                self.pipelines["general"] = general_pipeline
            except ImportError:
                logger.error("Could not import general_pipeline")
                return RouteResult(
                    intent=classification.intent,
                    confidence=classification.confidence,
                    pipeline_name="error",
                    response="Loi: Khong tim thay pipeline xu ly",
                    citations=[],
                    session_id=session.session_id if session else None,
                    metadata={"error": "Pipeline not found"},
                )

        # Step 5: Execute pipeline
        try:
            result = pipeline(
                query=query,
                kb_name=kb_name,
                template_name=template_name,
                history=history,
                search_config=classification.search_config,
                **kwargs,
            )

            # Step 6: Save to conversation memory
            if session and result.get("response"):
                session.add_exchange(query, result["response"])

            routing_time = time.perf_counter() - start_time

            return RouteResult(
                intent=classification.intent,
                confidence=classification.confidence,
                pipeline_name=pipeline_name,
                response=result.get("response", ""),
                citations=result.get("citations", []),
                session_id=session.session_id if session else None,
                metadata={
                    "matched_keywords": classification.matched_keywords,
                    "template_used": template_name,
                    "search_config": classification.search_config,
                    "routing_time": routing_time,
                    "pipeline_metrics": result.get("metrics", {}),
                },
            )

        except Exception as e:
            correlation_id = uuid.uuid4().hex[:12]
            logger.error(
                f"Pipeline {pipeline_name} failed [cid={correlation_id}]: {e}",
                exc_info=True,
            )
            return RouteResult(
                intent=classification.intent,
                confidence=classification.confidence,
                pipeline_name=pipeline_name,
                response="Có lỗi khi xử lý câu hỏi của bạn. Vui lòng thử lại sau.",
                citations=[],
                session_id=session.session_id if session else None,
                metadata={"error": True, "correlation_id": correlation_id},
            )

    def classify_only(self, query: str) -> ClassificationResult:
        """Classify query without executing pipeline."""
        return self.classifier.classify(query)

    def get_stats(self) -> Dict[str, Any]:
        """Get router statistics."""
        stats = {
            "registered_pipelines": list(self.pipelines.keys()),
            "intents": self.classifier.list_intents(),
        }
        try:
            from core.conversation_memory import get_conversation_manager

            conv_manager = get_conversation_manager()
            stats["conversation_stats"] = conv_manager.get_stats()
        except Exception:
            logger.debug("Non-critical: failed to get conversation stats", exc_info=True)
            stats["conversation_stats"] = {}
        return stats

    def reload_config(self) -> None:
        """Reload intent classifier config."""
        self.classifier.reload()
        logger.info("Semantic router config reloaded")


# Singleton instance with thread safety
_router: Optional[SemanticRouter] = None
_router_lock = threading.Lock()


def get_semantic_router() -> SemanticRouter:
    """Get or create singleton SemanticRouter (thread-safe)."""
    global _router
    if _router is None:
        with _router_lock:
            if _router is None:
                _router = SemanticRouter()
    return _router


def reset_semantic_router() -> None:
    """Reset singleton for testing purposes (thread-safe)."""
    global _router
    with _router_lock:
        _router = None
