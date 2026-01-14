# Phase 4: Semantic Router

## Context Links
- [Brainstorm Report](../reports/brainstorm-260114-0654-rag-upgrade-implementation-plan.md)
- [Phase 1: Prompt Templates](./phase-01-prompt-templates.md) - Prerequisite
- [Phase 2: Conversation Memory](./phase-02-conversation-memory-integration.md) - Prerequisite
- [routes/ask.py](../../routes/ask.py) - Main endpoint to integrate

## Overview

| Field | Value |
|-------|-------|
| Priority | P3 |
| Status | completed |
| Effort | 4 days |
| Description | Intent classification va routing den specialized pipelines |

## Key Insights

1. **Depends on Phase 1 & 2:** Uses PromptManager and ConversationManager

2. **Intent types needed:**
   - `legal` - Cau hoi phap luat (dieu, khoan, luat, nghi dinh)
   - `technical` - Cau hoi ky thuat (thiet bi, quy trinh, van hanh)
   - `comparison` - So sanh 2+ doi tuong
   - `definition` - Hoi dinh nghia, khai niem
   - `general` - Default fallback

3. **Pipeline per intent:** Each intent has specialized:
   - Search parameters (alpha, top_k)
   - Prompt template
   - Post-processing

4. **Classification approach:** Keyword matching + optional embedding similarity

## Requirements

### Functional
- FR-1: Classify user query into predefined intents
- FR-2: Route to appropriate pipeline based on intent
- FR-3: Each pipeline uses optimized search parameters
- FR-4: Support registering custom pipelines
- FR-5: Return intent and confidence in response

### Non-Functional
- NFR-1: Classification < 50ms
- NFR-2: Configurable via YAML
- NFR-3: Fallback to general pipeline on errors

## Architecture

```
config/
└── intents.yaml          # Intent definitions

core/
├── intent_classifier.py  # Intent classification
└── semantic_router.py    # Query routing

pipelines/
├── __init__.py
├── base_pipeline.py      # Base class
├── legal_pipeline.py
├── technical_pipeline.py
├── comparison_pipeline.py
├── definition_pipeline.py
└── general_pipeline.py
```

```
Flow:
Query -> IntentClassifier.classify() -> ClassificationResult
                                             |
                                             v
                               SemanticRouter.route(query, intent)
                                             |
                    +------------------------+------------------------+
                    |            |           |           |            |
              LegalPipeline  TechnicalPipeline  ComparisonPipeline  GeneralPipeline
                    |            |           |           |            |
                    +------------+-----------+-----------+------------+
                                             |
                                             v
                                      RouteResult
```

## Related Code Files

### Files to Create
| File | LOC | Purpose |
|------|-----|---------|
| `config/intents.yaml` | 80 | Intent definitions |
| `core/intent_classifier.py` | 120 | Classification logic |
| `core/semantic_router.py` | 150 | Routing logic |
| `pipelines/__init__.py` | 20 | Package exports |
| `pipelines/base_pipeline.py` | 50 | Base class |
| `pipelines/legal_pipeline.py` | 60 | Legal domain |
| `pipelines/technical_pipeline.py` | 60 | Technical domain |
| `pipelines/comparison_pipeline.py` | 60 | Comparison queries |
| `pipelines/definition_pipeline.py` | 50 | Definition queries |
| `pipelines/general_pipeline.py` | 50 | Default fallback |

### Files to Modify
| File | Changes |
|------|---------|
| `routes/ask.py` | Use SemanticRouter instead of direct LLM call |
| `routes/state.py` | Add semantic_router getter/setter |
| `prompts/templates.yaml` | Add domain-specific templates |

## Implementation Steps

### Step 1: Create config/intents.yaml (30 min)

