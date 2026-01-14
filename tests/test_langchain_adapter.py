"""Tests for LangChain adapter."""

import pytest
from unittest.mock import MagicMock, patch


class TestHVHQDocument:
    """Test HVHQDocument dataclass."""

    def test_create_document(self):
        from adapters.langchain_adapter import HVHQDocument

        doc = HVHQDocument(
            page_content="Test content",
            metadata={"source": "test.pdf", "score": 0.9}
        )
        assert doc.page_content == "Test content"
        assert doc.metadata["source"] == "test.pdf"
        assert doc.metadata["score"] == 0.9

    def test_repr_short_content(self):
        from adapters.langchain_adapter import HVHQDocument

        doc = HVHQDocument(
            page_content="Short content",
            metadata={"source": "test.pdf"}
        )
        repr_str = repr(doc)
        assert "HVHQDocument" in repr_str
        assert "Short content" in repr_str
        assert "test.pdf" in repr_str

    def test_repr_long_content(self):
        from adapters.langchain_adapter import HVHQDocument

        long_content = "A" * 200
        doc = HVHQDocument(
            page_content=long_content,
            metadata={"source": "test.pdf"}
        )
        repr_str = repr(doc)
        assert "HVHQDocument" in repr_str
        assert "..." in repr_str
        assert len(repr_str) < len(long_content) + 100


