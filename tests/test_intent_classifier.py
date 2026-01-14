"""
Tests for Intent Classifier (Phase 4: Semantic Router).

Tests intent classification logic with keyword matching.
"""

import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path

from core.intent_classifier import (
    IntentClassifier,
    Intent,
    ClassificationResult,
    get_intent_classifier,
    reset_intent_classifier,
)


class TestIntentClassifier:
    """Tests for IntentClassifier class."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Reset singleton before each test."""
        reset_intent_classifier()
        yield
        reset_intent_classifier()

    def test_classify_legal_intent(self):
        """Test classification of legal queries."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        # Test with legal keywords
        result = classifier.classify("Điều 15 quy định gì?")
        assert result.intent == "legal"
        assert result.confidence > 0.0
        assert "dieu" in [k.lower() for k in result.matched_keywords]

    def test_classify_technical_intent(self):
        """Test classification of technical queries."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        result = classifier.classify("Cách vận hành thiết bị radar?")
        assert result.intent == "technical"
        assert result.confidence > 0.0

    def test_classify_comparison_intent(self):
        """Test classification of comparison queries."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        # Use query with comparison keywords only, avoid overlap with legal/technical
        result = classifier.classify("Sự khác nhau giữa loại A và loại B là gì?")
        assert result.intent == "comparison"
        assert "khac nhau" in [k.lower() for k in result.matched_keywords]

    def test_classify_definition_intent(self):
        """Test classification of definition queries."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        result = classifier.classify("Hải quân là gì?")
        assert result.intent == "definition"
        assert "la gi" in [k.lower() for k in result.matched_keywords]

    def test_fallback_to_general(self):
        """Test fallback to general intent when no keywords match."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        result = classifier.classify("xyz abc random text without keywords")
        assert result.intent == "general"
        assert result.confidence == 0.0
        assert result.matched_keywords == []

    def test_search_config_in_result(self):
        """Test that search_config is included in result."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        result = classifier.classify("Điều 15 là gì?")
        assert "alpha" in result.search_config
        assert "top_k" in result.search_config
        assert "use_rerank" in result.search_config

    def test_list_intents(self):
        """Test listing all intents."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        intents = classifier.list_intents()
        assert "legal" in intents
        assert "technical" in intents
        assert "comparison" in intents
        assert "definition" in intents
        assert "general" in intents

    def test_get_intent(self):
        """Test getting specific intent by name."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        intent = classifier.get_intent("legal")
        assert intent is not None
        assert intent.name == "legal"
        assert len(intent.keywords) > 0

    def test_reload_config(self):
        """Test reloading configuration."""
        classifier = IntentClassifier(config_path="config/intents.yaml")
        initial_count = len(classifier.intents)

        classifier.reload()

        assert len(classifier.intents) == initial_count

    def test_default_intents_when_config_missing(self):
        """Test that default intents are created when config is missing."""
        classifier = IntentClassifier(config_path="nonexistent/intents.yaml")

        assert "general" in classifier.intents
        assert classifier.default_intent == "general"

    def test_multiple_keyword_bonus(self):
        """Test that multiple keyword matches get bonus score."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        # Query with multiple legal keywords
        result = classifier.classify("Điều 15 khoản 2 của Luật Hải quan quy định về vi phạm")
        assert result.intent == "legal"
        # Should have higher confidence due to multiple matches
        assert result.confidence > 0.3

    def test_normalize_query(self):
        """Test query normalization with diacritics removal."""
        classifier = IntentClassifier(config_path="config/intents.yaml")

        # Query with Vietnamese diacritics and extra whitespace
        normalized = classifier._normalize_query("  Điều  15   là   gì?  ")
        assert "  " not in normalized  # No double spaces
        # Diacritics should be removed for ASCII matching
        assert normalized.startswith("dieu")  # đ -> d, iề -> ie, u -> u

    def test_singleton_pattern(self):
        """Test that get_intent_classifier returns singleton."""
        classifier1 = get_intent_classifier()
        classifier2 = get_intent_classifier()

        assert classifier1 is classifier2


class TestClassificationResult:
    """Tests for ClassificationResult dataclass."""

    def test_classification_result_fields(self):
        """Test ClassificationResult has all required fields."""
        result = ClassificationResult(
            intent="legal",
            confidence=0.8,
            matched_keywords=["dieu", "luat"],
            pipeline="legal",
            prompt_template="qa_legal",
            search_config={"alpha": 0.7, "top_k": 8, "use_rerank": True},
        )

        assert result.intent == "legal"
        assert result.confidence == 0.8
        assert result.matched_keywords == ["dieu", "luat"]
        assert result.pipeline == "legal"
        assert result.prompt_template == "qa_legal"
        assert result.search_config["alpha"] == 0.7


class TestIntent:
    """Tests for Intent dataclass."""

    def test_intent_fields(self):
        """Test Intent has all required fields."""
        intent = Intent(
            name="test",
            display_name="Test Intent",
            description="Test description",
            keywords=["keyword1", "keyword2"],
            examples=["example 1"],
            pipeline="test_pipeline",
            prompt_template="test_template",
            search_config={"alpha": 0.75, "top_k": 5, "use_rerank": True},
        )

        assert intent.name == "test"
        assert intent.display_name == "Test Intent"
        assert len(intent.keywords) == 2
        assert intent.pipeline == "test_pipeline"