```yaml
# config/intents.yaml
version: "1.0"

intents:
  legal:
    name: "Cau hoi phap luat"
    description: "Hoi ve dieu luat, quy dinh, nghi dinh"
    keywords:
      - "dieu"
      - "khoan"
      - "luat"
      - "nghi dinh"
      - "thong tu"
      - "quy dinh"
      - "xu phat"
      - "hinh phat"
      - "vi pham"
      - "quyet dinh"
      - "van ban"
    examples:
      - "Dieu 15 quy dinh gi?"
      - "Luat Hai quan co bao nhieu dieu?"
      - "Hinh phat cho vi pham nay la gi?"
    pipeline: "legal"
    prompt_template: "qa_legal"
    search_config:
      alpha: 0.7          # More keyword-focused
      top_k: 8
      use_rerank: true

  technical:
    name: "Cau hoi ky thuat"
    description: "Hoi ve thiet bi, quy trinh ky thuat"
    keywords:
      - "thiet bi"
      - "may moc"
      - "quy trinh"
      - "ky thuat"
      - "van hanh"
      - "bao tri"
      - "sua chua"
      - "lap dat"
      - "thong so"
      - "radar"
      - "dong co"
      - "tau"
    examples:
      - "Cach van hanh radar?"
      - "Quy trinh bao tri dong co?"
      - "Thong so ky thuat cua tau X?"
    pipeline: "technical"
    prompt_template: "qa_technical"
    search_config:
      alpha: 0.8          # More semantic
      top_k: 6
      use_rerank: true

  comparison:
    name: "Cau hoi so sanh"
    description: "So sanh 2+ doi tuong"
    keywords:
      - "so sanh"
      - "khac nhau"
      - "giong nhau"
      - "hon"
      - "kem"
      - "tot hon"
      - "khac biet"
      - "tuong tu"
    examples:
      - "So sanh Dieu 15 va Dieu 16?"
      - "Khac nhau giua tau A va tau B?"
    pipeline: "comparison"
    prompt_template: "qa_comparison"
    search_config:
      alpha: 0.75
      top_k: 10           # Need more context for comparison
      use_rerank: true

  definition:
    name: "Cau hoi dinh nghia"
    description: "Hoi khai niem, dinh nghia"
    keywords:
      - "la gi"
      - "nghia la"
      - "dinh nghia"
      - "khai niem"
      - "giai thich"
      - "the nao"
    examples:
      - "Hai quan la gi?"
      - "The nao la tau chien?"
    pipeline: "definition"
    prompt_template: "qa_default"
    search_config:
      alpha: 0.85         # More semantic for concepts
      top_k: 4
      use_rerank: true

  general:
    name: "Cau hoi chung"
    description: "Cac cau hoi khac"
    keywords: []
    examples: []
    pipeline: "general"
    prompt_template: "qa_default"
    search_config:
      alpha: 0.75
      top_k: 5
      use_rerank: true

routing:
  default_intent: "general"
  confidence_threshold: 0.3
  use_embedding_classification: false  # Future: enable for better accuracy
```

### Step 2: Create intent_classifier.py (60 min)

