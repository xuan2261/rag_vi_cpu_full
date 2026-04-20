"""
Tests for Phase 3: Debug & Monitoring Optimization.
TDD — tests for _serialize_value with verbosity, DEBUG_VERBOSITY config.
"""

import os
import unittest
from unittest.mock import patch

from core.config_values import RAGConfig
from core.rag_debugger import RAGDebugger


class TestDebugVerbosityConfig(unittest.TestCase):
    """Test DEBUG_VERBOSITY config."""

    def setUp(self):
        RAGConfig.reset()

    def tearDown(self):
        RAGConfig.reset()

    def test_default_verbosity(self):
        """DEBUG_VERBOSITY defaults to 'compact'."""
        config = RAGConfig()
        self.assertEqual(config.DEBUG_VERBOSITY, "compact")

    def test_verbosity_compact(self):
        """DEBUG_VERBOSITY can be set to 'compact'."""
        with patch.dict(os.environ, {"DEBUG_VERBOSITY": "compact"}):
            config = RAGConfig()
            self.assertEqual(config.DEBUG_VERBOSITY, "compact")

    def test_verbosity_verbose(self):
        """DEBUG_VERBOSITY can be set to 'verbose'."""
        with patch.dict(os.environ, {"DEBUG_VERBOSITY": "verbose"}):
            config = RAGConfig()
            self.assertEqual(config.DEBUG_VERBOSITY, "verbose")


class TestSerializeValueVerbosity(unittest.TestCase):
    """Test _serialize_value respects verbosity settings."""

    def test_string_truncation_standard(self):
        """Standard mode: strings truncated at 200 chars."""
        debugger = RAGDebugger()
        debugger._verbosity = "standard"
        long_string = "x" * 500
        result = debugger._serialize_value(long_string)
        self.assertLessEqual(len(result), 260)  # 200 + " [500 chars total]"
        self.assertIn("chars total", result)

    def test_string_truncation_verbose(self):
        """Verbose mode: strings truncated at 1000 chars."""
        debugger = RAGDebugger()
        debugger._verbosity = "verbose"
        long_string = "x" * 1500
        result = debugger._serialize_value(long_string)
        # Should keep 1000 chars + truncation marker
        self.assertIn("chars total", result)
        self.assertGreater(len(result), 200)

    def test_list_truncation_compact(self):
        """Compact mode: lists truncated at 5 items."""
        debugger = RAGDebugger()
        debugger._verbosity = "compact"
        long_list = list(range(20))
        result = debugger._serialize_value(long_list)
        # Should have 5 items + truncation marker
        self.assertLessEqual(len(result), 7)  # 5 items + "... [20 items total]"
        self.assertIn("20 items total", result[-1])

    def test_list_truncation_standard(self):
        """Standard mode: lists truncated at 10 items."""
        debugger = RAGDebugger()
        debugger._verbosity = "standard"
        long_list = list(range(20))
        result = debugger._serialize_value(long_list)
        self.assertLessEqual(len(result), 12)

    def test_dict_truncation_compact(self):
        """Compact mode: dicts truncated at 5 keys."""
        debugger = RAGDebugger()
        debugger._verbosity = "compact"
        long_dict = {f"key_{i}": i for i in range(20)}
        result = debugger._serialize_value(long_dict)
        self.assertIn("_truncated", result)
        self.assertLessEqual(len(result), 7)  # 5 keys + _truncated

    def test_short_string_not_truncated(self):
        """Short strings should not be truncated."""
        debugger = RAGDebugger()
        debugger._verbosity = "standard"
        result = debugger._serialize_value("hello world")
        self.assertEqual(result, "hello world")


if __name__ == "__main__":
    unittest.main()
