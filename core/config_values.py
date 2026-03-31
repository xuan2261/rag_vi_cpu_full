"""
NGUON SU THAT DUY NHAT cho toan bo he thong RAG.
Moi config doc tu .env → os.environ → default.
Cac module khac chi can: from core.config_values import get_config
"""

import os
import threading
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from core.config_helpers import (
    load_text_file,
    safe_bool,
    safe_float,
    safe_float_range,
    safe_int,
    safe_str,
)


class RAGConfig:
    """Singleton config — nguon su that duy nhat cho he thong RAG"""

    _instance: Optional["RAGConfig"] = None
    _lock = threading.Lock()

    def __new__(cls, root_path: Optional[Path] = None):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:  # Double-check locking
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    @classmethod
    def reset(cls):
        """Reset singleton for testing"""
        with cls._lock:
            cls._instance = None

    def __init__(self, root_path: Optional[Path] = None):
        if self._initialized:
            return
        self._initialized = True
        self.ROOT = root_path or Path(__file__).parent.parent
        load_dotenv(self.ROOT / ".env")
        self._load_all()

    def _load_all(self):
        """Doc toan bo config tu env vars. Goi lai khi reload()."""

        # --- Thu muc ---
        self.DATA_DIR = self.ROOT / "data"          # Thu muc chua tai lieu goc
        self.INDEX_DIR = self.ROOT / "index"        # Thu muc chua FAISS index + BM25
        self.STATIC_DIR = self.ROOT / "static"      # Thu muc frontend
        self.MODELS_DIR = self.ROOT / "models"      # Thu muc goc chua models
        self.LLM_MODELS_DIR = self.MODELS_DIR / "model"        # GGUF models
        self.EMBEDDING_MODELS_DIR = self.MODELS_DIR / "embedding"  # Embedding models

        # Tao thu muc neu chua co
        self.LLM_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        self.EMBEDDING_MODELS_DIR.mkdir(parents=True, exist_ok=True)

        # --- Duong dan model ---
        self.GGUF_PATH = os.environ.get(                    # File GGUF cua LLM
            "GGUF_PATH", str(self.LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf")
        )
        self.EMB_MODEL_NAME = os.environ.get(               # Ten/duong dan embedding model
            "EMB_MODEL", str(self.EMBEDDING_MODELS_DIR / "vietnamese-bi-encoder")
        )
        self.RERANKER_PATH = os.environ.get(                # Duong dan reranker model
            "RERANKER_PATH", str(self.MODELS_DIR / "bge-reranker-v2-m3")
        )

        # --- LLM runtime ---
        self.CTX_LEN = safe_int("CTX_LEN", 16384)          # Do dai context window (tokens)
        self.N_GPU_LAYERS = safe_int("N_GPU_LAYERS", 0)     # So layer offload GPU (0 = CPU only)
        self.N_THREADS = safe_int("N_THREADS", os.cpu_count() or 4)  # So luong CPU threads

        # --- LLM optimization (toi uu cho 80GB RAM) ---
        self.LLM_N_BATCH = safe_int("LLM_N_BATCH", 8192)   # Batch size cho prompt processing (8192 giup cold-start nhanh hon)
        self.LLM_USE_MMAP = safe_bool("LLM_USE_MMAP", True)   # Memory-map model, load nhanh hon
        self.LLM_USE_MLOCK = safe_bool("LLM_USE_MLOCK", True) # Khoa model trong RAM, tranh swap
        self.LLM_OFFLOAD_KVCACHE = safe_bool("LLM_OFFLOAD_KVCACHE", True)  # Offload KV cache len GPU

        # --- LLM generation params (defaults, co the override theo model) ---
        self.MAX_TOKENS = safe_int("MAX_TOKENS", 1500)           # So token toi da cho cau tra loi
        self.TEMPERATURE = safe_float("TEMPERATURE", 0.1)        # Nhiet do sinh van ban (thap = chac chan hon)
        self.TOP_P = safe_float("TOP_P", 0.9)                   # Top-p sampling (nucleus sampling)
        self.REPEAT_PENALTY = safe_float("REPEAT_PENALTY", 1.15) # Phat lap tu (tang tu 1.05 de chong lap noi dung khi LLM liet ke roi tom tat lai)

        # --- Model-specific generation profiles ---
        # Override defaults theo model dang dung (detect tu llm_path)
        # Format: substring_in_path -> {param overrides}
        self.MODEL_PROFILES = {
            "arcee-vylinh": {
                "temperature": 0.25,    # Khuyen nghi tu Arcee (cao hon default 0.1)
                "max_tokens": 1024,     # Khuyen nghi tu Arcee (thap hon default 1500)
                "repeat_penalty": 1.1,  # Model 3B DPO da chong lap tot, khong can phat manh
            },
            "vi-qwen2": {
                "temperature": 0.1,     # Khuyen nghi tu AITeamVN
                "max_tokens": 1024,     # Tang tu 800 → tranh cat output truoc muc d) Thanh tich
                "repeat_penalty": 1.15, # Giu nguyen
            },
        }

        # --- Server ---
        self.HOST = safe_str("HOST", "0.0.0.0")            # Dia chi server listen
        self.PORT = safe_int("PORT", 8000)                  # Cong server

        # --- Tim kiem hybrid (FAISS semantic + BM25 keyword) ---
        self.HYBRID_ALPHA = safe_float_range("HYBRID_ALPHA", 0.85, 0.0, 1.0)  # Ty trong FAISS (0=BM25, 1=FAISS)
        self.BM25_BOOST = safe_float("BM25_BOOST", 0.5)    # He so tang BM25 score
        self.HYBRID_POOL = safe_int("HYBRID_POOL", 50)      # So ung vien lay tu moi nguon truoc rerank

        # --- RAG Fusion (Phase 1) ---
        self.USE_RAG_FUSION = safe_bool("USE_RAG_FUSION", False)         # Bat/tat RAG Fusion
        self.RRF_K = safe_int("RRF_K", 60)                              # Hang so K trong Reciprocal Rank Fusion
        self.MAX_QUERY_VARIANTS = safe_int("MAX_QUERY_VARIANTS", 3)      # So bien the query tao ra
        self.USE_LLM_QUERY_EXPANSION = safe_bool("USE_LLM_QUERY_EXPANSION", True)  # Dung LLM mo rong query

        # --- CRAG-lite (Phase 2) ---
        self.USE_CRAG_EVALUATION = safe_bool("USE_CRAG_EVALUATION", False)  # Bat/tat CRAG evaluation
        self.CRAG_THRESHOLD = safe_float("CRAG_THRESHOLD", 0.5)            # Nguong diem CRAG
        self.CRAG_MAX_RETRIES = safe_int("CRAG_MAX_RETRIES", 1)            # So lan thu lai khi CRAG fail
        self.CRAG_BATCH_SIZE = safe_int("CRAG_BATCH_SIZE", 5)              # Batch size danh gia CRAG

        # --- Graph RAG (Phase 3) ---
        self.USE_GRAPH_RAG = safe_bool("USE_GRAPH_RAG", False)       # Bat/tat Graph RAG
        self.GRAPH_HOPS = safe_int("GRAPH_HOPS", 2)                  # So buoc nhay trong do thi
        self.GRAPH_TOP_K = safe_int("GRAPH_TOP_K", 5)                # Top-K node lay tu graph
        self.GRAPH_MERGE_WEIGHT = safe_float("GRAPH_MERGE_WEIGHT", 0.3)  # Trong so merge graph vao ket qua

        # --- Cache (toi uu cho 80GB RAM) ---
        self.CACHE_ENABLED = safe_bool("CACHE_ENABLED", True)       # Bat/tat cache
        self.CACHE_MAX_ENTRIES = safe_int("CACHE_MAX_ENTRIES", 5000) # So entry toi da trong cache
        self.CACHE_TTL_SECONDS = safe_int("CACHE_TTL_SECONDS", 86400)  # Thoi gian song cache (24h)
        self.CACHE_SEMANTIC_THRESHOLD = safe_float("CACHE_SEMANTIC_THRESHOLD", 0.88)  # Nguong tuong dong de cache hit

        # --- Enhanced caching (Phase 2) ---
        self.CACHE_EMBEDDING_SIZE = safe_int("CACHE_EMBEDDING_SIZE", 20000)  # Kich thuoc cache embedding
        self.CACHE_RERANK_SIZE = safe_int("CACHE_RERANK_SIZE", 50000)        # Kich thuoc cache rerank
        self.CACHE_RETRIEVAL_TTL = safe_int("CACHE_RETRIEVAL_TTL", 1800)     # TTL cache retrieval (30 phut)

        # --- Reranker optimization (Phase 3) ---
        self.RERANKER_USE_GPU = safe_bool("RERANKER_USE_GPU", False)     # Chay reranker tren GPU
        self.RERANKER_USE_FP16 = safe_bool("RERANKER_USE_FP16", True)    # Dung FP16 cho reranker (nhanh hon)
        self.RERANKER_BATCH_SIZE = safe_int("RERANKER_BATCH_SIZE", 16)   # Batch size reranker
        self.RERANKER_MAX_CANDIDATES = safe_int("RERANKER_MAX_CANDIDATES", 15)  # So ung vien toi da qua reranker (tang tu 8 de tang recall cho KB co nhieu chunk tuong tu)
        self.RERANKER_MIN_SCORE = safe_float("RERANKER_MIN_SCORE", 0.2)       # Diem toi thieu de giu lai (tang tu 0.15 de loc som hon)
        self.RERANKER_MIN_PASSAGES = safe_int("RERANKER_MIN_PASSAGES", 2)      # So passage toi thieu phai giu lai

        # --- Context ---
        self.MAX_CONTEXT_TOKENS = safe_int("MAX_CONTEXT_TOKENS", 4096)  # So token toi da trong context gui LLM (tang tu 2560 de chua du passage lon hon)
        self.MAX_PASSAGE_CHARS = safe_int("MAX_PASSAGE_CHARS", 3000)    # So ky tu toi da moi passage truoc khi gui LLM (tang tu 1200 de giu du a/b/c/d structured content)

        # --- Parallel search (Phase 5) ---
        self.USE_PARALLEL_SEARCH = safe_bool("USE_PARALLEL_SEARCH", True)    # Chay FAISS+BM25 song song
        self.PARALLEL_SEARCH_WORKERS = safe_int("PARALLEL_SEARCH_WORKERS", 4)  # So worker song song

        # --- Processing ---
        self.STRICT_MODE = safe_bool("STRICT_MODE", False)   # Che do nghiem ngat (chi tra loi khi du can cu)
        self.CHUNK_SIZE = safe_int("CHUNK_SIZE", 1200)       # Kich thuoc chunk (ky tu)
        self.TOP_K_DEFAULT = safe_int("TOP_K_DEFAULT", 5)    # So ket qua tra ve mac dinh

        # --- System prompt ---
        prompt_file = self.ROOT / "system_prompt_vi_v6.txt"
        self.SYSTEM_PROMPT = load_text_file(prompt_file, "Luôn trả lời tiếng Việt.")

        # --- Canonical QA ---
        self.CANON_QA = self.ROOT / "canon_qa.csv"  # File cau hoi-tra loi chuan

    def reload(self):
        """Hot-reload: doc lai .env va cap nhat toan bo config.
        Vi la singleton, moi module dang giu reference se thay doi ngay."""
        load_dotenv(self.ROOT / ".env", override=True)
        self._load_all()

    def get_generation_params(self, llm_path: str = "") -> dict:
        """Tra ve generation params toi uu theo model dang dung.
        Match model profile dua tren substring trong llm_path.
        Neu khong match -> tra ve defaults."""
        params = {
            "temperature": self.TEMPERATURE,
            "max_tokens": self.MAX_TOKENS,
            "top_p": self.TOP_P,
            "repeat_penalty": self.REPEAT_PENALTY,
        }
        path_lower = llm_path.lower()
        for key, overrides in self.MODEL_PROFILES.items():
            if key in path_lower:
                params.update(overrides)
                break
        return params


# --- Singleton accessor ---
_config: Optional[RAGConfig] = None


def get_config(root_path: Optional[Path] = None) -> RAGConfig:
    """Lay singleton config instance"""
    global _config
    if _config is None:
        _config = RAGConfig(root_path)
    return _config