```python
# core/intent_classifier.py
"""
Intent Classification for Semantic Router.
Uses keyword matching for intent detection.
"""

import yaml
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
import logging
import re

logger = logging.getLogger(__name__)


@dataclass
class Intent:
    """Intent definition."""
    name: str
    display_name: str
    description: str
    keywords: List[str]
    examples: List[str]
    pipeline: str
    prompt_template: str
    search_config: Dict[str, Any]


@dataclass
class ClassificationResult:
    """Result of intent classification."""
    intent: str
    confidence: float
    matched_keywords: List[str]
    pipeline: str
    prompt_template: str
    search_config: Dict[str, Any]


class IntentClassifier:
    """
    Classifies user queries into predefined intents.
    Uses keyword matching approach.
    """

    def __init__(self, config_path: str = "config/intents.yaml"):
        self.config_path = Path(config_path)
        self.intents: Dict[str, Intent] = {}
        self.default_intent = "general"
        self.confidence_threshold = 0.3
        self._load_config()

    def _load_config(self) -> None:
        """Load intent definitions from YAML."""
        try:
            if not self.config_path.exists():
                logger.warning(f"Intents config not found: {self.config_path}")
                self._create_default_intents()
                return

            with open(self.config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)

            for name, config in data.get("intents", {}).items():
                self.intents[name] = Intent(
                    name=name,
                    display_name=config.get("name", name),
                    description=config.get("description", ""),
                    keywords=config.get("keywords", []),
                    examples=config.get("examples", []),
                    pipeline=config.get("pipeline", "general"),
                    prompt_template=config.get("prompt_template", "qa_default"),
                    search_config=config.get("search_config", {
                        "alpha": 0.75,
                        "top_k": 5,
                        "use_rerank": True
                    })
                )

            routing = data.get("routing", {})
            self.default_intent = routing.get("default_intent", "general")
            self.confidence_threshold = routing.get("confidence_threshold", 0.3)

            logger.info(f"Loaded {len(self.intents)} intents from {self.config_path}")

        except Exception as e:
            logger.error(f"Failed to load intents config: {e}")
            self._create_default_intents()

    def _create_default_intents(self) -> None:
        """Create minimal default intents."""
        self.intents["general"] = Intent(
            name="general",
            display_name="General",
            description="Default intent",
            keywords=[],
            examples=[],
            pipeline="general",
            prompt_template="qa_default",
            search_config={"alpha": 0.75, "top_k": 5, "use_rerank": True}
        )
        logger.info("Created default intents")

    def classify(self, query: str) -> ClassificationResult:
        """
        Classify query into an intent.

        Args:
            query: User query

        Returns:
            ClassificationResult with intent and confidence
        """
        query_lower = self._normalize_query(query)
        scores: Dict[str, Tuple[float, List[str]]] = {}

        for name, intent in self.intents.items():
            if not intent.keywords:
                scores[name] = (0.0, [])
                continue

            score, matched = self._calculate_keyword_score(query_lower, intent.keywords)
            scores[name] = (score, matched)

        # Find best match
        best_intent = max(scores.keys(), key=lambda k: scores[k][0])
        best_score, matched_keywords = scores[best_intent]

        # Check threshold
        if best_score < self.confidence_threshold:
            best_intent = self.default_intent
            matched_keywords = []
            best_score = 0.0

        intent = self.intents.get(best_intent, self.intents[self.default_intent])

        result = ClassificationResult(
            intent=best_intent,
            confidence=best_score,
            matched_keywords=matched_keywords,
            pipeline=intent.pipeline,
            prompt_template=intent.prompt_template,
            search_config=intent.search_config
        )

        logger.debug(f"Classified '{query[:50]}...' as {best_intent} (conf={best_score:.2f})")
        return result

    def _normalize_query(self, query: str) -> str:
        """Normalize query for matching."""
        # Remove diacritics for matching (optional)
        query = query.lower().strip()
        # Remove extra whitespace
        query = re.sub(r'\s+', ' ', query)
        return query

    def _calculate_keyword_score(
        self,
        query: str,
        keywords: List[str]
    ) -> Tuple[float, List[str]]:
        """Calculate keyword match score."""
        if not keywords:
            return 0.0, []

        matched = []
        for kw in keywords:
            kw_lower = kw.lower()
            # Check for word boundary match
            if re.search(rf'\b{re.escape(kw_lower)}\b', query) or kw_lower in query:
                matched.append(kw)

        # Score: ratio of matched keywords + bonus for multiple matches
        base_score = len(matched) / len(keywords)
        # Bonus for having 2+ matches (indicates stronger signal)
        bonus = min(0.2, len(matched) * 0.05) if len(matched) >= 2 else 0

        return min(1.0, base_score + bonus), matched

    def get_intent(self, name: str) -> Optional[Intent]:
        """Get intent by name."""
        return self.intents.get(name)

    def list_intents(self) -> Dict[str, str]:
        """List all intents with descriptions."""
        return {name: intent.description for name, intent in self.intents.items()}

    def reload(self) -> None:
        """Reload intents from config file."""
        self.intents.clear()
        self._load_config()
        logger.info("Intents reloaded")


# Singleton
_classifier: Optional[IntentClassifier] = None


def get_intent_classifier() -> IntentClassifier:
    """Get or create singleton IntentClassifier."""
    global _classifier
    if _classifier is None:
        _classifier = IntentClassifier()
    return _classifier
```

