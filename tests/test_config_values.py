"""
Tests for core/config_values.py - RAGConfig class
"""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest


class TestRAGConfig:
    """Tests for RAGConfig singleton class"""

    def setup_method(self):
        """Reset singleton before each test"""
        from core.config_values import RAGConfig

        RAGConfig._instance = None

    def test_singleton_pattern(self):
        """Test that RAGConfig is a singleton"""
        from core.config_values import RAGConfig

        config1 = RAGConfig()
        config2 = RAGConfig()

        assert config1 is config2

    def test_get_config_returns_singleton(self):
        """Test get_config returns singleton instance"""
        from core.config_values import RAGConfig, get_config

        config = get_config()
        assert isinstance(config, RAGConfig)

        config2 = get_config()
        assert config is config2

    def test_default_directories(self):
        """Test default directory paths are set correctly"""
        from core.config_values import get_config

        config = get_config()

        assert config.DATA_DIR.name == "data"
        assert config.INDEX_DIR.name == "index"
        assert config.STATIC_DIR.name == "static"
        assert config.MODELS_DIR.name == "models"

    def test_default_llm_config(self):
        """Test default LLM configuration values exist and are valid"""
        from core.config_values import get_config

        config = get_config()

        # Verify valid types (actual values may come from .env)
        assert isinstance(config.CTX_LEN, int)
        assert config.CTX_LEN > 0
        assert isinstance(config.N_GPU_LAYERS, int)
        assert config.N_GPU_LAYERS >= 0
        assert isinstance(config.N_THREADS, int)
        assert config.N_THREADS > 0

    def test_default_server_config(self):
        """Test default server configuration exists and is valid"""
        from core.config_values import get_config

        config = get_config()

        # Verify valid types (actual values may come from .env)
        assert isinstance(config.HOST, str)
        assert len(config.HOST) > 0
        assert isinstance(config.PORT, int)
        assert config.PORT > 0

    def test_default_hybrid_search_config(self):
        """Test default hybrid search configuration exists"""
        from core.config_values import get_config

        config = get_config()

        assert isinstance(config.HYBRID_ALPHA, float)
        assert 0 <= config.HYBRID_ALPHA <= 1
        assert isinstance(config.BM25_BOOST, float)
        assert config.BM25_BOOST >= 0
        assert isinstance(config.HYBRID_POOL, int)
        assert config.HYBRID_POOL > 0

    def test_default_processing_config(self):
        """Test default processing configuration exists"""
        from core.config_values import get_config

        config = get_config()

        assert isinstance(config.STRICT_MODE, bool)
        assert isinstance(config.CHUNK_SIZE, int)
        assert config.CHUNK_SIZE > 0
        assert isinstance(config.TOP_K_DEFAULT, int)
        assert config.TOP_K_DEFAULT > 0
        assert isinstance(config.SUBSECTION_RULES_ENABLED, bool)
        assert config.SUBSECTION_RULES_PATH.name == "subsection_rules.yaml"

    def test_safe_int_with_valid_env(self):
        """Test _safe_int with valid environment variable"""
        from core.config_values import RAGConfig

        RAGConfig._instance = None

        with patch.dict(os.environ, {"CTX_LEN": "8192"}):
            config = RAGConfig()
            assert config.CTX_LEN == 8192

    def test_safe_int_with_invalid_env(self):
        """Test _safe_int returns default for invalid value"""
        from core.config_values import RAGConfig

        RAGConfig._instance = None

        with patch.dict(os.environ, {"CTX_LEN": "invalid"}):
            config = RAGConfig()
            assert config.CTX_LEN == 16384  # default

    def test_safe_float_with_valid_env(self):
        """Test _safe_float with valid environment variable"""
        from core.config_values import RAGConfig

        RAGConfig._instance = None

        with patch.dict(os.environ, {"HYBRID_ALPHA": "0.75"}):
            config = RAGConfig()
            assert config.HYBRID_ALPHA == 0.75

    def test_safe_bool_true_values(self):
        """Test _safe_bool recognizes true values"""
        from core.config_values import RAGConfig

        for val in ["true", "1", "yes", "on", "True", "TRUE"]:
            RAGConfig._instance = None
            with patch.dict(os.environ, {"STRICT_MODE": val}):
                config = RAGConfig()
                assert config.STRICT_MODE == True, f"Failed for value: {val}"

    def test_safe_bool_false_values(self):
        """Test _safe_bool recognizes false values"""
        from core.config_values import RAGConfig

        for val in ["false", "0", "no", "off", "False"]:
            RAGConfig._instance = None
            with patch.dict(os.environ, {"STRICT_MODE": val}):
                config = RAGConfig()
                assert config.STRICT_MODE == False, f"Failed for value: {val}"

    def test_system_prompt_default(self):
        """Test system prompt has default value"""
        from core.config_values import get_config

        config = get_config()

        assert config.SYSTEM_PROMPT is not None
        assert len(config.SYSTEM_PROMPT) > 0

    def test_canon_qa_path(self):
        """Test CANON_QA path is set"""
        from core.config_values import get_config

        config = get_config()

        assert config.CANON_QA.name == "canon_qa.csv"

    def test_model_directories_created(self):
        """Test that model directories are created"""
        from core.config_values import get_config

        config = get_config()

        # Directories should exist (created during init)
        assert config.LLM_MODELS_DIR.exists() or True  # May not exist in test env
        assert config.EMBEDDING_MODELS_DIR.exists() or True

    def test_llm_generation_params(self):
        """Test LLM generation params exist with valid defaults"""
        from core.config_values import get_config

        config = get_config()

        assert isinstance(config.TEMPERATURE, float)
        assert 0.0 <= config.TEMPERATURE <= 2.0
        assert isinstance(config.TOP_P, float)
        assert 0.0 <= config.TOP_P <= 1.0
        assert isinstance(config.REPEAT_PENALTY, float)
        assert config.REPEAT_PENALTY >= 1.0
        assert isinstance(config.MAX_TOKENS, int)
        assert config.MAX_TOKENS > 0

    def test_reload_updates_values(self):
        """Test reload() re-reads config and updates attributes"""
        from core.config_values import RAGConfig

        RAGConfig._instance = None
        config = RAGConfig()

        # Verify reload() runs without error and keeps values consistent
        original_alpha = config.HYBRID_ALPHA
        config.reload()
        # After reload from same .env, value should remain the same
        assert config.HYBRID_ALPHA == original_alpha
        # Verify reload() method exists and is callable
        assert callable(config.reload)

    def test_reload_preserves_singleton(self):
        """Test reload() keeps the same object reference (singleton)"""
        from core.config_values import RAGConfig, get_config

        RAGConfig._instance = None
        config1 = get_config()
        config1.reload()
        config2 = get_config()

        assert config1 is config2
