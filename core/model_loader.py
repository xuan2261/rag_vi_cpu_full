"""
Model Loading utilities cho hệ thống RAG tiếng Việt

Cung cấp các hàm để load và cache LLM, Embedding, và Reranker models.
"""

import threading
from pathlib import Path
from typing import Any, Optional, Tuple

# Lazy imports to avoid circular dependencies
_llama_cpp = None
_sentence_transformers = None
_flag_embedding = None


def _get_llama():
    global _llama_cpp
    if _llama_cpp is None:
        from llama_cpp import Llama

        _llama_cpp = Llama
    return _llama_cpp


def _get_sentence_transformer():
    global _sentence_transformers
    if _sentence_transformers is None:
        from sentence_transformers import SentenceTransformer

        _sentence_transformers = SentenceTransformer
    return _sentence_transformers


def _get_flag_reranker():
    global _flag_embedding
    if _flag_embedding is None:
        try:
            from FlagEmbedding import FlagReranker

            _flag_embedding = FlagReranker
        except ImportError:
            _flag_embedding = None
    return _flag_embedding


class ModelCache:
    """Thread-safe model cache singleton"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init_cache()
        return cls._instance

    def _init_cache(self):
        self._llm_cache = None
        self._emb_cache = None
        self._reranker_cache = None
        self._current_llm_path = None
        self._current_emb_path = None
        self._cache_lock = threading.Lock()

    @property
    def llm(self):
        return self._llm_cache

    @property
    def emb(self):
        return self._emb_cache

    @property
    def reranker(self):
        return self._reranker_cache

    @property
    def current_llm_path(self):
        return self._current_llm_path

    @property
    def current_emb_path(self):
        return self._current_emb_path

    def set_llm(self, model, path: str):
        with self._cache_lock:
            if self._llm_cache is not None:
                del self._llm_cache
            self._llm_cache = model
            self._current_llm_path = path

    def set_emb(self, model, path: str):
        with self._cache_lock:
            if self._emb_cache is not None:
                del self._emb_cache
            self._emb_cache = model
            self._current_emb_path = path

    def set_reranker(self, model):
        with self._cache_lock:
            self._reranker_cache = model

    def clear_llm(self):
        with self._cache_lock:
            if self._llm_cache is not None:
                del self._llm_cache
                self._llm_cache = None
                self._current_llm_path = None

    def clear_emb(self):
        with self._cache_lock:
            if self._emb_cache is not None:
                del self._emb_cache
                self._emb_cache = None
                self._current_emb_path = None

    def clear_all(self):
        self.clear_llm()
        self.clear_emb()
        with self._cache_lock:
            self._reranker_cache = None


def get_model_cache() -> ModelCache:
    """Get the singleton model cache instance"""
    return ModelCache()


def normalize_embedding_model_path(model_path: str, embedding_models_dir: Path) -> str:
    """
    Normalize embedding model path to avoid duplication

    Args:
        model_path: Raw model path from config or parameter
        embedding_models_dir: Base directory for embedding models

    Returns:
        Normalized path that can be used to load the model
    """
    if not model_path:
        return str(embedding_models_dir / "vietnamese-bi-encoder")

    model_path_obj = Path(model_path)

    # If it's an absolute path and exists, use it directly
    if model_path_obj.is_absolute() and model_path_obj.exists():
        return str(model_path_obj)

    # If it's a relative path that already contains the embedding models directory
    embedding_models_str = str(embedding_models_dir).replace("\\", "/")
    model_path_normalized = model_path.replace("\\", "/")

    if embedding_models_str in model_path_normalized:
        # Path already contains models/embedding/, use as-is
        return model_path
    else:
        # Path doesn't contain models/embedding/, prepend it
        return str(embedding_models_dir / model_path)


def calculate_model_size(model_path: Path) -> int:
    """Calculate total size of model files"""
    if not model_path.exists():
        return 0

    if model_path.is_file():
        return model_path.stat().st_size

    # Directory - sum all files
    return sum(f.stat().st_size for f in model_path.rglob("*") if f.is_file())


def get_model_quantization(model_name: str) -> str:
    """Extract quantization type from model name"""
    quantizations = ["Q4_K_M", "Q5_K_M", "Q8_0", "Q4_0", "Q5_0", "Q6_K"]
    for q in quantizations:
        if q in model_name:
            return q
    return "unknown"