### Step 3: Create semantic_router.py (90 min)

```python
# core/semantic_router.py
"""
Semantic Router for directing queries to appropriate pipelines.
"""

from typing import Callable, Dict, Optional, Any
from dataclasses import dataclass, field
import logging
import time

from core.intent_classifier import get_intent_classifier, ClassificationResult
from core.prompt_manager import get_prompt_manager
from core.conversation_memory import get_conversation_manager

logger = logging.getLogger(__name__)


@dataclass
class RouteResult:
    """Result from semantic routing."""
    intent: str
    confidence: float
    pipeline_name: str
    response: str
    citations: list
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
        self.prompt_manager = get_prompt_manager()
        self.conversation_manager = get_conversation_manager()
        self.pipelines: Dict[str, Callable] = {}
        self._register_default_pipelines()

    def _register_default_pipelines(self) -> None:
        """Register default pipeline handlers."""
        try:
            from pipelines import (
                legal_pipeline,
                technical_pipeline,
                comparison_pipeline,
                definition_pipeline,
                general_pipeline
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
            # Register fallback
            from pipelines.general_pipeline import general_pipeline
            self.pipelines = {"general": general_pipeline}

    def register_pipeline(self, name: str, handler: Callable) -> None:
        """Register a custom pipeline handler."""
        self.pipelines[name] = handler
        logger.info(f"Registered custom pipeline: {name}")

    def route(
        self,
        query: str,
        session_id: Optional[str] = None,
        kb_name: str = "default",
        **kwargs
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

        # Step 2: Get conversation history
        history = ""
        session = None
        if session_id:
            session = self.conversation_manager.get_or_create_session(session_id)
            history = session.get_context(max_turns=5)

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

        # Step 5: Execute pipeline
        try:
            result = pipeline(
                query=query,
                kb_name=kb_name,
                template_name=template_name,
                history=history,
                search_config=classification.search_config,
                **kwargs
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
                    "pipeline_metrics": result.get("metrics", {})
                }
            )

        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
            return RouteResult(
                intent=classification.intent,
                confidence=classification.confidence,
                pipeline_name=pipeline_name,
                response=f"Loi xu ly: {str(e)}",
                citations=[],
                session_id=session.session_id if session else None,
                metadata={"error": str(e)}
            )

    def get_stats(self) -> Dict[str, Any]:
        """Get router statistics."""
        return {
            "registered_pipelines": list(self.pipelines.keys()),
            "intents": self.classifier.list_intents(),
            "conversation_stats": self.conversation_manager.get_stats()
        }


# Singleton
_router: Optional[SemanticRouter] = None


def get_semantic_router() -> SemanticRouter:
    """Get or create singleton SemanticRouter."""
    global _router
    if _router is None:
        _router = SemanticRouter()
    return _router
```

### Step 4: Create pipelines package (60 min)

```python
# pipelines/__init__.py
"""
Specialized pipelines for different query types.
"""

from .general_pipeline import general_pipeline
from .legal_pipeline import legal_pipeline
from .technical_pipeline import technical_pipeline
from .comparison_pipeline import comparison_pipeline
from .definition_pipeline import definition_pipeline

__all__ = [
    "general_pipeline",
    "legal_pipeline",
    "technical_pipeline",
    "comparison_pipeline",
    "definition_pipeline",
]
```

