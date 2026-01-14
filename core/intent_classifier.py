"""
Intent Classification for Semantic Router.

Uses keyword matching for intent detection with configurable confidence threshold.
Thread-safe singleton implementation.
"""

import logging
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

logger = logging.getLogger(__name__)


@dataclass
class Intent:
    """Intent definition loaded from config."""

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

    Uses keyword matching approach with configurable threshold.
    Intents are loaded from YAML config file.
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
                    search_config=config.get(
                        "search_config",
                        {"alpha": 0.75, "top_k": 5, "use_rerank": True},
                    ),
                )

            routing = data.get("routing", {})
            self.default_intent = routing.get("default_intent", "general")
            self.confidence_threshold = routing.get("confidence_threshold", 0.3)

            logger.info(f"Loaded {len(self.intents)} intents from {self.config_path}")

        except Exception as e:
            logger.error(f"Failed to load intents config: {e}")
            self._create_default_intents()

    def _create_default_intents(self) -> None:
        """Create minimal default intents when config not found."""
        self.intents["general"] = Intent(
            name="general",
            display_name="General",
            description="Default intent",
            keywords=[],
            examples=[],
            pipeline="general",
            prompt_template="qa_default",
            search_config={"alpha": 0.75, "top_k": 5, "use_rerank": True},
        )
        logger.info("Created default intents")

    def classify(self, query: str) -> ClassificationResult:
        """
        Classify query into an intent.

        Args:
            query: User query string

        Returns:
            ClassificationResult with intent, confidence, and config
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

        # Check threshold - fallback to default if below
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
            search_config=intent.search_config,
        )

        logger.debug(
            f"Classified '{query[:50]}...' as {best_intent} (conf={best_score:.2f})"
        )
        return result

    def _normalize_query(self, query: str) -> str:
        """Normalize query for matching, including Vietnamese diacritics removal."""
        query = query.lower().strip()
        query = re.sub(r"\s+", " ", query)
        # Remove Vietnamese diacritics for keyword matching
        query = self._remove_diacritics(query)
        return query

    def _remove_diacritics(self, text: str) -> str:
        """Remove Vietnamese diacritics for ASCII keyword matching."""
        # Vietnamese diacritics mapping
        diacritics_map = {
            "à": "a", "á": "a", "ả": "a", "ã": "a", "ạ": "a",
            "ă": "a", "ằ": "a", "ắ": "a", "ẳ": "a", "ẵ": "a", "ặ": "a",
            "â": "a", "ầ": "a", "ấ": "a", "ẩ": "a", "ẫ": "a", "ậ": "a",
            "đ": "d",
            "è": "e", "é": "e", "ẻ": "e", "ẽ": "e", "ẹ": "e",
            "ê": "e", "ề": "e", "ế": "e", "ể": "e", "ễ": "e", "ệ": "e",
            "ì": "i", "í": "i", "ỉ": "i", "ĩ": "i", "ị": "i",
            "ò": "o", "ó": "o", "ỏ": "o", "õ": "o", "ọ": "o",
            "ô": "o", "ồ": "o", "ố": "o", "ổ": "o", "ỗ": "o", "ộ": "o",
            "ơ": "o", "ờ": "o", "ớ": "o", "ở": "o", "ỡ": "o", "ợ": "o",
            "ù": "u", "ú": "u", "ủ": "u", "ũ": "u", "ụ": "u",
            "ư": "u", "ừ": "u", "ứ": "u", "ử": "u", "ữ": "u", "ự": "u",
            "ỳ": "y", "ý": "y", "ỷ": "y", "ỹ": "y", "ỵ": "y",
        }
        result = []
        for char in text:
            result.append(diacritics_map.get(char, char))
        return "".join(result)

    def _calculate_keyword_score(
        self, query: str, keywords: List[str]
    ) -> Tuple[float, List[str]]:
        """
        Calculate keyword match score.

        Scoring strategy:
        - Base score: min(1.0, matched_count * 0.25) for each matched keyword
        - Gives significant score even with 1-2 matches
        - Caps at 1.0 for 4+ matches

        Returns:
            Tuple of (score, list of matched keywords)
        """
        if not keywords:
            return 0.0, []

        matched = []
        for kw in keywords:
            kw_lower = kw.lower()
            # Check for word boundary match or substring
            if re.search(rf"\b{re.escape(kw_lower)}\b", query) or kw_lower in query:
                matched.append(kw)

        if not matched:
            return 0.0, []

        # Score: 0.25 per match, capped at 1.0
        # This means 1 match = 0.25, 2 matches = 0.50, 4+ matches = 1.0
        score = min(1.0, len(matched) * 0.25)

        # Small bonus for having more matches (up to 0.15)
        bonus = min(0.15, (len(matched) - 1) * 0.05) if len(matched) >= 2 else 0

        return min(1.0, score + bonus), matched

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


# Singleton instance with thread safety
_classifier: Optional[IntentClassifier] = None
_classifier_lock = threading.Lock()
_classifier_config_path: Optional[str] = None


def get_intent_classifier(config_path: str = "config/intents.yaml") -> IntentClassifier:
    """
    Get or create singleton IntentClassifier (thread-safe).

    Note: config_path is only used on first call. Subsequent calls with
    different config_path will log a warning and return existing instance.
    Use reset_intent_classifier() to reinitialize with different config.
    """
    global _classifier, _classifier_config_path
    if _classifier is None:
        with _classifier_lock:
            if _classifier is None:
                _classifier = IntentClassifier(config_path)
                _classifier_config_path = config_path
    elif config_path != _classifier_config_path:
        logger.warning(
            f"get_intent_classifier called with different config_path "
            f"(requested: {config_path}, current: {_classifier_config_path}). "
            "Returning existing instance. Use reset_intent_classifier() to reinitialize."
        )
    return _classifier


def reset_intent_classifier() -> None:
    """Reset singleton for testing or reinitializing with different config (thread-safe)."""
    global _classifier, _classifier_config_path
    with _classifier_lock:
        _classifier = None
        _classifier_config_path = None
