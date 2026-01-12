"""
Configuration values for RAG system.
Loads all config from environment variables with defaults.
"""

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


class RAGConfig:
    """Central configuration class for RAG system"""

    _instance: Optional["RAGConfig"] = None

    def __new__(cls, root_path: Optional[Path] = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, root_path: Optional[Path] = None):
        if self._initialized:
            return
        self._initialized = True

        # Root path
        self.ROOT = root_path or Path(__file__).parent.parent
        load_dotenv(self.ROOT / ".env")

        # Directory paths
        self.DATA_DIR = self.ROOT / "data"
        self.INDEX_DIR = self.ROOT / "index"
        self.STATIC_DIR = self.ROOT / "static"
        self.MODELS_DIR = self.ROOT / "models"
        self.LLM_MODELS_DIR = self.MODELS_DIR / "model"
        self.EMBEDDING_MODELS_DIR = self.MODELS_DIR / "embedding"

        # Create directories
        self.LLM_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        self.EMBEDDING_MODELS_DIR.mkdir(parents=True, exist_ok=True)

        # Model paths
        self.GGUF_PATH = os.environ.get(
            "GGUF_PATH", str(self.LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf")
        )
        self.EMB_MODEL_NAME = os.environ.get(
            "EMB_MODEL", str(self.EMBEDDING_MODELS_DIR / "vietnamese-bi-encoder")
        )
        self.RERANKER_PATH = os.environ.get(
            "RERANKER_PATH", str(self.MODELS_DIR / "bge-reranker-v2-m3")
        )

        # LLM config
        self.CTX_LEN = self._safe_int("CTX_LEN", 8192)  # Reduced from 16384 for faster inference
        self.N_GPU_LAYERS = self._safe_int("N_GPU_LAYERS", 0)
        self.N_THREADS = self._safe_int("N_THREADS", os.cpu_count() or 4)

        # LLM optimization params (Phase 4)
        self.LLM_N_BATCH = self._safe_int("LLM_N_BATCH", 512)  # Batch size for prompt processing
        self.LLM_USE_MMAP = self._safe_bool("LLM_USE_MMAP", True)  # Memory-map model for faster loading
        self.LLM_USE_MLOCK = self._safe_bool("LLM_USE_MLOCK", False)  # Lock model in RAM (requires permissions)
        self.LLM_OFFLOAD_KVCACHE = self._safe_bool("LLM_OFFLOAD_KVCACHE", True)  # Offload KV cache to GPU (GPU only)

        # Server config
        self.HOST = os.environ.get("HOST", "0.0.0.0")
        self.PORT = self._safe_int("PORT", 8000)

        # Hybrid search config (optimized for Vietnamese legal docs)
        self.HYBRID_ALPHA = self._safe_float_range("HYBRID_ALPHA", 0.75, 0.0, 1.0)  # validated [0,1]
        self.BM25_BOOST = self._safe_float("BM25_BOOST", 1.0)  # was 0.7, full keyword matching
        self.HYBRID_POOL = self._safe_int("HYBRID_POOL", 40)  # was 60, reduced for efficiency

        # RAG Fusion config (Phase 1)
        self.USE_RAG_FUSION = self._safe_bool("USE_RAG_FUSION", False)
        self.RRF_K = self._safe_int("RRF_K", 60)
        self.MAX_QUERY_VARIANTS = self._safe_int("MAX_QUERY_VARIANTS", 3)
        self.USE_LLM_QUERY_EXPANSION = self._safe_bool("USE_LLM_QUERY_EXPANSION", True)

        # CRAG-lite config (Phase 2)
        self.USE_CRAG_EVALUATION = self._safe_bool("USE_CRAG_EVALUATION", False)
        self.CRAG_THRESHOLD = self._safe_float("CRAG_THRESHOLD", 0.5)
        self.CRAG_MAX_RETRIES = self._safe_int("CRAG_MAX_RETRIES", 1)
        self.CRAG_BATCH_SIZE = self._safe_int("CRAG_BATCH_SIZE", 5)

        # Graph RAG config (Phase 3)
        self.USE_GRAPH_RAG = self._safe_bool("USE_GRAPH_RAG", False)
        self.GRAPH_HOPS = self._safe_int("GRAPH_HOPS", 2)
        self.GRAPH_TOP_K = self._safe_int("GRAPH_TOP_K", 5)
        self.GRAPH_MERGE_WEIGHT = self._safe_float("GRAPH_MERGE_WEIGHT", 0.3)

        # Cache config
        self.CACHE_ENABLED = self._safe_bool("CACHE_ENABLED", True)
        self.CACHE_MAX_ENTRIES = self._safe_int("CACHE_MAX_ENTRIES", 1000)
        self.CACHE_TTL_SECONDS = self._safe_int("CACHE_TTL_SECONDS", 86400)  # 24h
        self.CACHE_SEMANTIC_THRESHOLD = self._safe_float("CACHE_SEMANTIC_THRESHOLD", 0.88)  # was 0.92, more cache hits

        # Phase 2: Enhanced caching config
        self.CACHE_EMBEDDING_SIZE = self._safe_int("CACHE_EMBEDDING_SIZE", 5000)  # LRU cache for embeddings
        self.CACHE_RERANK_SIZE = self._safe_int("CACHE_RERANK_SIZE", 10000)  # Cache for rerank scores
        self.CACHE_RETRIEVAL_TTL = self._safe_int("CACHE_RETRIEVAL_TTL", 1800)  # 30min TTL for retrieval cache

        # Phase 3: Reranker optimization config
        self.RERANKER_USE_GPU = self._safe_bool("RERANKER_USE_GPU", False)  # Auto-detect if possible
        self.RERANKER_USE_FP16 = self._safe_bool("RERANKER_USE_FP16", True)  # FP16 for faster inference
        self.RERANKER_BATCH_SIZE = self._safe_int("RERANKER_BATCH_SIZE", 8)  # Batch size for reranking
        self.RERANKER_MAX_CANDIDATES = self._safe_int("RERANKER_MAX_CANDIDATES", 4)  # Max candidates to fetch (was 6)
        self.RERANKER_MIN_SCORE = self._safe_float("RERANKER_MIN_SCORE", 0.15)  # Min score threshold

        # Context optimization config
        self.MAX_CONTEXT_TOKENS = self._safe_int("MAX_CONTEXT_TOKENS", 6144)  # was 12000, 50% reduction

        # Phase 5: Parallel search config
        self.USE_PARALLEL_SEARCH = self._safe_bool("USE_PARALLEL_SEARCH", True)  # Run FAISS+BM25 in parallel
        self.PARALLEL_SEARCH_WORKERS = self._safe_int("PARALLEL_SEARCH_WORKERS", 2)  # ThreadPoolExecutor workers

        # LLM Generation config
        self.MAX_TOKENS = self._safe_int("MAX_TOKENS", 600)  # Max output tokens

        # Processing config
        self.STRICT_MODE = self._safe_bool("STRICT_MODE", False)
        self.CHUNK_SIZE = self._safe_int("CHUNK_SIZE", 1200)
        self.TOP_K_DEFAULT = self._safe_int("TOP_K_DEFAULT", 5)

        # System prompt
        prompt_file = self.ROOT / "system_prompt_vi_v6.txt"
        self.SYSTEM_PROMPT = (
            prompt_file.read_text(encoding="utf-8")
            if prompt_file.exists()
            else "Luôn trả lời tiếng Việt."
        )

        # Canonical QA path
        self.CANON_QA = self.ROOT / "canon_qa.csv"

    def _safe_int(self, env_var: str, default: int) -> int:
        """Safely get int from environment"""
        try:
            return int(os.environ.get(env_var, default))
        except (ValueError, TypeError):
            return default

    def _safe_float(self, env_var: str, default: float) -> float:
        """Safely get float from environment"""
        try:
            return float(os.environ.get(env_var, default))
        except (ValueError, TypeError):
            return default

    def _safe_float_range(self, env_var: str, default: float, min_val: float, max_val: float) -> float:
        """Safely get float from environment with range validation"""
        value = self._safe_float(env_var, default)
        if value < min_val or value > max_val:
            return default
        return value

    def _safe_bool(self, env_var: str, default: bool) -> bool:
        """Safely get bool from environment"""
        val = os.environ.get(env_var, str(default)).lower()
        return val in ("true", "1", "yes", "on")


# Singleton accessor
_config: Optional[RAGConfig] = None


def get_config(root_path: Optional[Path] = None) -> RAGConfig:
    """Get singleton config instance"""
    global _config
    if _config is None:
        _config = RAGConfig(root_path)
    return _config