```python
# pipelines/base_pipeline.py
"""Base pipeline utilities."""

from typing import Dict, Any, List
from routes.state import get_app_state
from core.prompt_manager import get_prompt_manager


def execute_rag_pipeline(
    query: str,
    kb_name: str,
    template_name: str,
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Execute standard RAG pipeline with configurable parameters.

    Args:
        query: User query
        kb_name: Knowledge base name
        template_name: Prompt template to use
        history: Conversation history
        search_config: Search parameters (alpha, top_k, use_rerank)

    Returns:
        Dict with response, citations, metrics
    """
    import time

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
    start = time.perf_counter()
    fetch_k = top_k * 2 if use_rerank else top_k

    results = state.hybrid_search(
        query,
        index,
        bm25,
        chunks,
        emb_model,
        top_k=fetch_k,
        pool=state.hybrid_pool
    )

    # Rerank if enabled
    if use_rerank and results:
        results = state.rerank_passages(query, results, top_k=top_k)
        results = state.reorder_context(results)
    else:
        results = results[:top_k]

    retrieval_time = time.perf_counter() - start

    # Format context
    context = state.format_context(results)

    # Get and render template
    template = prompt_manager.get_template(template_name)
    rendered = template.render(
        context=context,
        question=query,
        history=history
    )

    # Generate response
    start = time.perf_counter()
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
    generation_time = time.perf_counter() - start

    response = out["choices"][0]["message"]["content"] or ""
    response = state.clean_response_text(response)

    # Build citations
    citations = []
    for i, r in enumerate(results):
        citations.append({
            "source": r.get("meta", {}).get("source", "unknown"),
            "title": state.nice_title(r.get("meta", {}).get("source", "")),
            "article": r.get("meta", {}).get("article", ""),
            "citation_number": i + 1,
            "score": r.get("score", 0)
        })

    return {
        "response": response,
        "citations": citations,
        "metrics": {
            "retrieval_time": retrieval_time,
            "generation_time": generation_time,
            "context_length": len(context),
            "results_count": len(results)
        }
    }
```

```python
# pipelines/general_pipeline.py
"""General purpose pipeline."""

from typing import Dict, Any
from pipelines.base_pipeline import execute_rag_pipeline


def general_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_default",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs
) -> Dict[str, Any]:
    """Default pipeline for general queries."""
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=search_config or {"alpha": 0.75, "top_k": 5, "use_rerank": True},
        **kwargs
    )
```

```python
# pipelines/legal_pipeline.py
"""Legal document pipeline with citation focus."""

from typing import Dict, Any
from pipelines.base_pipeline import execute_rag_pipeline


def legal_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_legal",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Pipeline optimized for legal document queries.
    - More keyword-focused search (lower alpha)
    - Higher top_k for comprehensive coverage
    - Uses qa_legal template for citation format
    """
    config = search_config or {"alpha": 0.7, "top_k": 8, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs
    )
```

```python
# pipelines/technical_pipeline.py
"""Technical documentation pipeline."""

from typing import Dict, Any
from pipelines.base_pipeline import execute_rag_pipeline


def technical_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_technical",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Pipeline for technical questions.
    - More semantic-focused search (higher alpha)
    - Moderate top_k
    """
    config = search_config or {"alpha": 0.8, "top_k": 6, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs
    )
```

```python
# pipelines/comparison_pipeline.py
"""Comparison queries pipeline."""

from typing import Dict, Any
from pipelines.base_pipeline import execute_rag_pipeline


def comparison_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_comparison",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Pipeline for comparison questions.
    - Higher top_k to get both entities being compared
    """
    config = search_config or {"alpha": 0.75, "top_k": 10, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs
    )
```

```python
# pipelines/definition_pipeline.py
"""Definition queries pipeline."""

from typing import Dict, Any
from pipelines.base_pipeline import execute_rag_pipeline


def definition_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_default",
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Pipeline for definition/concept questions.
    - Higher alpha for semantic understanding
    - Lower top_k (definitions usually concise)
    """
    config = search_config or {"alpha": 0.85, "top_k": 4, "use_rerank": True}
    return execute_rag_pipeline(
        query=query,
        kb_name=kb_name,
        template_name=template_name,
        history=history,
        search_config=config,
        **kwargs
    )
```

### Step 5: Add domain templates (30 min)

