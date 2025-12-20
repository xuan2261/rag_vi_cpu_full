"""
Tests for core/rag_context.py - RAGContext dependency injection container
"""

import threading
from unittest.mock import MagicMock, patch

import pytest


class TestRAGContext:
    """Tests for RAGContext singleton class"""

    def setup_method(self):
        """Reset singleton before each test"""
        from core.rag_context import RAGContext

        RAGContext._instance = None

    def test_singleton_pattern(self):
        """Test that RAGContext is a singleton"""
        from core.rag_context import RAGContext

        ctx1 = RAGContext()
        ctx2 = RAGContext()

        assert ctx1 is ctx2

    def test_get_instance_returns_singleton(self):
        """Test get_instance returns singleton"""
        from core.rag_context import RAGContext

        ctx1 = RAGContext.get_instance()
        ctx2 = RAGContext.get_instance()

        assert ctx1 is ctx2

    def test_get_rag_context_function(self):
        """Test get_rag_context helper function"""
        from core.rag_context import get_rag_context, RAGContext

        ctx = get_rag_context()
        assert isinstance(ctx, RAGContext)

    def test_reset_instance(self):
        """Test reset_instance clears singleton"""
        from core.rag_context import RAGContext

        ctx1 = RAGContext.get_instance()
        RAGContext.reset_instance()
        ctx2 = RAGContext.get_instance()

        assert ctx1 is not ctx2

    def test_config_property(self):
        """Test config property returns RAGConfig"""
        from core.rag_context import get_rag_context
        from core.config_values import RAGConfig

        ctx = get_rag_context()
        config = ctx.config

        assert isinstance(config, RAGConfig)

    def test_set_and_get_kb_manager(self):
        """Test setting and getting KB manager"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        mock_manager = MagicMock()

        ctx.set_kb_manager(mock_manager)

        assert ctx.kb_manager is mock_manager

    def test_set_and_get_app_config(self):
        """Test setting and getting app config"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        mock_config = MagicMock()

        ctx.set_app_config(mock_config)

        assert ctx.app_config is mock_config

    def test_set_and_get_logger(self):
        """Test setting and getting logger"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        mock_logger = MagicMock()

        ctx.set_logger(mock_logger)

        assert ctx.logger is mock_logger

    def test_set_and_get_debugger(self):
        """Test setting and getting debugger"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        mock_debugger = MagicMock()

        ctx.set_debugger(mock_debugger)

        assert ctx.debugger is mock_debugger

    def test_set_and_get_model_tracker(self):
        """Test setting and getting model tracker"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        mock_tracker = MagicMock()

        ctx.set_model_tracker(mock_tracker)

        assert ctx.model_tracker is mock_tracker

    def test_current_llm_path_default(self):
        """Test current_llm_path returns config default"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()

        # Should return config's GGUF_PATH when not set
        assert ctx.current_llm_path == ctx.config.GGUF_PATH

    def test_set_current_llm_path(self):
        """Test setting current LLM path"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        test_path = "/path/to/model.gguf"

        ctx.set_current_llm_path(test_path)

        assert ctx.current_llm_path == test_path

    def test_current_emb_path_default(self):
        """Test current_emb_path returns config default"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()

        # Should return config's EMB_MODEL_NAME when not set
        assert ctx.current_emb_path == ctx.config.EMB_MODEL_NAME

    def test_set_current_emb_path(self):
        """Test setting current embedding path"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        test_path = "/path/to/embedding"

        ctx.set_current_emb_path(test_path)

        assert ctx.current_emb_path == test_path

    def test_llm_loader_not_configured_raises(self):
        """Test get_llm raises when loader not configured"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()

        with pytest.raises(RuntimeError, match="LLM loader not configured"):
            ctx.get_llm()

    def test_set_and_use_llm_loader(self):
        """Test setting and using LLM loader"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        mock_llm = MagicMock()
        mock_loader = MagicMock(return_value=mock_llm)

        ctx.set_llm_loader(mock_loader)
        result = ctx.get_llm()

        assert result is mock_llm
        mock_loader.assert_called_once()

    def test_emb_loader_not_configured_raises(self):
        """Test get_emb raises when loader not configured"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()

        with pytest.raises(RuntimeError, match="Embedding loader not configured"):
            ctx.get_emb()

    def test_set_and_use_emb_loader(self):
        """Test setting and using embedding loader"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        mock_emb = MagicMock()
        mock_loader = MagicMock(return_value=mock_emb)

        ctx.set_emb_loader(mock_loader)
        result = ctx.get_emb()

        assert result is mock_emb
        mock_loader.assert_called_once()

    def test_index_loader_not_configured_raises(self):
        """Test get_index raises when loader not configured"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()

        with pytest.raises(RuntimeError, match="Index loader not configured"):
            ctx.get_index("test_kb")

    def test_reranker_loader_returns_none_when_not_configured(self):
        """Test get_reranker returns None when not configured"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()

        assert ctx.get_reranker() is None

    def test_search_functions_properties(self):
        """Test search function setters and properties"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()

        mock_hybrid = MagicMock()
        mock_rerank = MagicMock()
        mock_multi_hop = MagicMock()
        mock_canonical = MagicMock()
        mock_format = MagicMock()
        mock_reorder = MagicMock()
        mock_filter = MagicMock()

        ctx.set_hybrid_search(mock_hybrid)
        ctx.set_rerank_passages(mock_rerank)
        ctx.set_multi_hop_context(mock_multi_hop)
        ctx.set_try_canonical_answer(mock_canonical)
        ctx.set_format_context(mock_format)
        ctx.set_reorder_context(mock_reorder)
        ctx.set_filter_context_by_query_intent(mock_filter)

        assert ctx.hybrid_search is mock_hybrid
        assert ctx.rerank_passages is mock_rerank
        assert ctx.multi_hop_context is mock_multi_hop
        assert ctx.try_canonical_answer is mock_canonical
        assert ctx.format_context is mock_format
        assert ctx.reorder_context is mock_reorder
        assert ctx.filter_context_by_query_intent is mock_filter

    def test_text_processing_properties(self):
        """Test text processing function setters and properties"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()

        mock_normalize = MagicMock()
        mock_clean = MagicMock()
        mock_title = MagicMock()
        mock_tokenize = MagicMock()
        mock_expand = MagicMock()
        mock_detect = MagicMock()

        ctx.set_normalize_text(mock_normalize)
        ctx.set_clean_response_text(mock_clean)
        ctx.set_nice_title(mock_title)
        ctx.set_tokenize_vi(mock_tokenize)
        ctx.set_expand_query(mock_expand)
        ctx.set_detect_role_from_query(mock_detect)

        assert ctx.normalize_text is mock_normalize
        assert ctx.clean_response_text is mock_clean
        assert ctx.nice_title is mock_title
        assert ctx.tokenize_vi is mock_tokenize
        assert ctx.expand_query is mock_expand
        assert ctx.detect_role_from_query is mock_detect

    def test_clear_index_cache_all(self):
        """Test clearing all index cache"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        ctx._index_cache = {"kb1": "data1", "kb2": "data2"}

        ctx.clear_index_cache()

        assert ctx._index_cache == {}

    def test_clear_index_cache_specific(self):
        """Test clearing specific KB from index cache"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        ctx._index_cache = {"kb1": "data1", "kb2": "data2"}

        ctx.clear_index_cache("kb1")

        assert "kb1" not in ctx._index_cache
        assert "kb2" in ctx._index_cache

    def test_clear_all_caches(self):
        """Test clearing all caches"""
        from core.rag_context import get_rag_context

        ctx = get_rag_context()
        ctx._llm_cache = MagicMock()
        ctx._emb_cache = MagicMock()
        ctx._index_cache = {"kb1": "data1"}

        ctx.clear_all_caches()

        assert ctx._llm_cache is None
        assert ctx._emb_cache is None
        assert ctx._index_cache == {}


class TestInitRAGContext:
    """Tests for init_rag_context function"""

    def setup_method(self):
        """Reset singleton before each test"""
        from core.rag_context import RAGContext
        from core.config_values import RAGConfig

        RAGContext._instance = None
        RAGConfig._instance = None

    def test_init_with_all_parameters(self):
        """Test init_rag_context with all parameters"""
        from core.rag_context import init_rag_context

        mock_kb = MagicMock()
        mock_app = MagicMock()
        mock_logger = MagicMock()
        mock_debugger = MagicMock()
        mock_tracker = MagicMock()
        mock_llm_loader = MagicMock()
        mock_emb_loader = MagicMock()

        ctx = init_rag_context(
            kb_manager=mock_kb,
            app_config=mock_app,
            rag_logger=mock_logger,
            rag_debugger=mock_debugger,
            model_tracker=mock_tracker,
            current_llm_path="/path/llm",
            current_emb_path="/path/emb",
            llm_loader=mock_llm_loader,
            emb_loader=mock_emb_loader,
        )

        assert ctx.kb_manager is mock_kb
        assert ctx.app_config is mock_app
        assert ctx.logger is mock_logger
        assert ctx.debugger is mock_debugger
        assert ctx.model_tracker is mock_tracker
        assert ctx.current_llm_path == "/path/llm"
        assert ctx.current_emb_path == "/path/emb"

    def test_init_with_search_functions(self):
        """Test init_rag_context with search functions"""
        from core.rag_context import init_rag_context

        mock_hybrid = MagicMock()
        mock_rerank = MagicMock()
        mock_format = MagicMock()

        ctx = init_rag_context(
            hybrid_search=mock_hybrid,
            rerank_passages=mock_rerank,
            format_context=mock_format,
        )

        assert ctx.hybrid_search is mock_hybrid
        assert ctx.rerank_passages is mock_rerank
        assert ctx.format_context is mock_format

    def test_init_returns_same_singleton(self):
        """Test init_rag_context returns same singleton on multiple calls"""
        from core.rag_context import init_rag_context, get_rag_context

        ctx1 = init_rag_context(current_llm_path="/path1")
        ctx2 = get_rag_context()

        assert ctx1 is ctx2
        assert ctx2.current_llm_path == "/path1"


class TestThreadSafety:
    """Tests for thread safety of RAGContext"""

    def setup_method(self):
        """Reset singleton before each test"""
        from core.rag_context import RAGContext

        RAGContext._instance = None

    def test_singleton_thread_safe(self):
        """Test singleton creation is thread-safe"""
        from core.rag_context import RAGContext

        instances = []

        def create_instance():
            instances.append(RAGContext.get_instance())

        threads = [threading.Thread(target=create_instance) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # All instances should be the same
        assert len(set(id(i) for i in instances)) == 1