class TestHVHQRetrieverSimple:
    """Test simple retriever (no LangChain dependency)."""

    @patch('routes.state.get_app_state')
    def test_init(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_state = MagicMock()
        mock_get_state.return_value = mock_state

        retriever = HVHQRetrieverSimple(
            kb_name="test_kb",
            top_k=3,
            use_rerank=True
        )

        assert retriever.kb_name == "test_kb"
        assert retriever.top_k == 3
        assert retriever.use_rerank is True

    @patch('routes.state.get_app_state')
    def test_init_defaults(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_state = MagicMock()
        mock_get_state.return_value = mock_state

        retriever = HVHQRetrieverSimple()

        assert retriever.kb_name == "default"
        assert retriever.top_k == 5
        assert retriever.use_rerank is True

    @patch('routes.state.get_app_state')
    def test_retrieve_with_rerank(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        # Mock state and its methods
        mock_state = MagicMock()
        mock_state.get_index.return_value = (MagicMock(), [], MagicMock())
        mock_state.get_emb.return_value = MagicMock()
        mock_state.hybrid_pool = 100
        mock_state.hybrid_search.return_value = [
            {"text": "Result 1", "meta": {"source": "doc1.pdf", "article": "Art 1"}, "score": 0.9},
            {"text": "Result 2", "meta": {"source": "doc2.pdf", "article": "Art 2"}, "score": 0.8},
        ]
        mock_state.rerank_passages.return_value = mock_state.hybrid_search.return_value

        mock_get_state.return_value = mock_state

        retriever = HVHQRetrieverSimple(kb_name="default", top_k=2)
        docs = retriever.retrieve("test query")

        assert len(docs) == 2
        assert docs[0].page_content == "Result 1"
        assert docs[0].metadata["source"] == "doc1.pdf"
        assert docs[0].metadata["score"] == 0.9
        assert docs[1].page_content == "Result 2"

        # Verify rerank was called
        mock_state.rerank_passages.assert_called_once()

    @patch('routes.state.get_app_state')
    def test_retrieve_without_rerank(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_state = MagicMock()
        mock_state.get_index.return_value = (MagicMock(), [], MagicMock())
        mock_state.get_emb.return_value = MagicMock()
        mock_state.hybrid_pool = 100
        mock_state.hybrid_search.return_value = [
            {"text": "Result 1", "meta": {"source": "doc1.pdf"}, "score": 0.9},
            {"text": "Result 2", "meta": {"source": "doc2.pdf"}, "score": 0.8},
            {"text": "Result 3", "meta": {"source": "doc3.pdf"}, "score": 0.7},
        ]

        mock_get_state.return_value = mock_state

        retriever = HVHQRetrieverSimple(kb_name="default", top_k=2, use_rerank=False)
        docs = retriever.retrieve("test query")

        assert len(docs) == 2
        mock_state.rerank_passages.assert_not_called()

    @patch('routes.state.get_app_state')
    def test_retrieve_handles_error(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_state = MagicMock()
        mock_state.get_index.side_effect = Exception("Index not found")
        mock_get_state.return_value = mock_state

        retriever = HVHQRetrieverSimple(kb_name="nonexistent")
        docs = retriever.retrieve("test query")

        assert docs == []

    @patch('routes.state.get_app_state')
    def test_retrieve_empty_results(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_state = MagicMock()
        mock_state.get_index.return_value = (MagicMock(), [], MagicMock())
        mock_state.get_emb.return_value = MagicMock()
        mock_state.hybrid_pool = 100
        mock_state.hybrid_search.return_value = []

        mock_get_state.return_value = mock_state

        retriever = HVHQRetrieverSimple()
        docs = retriever.retrieve("test query")

        assert docs == []


class TestGetRetriever:
    """Test factory function."""

    @patch('routes.state.get_app_state')
    def test_get_simple_retriever(self, mock_get_state):
        from adapters.langchain_adapter import get_retriever, HVHQRetrieverSimple

        mock_get_state.return_value = MagicMock()

        retriever = get_retriever(prefer_langchain=False)
        assert isinstance(retriever, HVHQRetrieverSimple)

    @patch('routes.state.get_app_state')
    def test_get_retriever_with_params(self, mock_get_state):
        from adapters.langchain_adapter import get_retriever, HVHQRetrieverSimple

        mock_get_state.return_value = MagicMock()

        retriever = get_retriever(
            kb_name="custom_kb",
            top_k=10,
            use_rerank=False,
            prefer_langchain=False
        )

        assert isinstance(retriever, HVHQRetrieverSimple)
        assert retriever.kb_name == "custom_kb"
        assert retriever.top_k == 10
        assert retriever.use_rerank is False

    def test_langchain_available_check(self):
        from adapters.langchain_adapter import is_langchain_available

        result = is_langchain_available()
        assert isinstance(result, bool)


class TestLangChainIntegration:
    """Test LangChain integration (if available)."""

    def test_langchain_retriever_creation(self):
        from adapters.langchain_adapter import LANGCHAIN_AVAILABLE

        if not LANGCHAIN_AVAILABLE:
            pytest.skip("LangChain not installed")

        from adapters.langchain_adapter import HVHQRetriever

        with patch('adapters.langchain_adapter.get_app_state') as mock_get_state:
            mock_get_state.return_value = MagicMock()

            retriever = HVHQRetriever(
                kb_name="test",
                top_k=5,
                use_rerank=True
            )

            assert retriever.kb_name == "test"
            assert retriever.top_k == 5
            assert retriever.use_rerank is True

    def test_langchain_retriever_get_documents(self):
        from adapters.langchain_adapter import LANGCHAIN_AVAILABLE

        if not LANGCHAIN_AVAILABLE:
            pytest.skip("LangChain not installed")

        from adapters.langchain_adapter import HVHQRetriever

        with patch('adapters.langchain_adapter.get_app_state') as mock_get_state:
            mock_state = MagicMock()
            mock_state.get_index.return_value = (MagicMock(), [], MagicMock())
            mock_state.get_emb.return_value = MagicMock()
            mock_state.hybrid_pool = 100
            mock_state.hybrid_search.return_value = [
                {"text": "Test doc", "meta": {"source": "test.pdf", "article": "1"}, "score": 0.95}
            ]
            mock_state.rerank_passages.return_value = mock_state.hybrid_search.return_value
            mock_get_state.return_value = mock_state

            retriever = HVHQRetriever(kb_name="default", top_k=3)
            docs = retriever._get_relevant_documents("test query")

            assert len(docs) == 1
            assert docs[0].page_content == "Test doc"
            assert docs[0].metadata["source"] == "test.pdf"
            assert docs[0].metadata["kb_name"] == "default"

    def test_langchain_retriever_not_available_raises(self):
        from adapters.langchain_adapter import LANGCHAIN_AVAILABLE

        if LANGCHAIN_AVAILABLE:
            pytest.skip("LangChain is installed, cannot test unavailable scenario")

        from adapters.langchain_adapter import HVHQRetriever

        with pytest.raises(ImportError):
            HVHQRetriever()


class TestKBNameValidation:
    """Test kb_name validation for path traversal protection."""

    def test_valid_kb_names(self):
        from adapters.langchain_adapter import _validate_kb_name

        # Valid names should pass
        assert _validate_kb_name("default") == "default"
        assert _validate_kb_name("legal_docs") == "legal_docs"
        assert _validate_kb_name("kb-2024") == "kb-2024"
        assert _validate_kb_name("KB123") == "KB123"

    def test_invalid_empty_kb_name(self):
        from adapters.langchain_adapter import _validate_kb_name

        with pytest.raises(ValueError, match="cannot be empty"):
            _validate_kb_name("")

    def test_invalid_path_traversal(self):
        from adapters.langchain_adapter import _validate_kb_name

        with pytest.raises(ValueError, match="Only alphanumeric"):
            _validate_kb_name("../secret")

        with pytest.raises(ValueError, match="Only alphanumeric"):
            _validate_kb_name("kb/../../etc")

        with pytest.raises(ValueError, match="Only alphanumeric"):
            _validate_kb_name("kb\\..\\secret")

    def test_invalid_special_chars(self):
        from adapters.langchain_adapter import _validate_kb_name

        with pytest.raises(ValueError, match="Only alphanumeric"):
            _validate_kb_name("kb name")  # space

        with pytest.raises(ValueError, match="Only alphanumeric"):
            _validate_kb_name("kb@name")  # @

        with pytest.raises(ValueError, match="Only alphanumeric"):
            _validate_kb_name("kb.name")  # dot

    @patch('routes.state.get_app_state')
    def test_retriever_rejects_invalid_kb(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_get_state.return_value = MagicMock()

        with pytest.raises(ValueError):
            HVHQRetrieverSimple(kb_name="../etc/passwd")


class TestHybridAlphaParameter:
    """Test hybrid_alpha parameter in both retrievers."""

    @patch('routes.state.get_app_state')
    def test_simple_retriever_has_hybrid_alpha(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_get_state.return_value = MagicMock()

        retriever = HVHQRetrieverSimple(hybrid_alpha=0.5)
        assert retriever.hybrid_alpha == 0.5

    @patch('routes.state.get_app_state')
    def test_simple_retriever_default_hybrid_alpha(self, mock_get_state):
        from adapters.langchain_adapter import HVHQRetrieverSimple

        mock_get_state.return_value = MagicMock()

        retriever = HVHQRetrieverSimple()
        assert retriever.hybrid_alpha == 0.75

    @patch('routes.state.get_app_state')
    def test_get_retriever_passes_hybrid_alpha(self, mock_get_state):
        from adapters.langchain_adapter import get_retriever

        mock_get_state.return_value = MagicMock()

        retriever = get_retriever(hybrid_alpha=0.3, prefer_langchain=False)
        assert retriever.hybrid_alpha == 0.3


class TestModuleExports:
    """Test module exports from __init__.py."""

    def test_exports_available(self):
        from adapters import (
            HVHQDocument,
            HVHQRetriever,
            HVHQRetrieverSimple,
            get_retriever,
            is_langchain_available,
            LANGCHAIN_AVAILABLE,
        )

        assert HVHQDocument is not None
        assert HVHQRetriever is not None
        assert HVHQRetrieverSimple is not None
        assert get_retriever is not None
        assert is_langchain_available is not None
        assert isinstance(LANGCHAIN_AVAILABLE, bool)

    def test_all_exports(self):
        import adapters

        expected = [
            "HVHQDocument",
            "HVHQRetriever",
            "HVHQRetrieverSimple",
            "get_retriever",
            "is_langchain_available",
            "LANGCHAIN_AVAILABLE",
        ]

        for name in expected:
            assert name in adapters.__all__
