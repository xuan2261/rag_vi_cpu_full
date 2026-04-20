"""
Tests for Phase 4: Retrieval Intelligence.
TDD — tests for adaptive_passage_selection() and config.
"""

import os
import unittest
from unittest.mock import patch

from core.config_values import RAGConfig


class TestAdaptiveConfig(unittest.TestCase):
    """Test adaptive retrieval config."""

    def setUp(self):
        RAGConfig.reset()

    def tearDown(self):
        RAGConfig.reset()

    def test_adaptive_retrieval_default_on(self):
        """ADAPTIVE_RETRIEVAL defaults to True."""
        config = RAGConfig()
        self.assertTrue(config.ADAPTIVE_RETRIEVAL)

    def test_adaptive_score_ratio_default(self):
        """ADAPTIVE_SCORE_RATIO defaults to 0.3."""
        config = RAGConfig()
        self.assertAlmostEqual(config.ADAPTIVE_SCORE_RATIO, 0.3)

    def test_adaptive_gap_threshold_default(self):
        """ADAPTIVE_GAP_THRESHOLD defaults to 0.3."""
        config = RAGConfig()
        self.assertAlmostEqual(config.ADAPTIVE_GAP_THRESHOLD, 0.3)

    def test_adaptive_min_passages_default(self):
        """ADAPTIVE_MIN_PASSAGES defaults to 2."""
        config = RAGConfig()
        self.assertEqual(config.ADAPTIVE_MIN_PASSAGES, 2)

    def test_adaptive_can_be_disabled(self):
        """ADAPTIVE_RETRIEVAL can be disabled via env."""
        with patch.dict(os.environ, {"ADAPTIVE_RETRIEVAL": "false"}):
            config = RAGConfig()
            self.assertFalse(config.ADAPTIVE_RETRIEVAL)


class TestAdaptivePassageSelection(unittest.TestCase):
    """Test adaptive_passage_selection function."""

    def _make_passages(self, scores):
        """Create passages with given rerank_scores."""
        return [
            {"text": f"Passage {i}", "meta": {"source": f"doc{i}.txt"}, "rerank_score": s}
            for i, s in enumerate(scores)
        ]

    def test_empty_passages(self):
        """Empty input returns empty output."""
        from core.pipeline_executor import adaptive_passage_selection
        result = adaptive_passage_selection([])
        self.assertEqual(result, [])

    def test_single_passage(self):
        """Single passage always returned."""
        from core.pipeline_executor import adaptive_passage_selection
        passages = self._make_passages([0.9])
        result = adaptive_passage_selection(passages, min_passages=2)
        self.assertEqual(len(result), 1)

    def test_all_high_scores_kept(self):
        """All high-scoring passages should be kept."""
        from core.pipeline_executor import adaptive_passage_selection
        passages = self._make_passages([0.95, 0.93, 0.91, 0.88, 0.85])
        result = adaptive_passage_selection(passages, max_k=5, min_passages=2)
        self.assertEqual(len(result), 5)  # All above ratio threshold

    def test_score_gap_cut(self):
        """Large score gap should trigger cut after min_passages."""
        from core.pipeline_executor import adaptive_passage_selection
        passages = self._make_passages([0.97, 0.95, 0.01, 0.005, 0.001])
        result = adaptive_passage_selection(
            passages, max_k=5, min_passages=2,
            score_ratio=0.3, gap_threshold=0.3,
        )
        # Gap between 0.95 and 0.01 is 0.94 > 0.3, so cut at position 2
        self.assertEqual(len(result), 2)

    def test_ratio_threshold_cut(self):
        """Score below ratio threshold should be cut after min_passages."""
        from core.pipeline_executor import adaptive_passage_selection
        passages = self._make_passages([1.0, 0.8, 0.5, 0.2, 0.1])
        result = adaptive_passage_selection(
            passages, max_k=5, min_passages=2,
            score_ratio=0.3, gap_threshold=0.8,  # High gap to prevent gap-based cut
        )
        # min_acceptable = 1.0 * 0.3 = 0.3, so 0.2 and 0.1 are cut
        self.assertLessEqual(len(result), 4)
        self.assertGreaterEqual(len(result), 2)

    def test_min_passages_respected(self):
        """min_passages should override other cuts."""
        from core.pipeline_executor import adaptive_passage_selection
        passages = self._make_passages([0.9, 0.001, 0.0005])
        result = adaptive_passage_selection(
            passages, max_k=5, min_passages=2,
            score_ratio=0.3, gap_threshold=0.3,
        )
        # Despite gap, min_passages=2 ensures at least 2 returned
        self.assertEqual(len(result), 2)

    def test_zero_scores(self):
        """All zero scores should return min_passages."""
        from core.pipeline_executor import adaptive_passage_selection
        passages = self._make_passages([0, 0, 0, 0])
        result = adaptive_passage_selection(passages, min_passages=2)
        self.assertEqual(len(result), 2)

    def test_max_k_respected(self):
        """max_k should cap selection."""
        from core.pipeline_executor import adaptive_passage_selection
        passages = self._make_passages([0.9, 0.9, 0.9, 0.9, 0.9])
        result = adaptive_passage_selection(passages, max_k=3, min_passages=1)
        self.assertEqual(len(result), 3)


if __name__ == "__main__":
    unittest.main()