```yaml
# prompts/templates.yaml - Add new templates

  qa_legal:
    name: "Legal Q&A"
    description: "Template cho cau hoi phap luat"
    system: |
      Ban la chuyen gia phap luat quan su Viet Nam.
      Nhiem vu: Tra loi cau hoi phap ly voi trich dan chinh xac.
      Quy tac:
      - Trich dan chinh xac so dieu, khoan, diem
      - Ghi ro nguon van ban (Luat, Nghi dinh, Thong tu)
      - Giai thich ngan gon y nghia
    user: |
      [VAN BAN PHAP LUAT LIEN QUAN]
      {context}

      [CAU HOI PHAP LY]
      {question}

      [TRA LOI (kem trich dan)]
    variables:
      - context
      - question

  qa_technical:
    name: "Technical Q&A"
    description: "Template cho cau hoi ky thuat"
    system: |
      Ban la chuyen gia ky thuat hai quan.
      Nhiem vu: Giai thich van de ky thuat ro rang.
      Quy tac:
      - Giai thich tung buoc neu can
      - Su dung thuat ngu chuyen nganh kem giai thich
      - Co the dua vi du minh hoa
    user: |
      [TAI LIEU KY THUAT]
      {context}

      [CAU HOI]
      {question}

      [GIAI THICH]
    variables:
      - context
      - question

  qa_comparison:
    name: "Comparison Q&A"
    description: "Template cho cau hoi so sanh"
    system: |
      Ban la tro ly AI cua Hoc vien Hai quan.
      Nhiem vu: So sanh cac doi tuong duoc hoi.
      Quy tac:
      - Liet ke diem giong va khac
      - Trinh bay co cau truc (bang hoac danh sach)
      - Ket luan ngan gon
    user: |
      [THONG TIN THAM KHAO]
      {context}

      [CAU HOI SO SANH]
      {question}

      [PHAN TICH SO SANH]
    variables:
      - context
      - question
```

### Step 6: Integrate with ask.py (60 min)

```python
# routes/ask.py - Replace direct LLM call with SemanticRouter

from core.semantic_router import get_semantic_router

@router.post("/ask")
def api_ask(req: AskReq):
    state = get_app_state()
    rag_logger = state.rag_logger
    rag_debugger = state.rag_debugger

    debug_session_id = rag_debugger.start_session()
    request_start_time = time.perf_counter()

    try:
        # Use semantic router
        semantic_router = get_semantic_router()
        result = semantic_router.route(
            query=req.question,
            session_id=req.session_id,
            kb_name=req.kb
        )

        total_time = time.perf_counter() - request_start_time

        # Log intent classification
        rag_logger.info(
            "ASK",
            f"Intent: {result.intent} (conf={result.confidence:.2f}), "
            f"pipeline: {result.pipeline_name}"
        )

        # Build response
        response = {
            "answer": result.response,
            "citations": result.citations,
            "mode": "rag",
            "kb": req.kb,
            "session_id": result.session_id,
            "intent": {
                "name": result.intent,
                "confidence": result.confidence,
                "pipeline": result.pipeline_name
            },
            "metrics": {
                "total_time": total_time,
                **result.metadata.get("pipeline_metrics", {})
            }
        }

        rag_debugger.end_session(debug_session_id)
        return response

    except Exception as e:
        rag_logger.error("ASK", f"Error: {e}")
        rag_debugger.end_session(debug_session_id)
        raise HTTPException(status_code=500, detail=str(e))
```

### Step 7: Write tests (90 min)

```python
# tests/test_intent_classifier.py

import pytest
from core.intent_classifier import IntentClassifier, get_intent_classifier


class TestIntentClassifier:
    def test_classify_legal(self):
        classifier = IntentClassifier()
        result = classifier.classify("Dieu 15 quy dinh gi?")
        assert result.intent == "legal"
        assert result.confidence > 0.3
        assert "dieu" in [k.lower() for k in result.matched_keywords]

    def test_classify_technical(self):
        classifier = IntentClassifier()
        result = classifier.classify("Cach van hanh thiet bi radar?")
        assert result.intent == "technical"

    def test_classify_comparison(self):
        classifier = IntentClassifier()
        result = classifier.classify("So sanh tau A va tau B?")
        assert result.intent == "comparison"

    def test_classify_definition(self):
        classifier = IntentClassifier()
        result = classifier.classify("Hai quan la gi?")
        assert result.intent == "definition"

    def test_fallback_to_general(self):
        classifier = IntentClassifier()
        result = classifier.classify("xyz abc random text")
        assert result.intent == "general"

    def test_search_config_returned(self):
        classifier = IntentClassifier()
        result = classifier.classify("Dieu 15 la gi?")
        assert "alpha" in result.search_config
        assert "top_k" in result.search_config


# tests/test_semantic_router.py

import pytest
from unittest.mock import MagicMock, patch


class TestSemanticRouter:
    @patch('core.semantic_router.get_intent_classifier')
    @patch('core.semantic_router.get_prompt_manager')
    @patch('core.semantic_router.get_conversation_manager')
    def test_route_creates_result(self, mock_conv, mock_prompt, mock_classifier):
        # Setup mocks
        mock_classifier.return_value.classify.return_value = MagicMock(
            intent="legal",
            confidence=0.8,
            matched_keywords=["dieu"],
            pipeline="legal",
            prompt_template="qa_legal",
            search_config={"alpha": 0.7, "top_k": 8}
        )
        mock_conv.return_value.get_or_create_session.return_value = MagicMock(
            session_id="test-session",
            get_context=MagicMock(return_value="")
        )

        from core.semantic_router import SemanticRouter

        with patch.object(SemanticRouter, '_register_default_pipelines'):
            router = SemanticRouter()
            router.pipelines = {
                "legal": lambda **kwargs: {"response": "Test response", "citations": []}
            }

            result = router.route("Dieu 15 la gi?", session_id="test")

            assert result.intent == "legal"
            assert result.response == "Test response"
```

## Todo List

- [x] Create `config/` directory
- [x] Create `config/intents.yaml`
- [x] Create `core/intent_classifier.py`
- [x] Create `core/semantic_router.py`
- [x] Create `pipelines/` directory
- [x] Create `pipelines/__init__.py`
- [x] Create `pipelines/base_pipeline.py`
- [x] Create `pipelines/general_pipeline.py`
- [x] Create `pipelines/legal_pipeline.py`
- [x] Create `pipelines/technical_pipeline.py`
- [x] Create `pipelines/comparison_pipeline.py`
- [x] Create `pipelines/definition_pipeline.py`
- [x] Add domain templates to `prompts/templates.yaml`
- [x] Update `routes/ask.py` to use SemanticRouter
- [x] Update `routes/state.py` with semantic_router
- [x] Write tests for IntentClassifier
- [x] Write tests for SemanticRouter
- [x] Integration test: end-to-end routing
- [x] Test all intent classifications
- [ ] Performance benchmark (deferred to production)

## Success Criteria

1. **Intent classification works:** Different queries classified correctly
2. **Routing works:** Each intent routes to correct pipeline
3. **Pipeline optimization:** Legal queries use lower alpha, etc.
4. **Response includes intent:** API returns intent info
5. **Fallback works:** Unknown queries go to general pipeline
6. **Tests pass:** All tests pass
7. **Performance:** Routing adds < 50ms overhead

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Misclassification | Medium | Medium | Improve keywords, add examples |
| Pipeline errors | Low | High | Fallback to general on error |
| Config parsing errors | Low | Medium | Validate YAML, use defaults |
| Performance overhead | Low | Medium | Cache classification results |

## Security Considerations

- Config files are read-only from disk
- No code execution from config
- Pipeline selection based on predefined list

## Next Steps

After completing Phase 4:
1. Fine-tune classification with real user queries
2. Add embedding-based classification (optional)
3. A/B test pipeline effectiveness
4. Add analytics for intent distribution
