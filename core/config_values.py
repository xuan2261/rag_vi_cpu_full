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

# Single source of truth for the default LLM context window (tokens). Both
# RAGConfig.CTX_LEN and model_initializer's env-wins resolver reference this so
# the "unset == default" sentinel stays consistent across the two modules.
DEFAULT_CTX_LEN = 16384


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
        self.DATA_DIR = Path(os.environ.get("DATA_DIR", str(self.ROOT / "data")))          # Thu muc chua tai lieu goc
        self.INDEX_DIR = Path(os.environ.get("INDEX_DIR", str(self.ROOT / "index")))        # Thu muc chua FAISS index + BM25
        self.STATIC_DIR = Path(os.environ.get("STATIC_DIR", str(self.ROOT / "static")))      # Thu muc frontend
        self.MODELS_DIR = Path(os.environ.get("MODELS_DIR", str(self.ROOT / "models")))      # Thu muc goc chua models
        self.LLM_MODELS_DIR = self.MODELS_DIR / "model"        # GGUF models
        self.EMBEDDING_MODELS_DIR = self.MODELS_DIR / "embedding"  # Embedding models
        self.RERANKER_MODELS_DIR = self.MODELS_DIR / "reranker"  # Reranker models

        # Tao thu muc neu chua co
        self.LLM_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        self.EMBEDDING_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        self.RERANKER_MODELS_DIR.mkdir(parents=True, exist_ok=True)

        # --- Duong dan model ---
        self.GGUF_PATH = os.environ.get(                    # File GGUF cua LLM
            "GGUF_PATH", str(self.LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf")
        )
        self.EMB_MODEL_NAME = os.environ.get(               # Ten/duong dan embedding model
            "EMB_MODEL", str(self.EMBEDDING_MODELS_DIR / "vietnamese-bi-encoder")
        )
        self.RERANKER_PATH = os.environ.get(                # Duong dan reranker model
            "RERANKER_PATH", str(self.RERANKER_MODELS_DIR / "bge-reranker-v2-m3")
        )

        # --- LLM runtime ---
        self.CTX_LEN = safe_int("CTX_LEN", DEFAULT_CTX_LEN)          # Do dai context window (tokens)
        self.N_GPU_LAYERS = safe_int("N_GPU_LAYERS", 0)     # So layer offload GPU (0 = CPU only)

        # Physical cores only — hyperthreads gay contention cho LLM inference
        try:
            import psutil
            _default_threads = psutil.cpu_count(logical=False) or os.cpu_count() or 4
        except ImportError:
            _default_threads = max(1, (os.cpu_count() or 4) // 2)  # Fallback: chia 2
        self.N_THREADS = safe_int("N_THREADS", _default_threads)

        # --- LLM optimization (toi uu cho 80GB RAM) ---
        self.LLM_N_BATCH = safe_int("LLM_N_BATCH", 4096)   # 4096 = sweet spot cho CPU don, tranh cache thrashing
        self.LLM_USE_MMAP = safe_bool("LLM_USE_MMAP", True)   # Memory-map model, load nhanh hon
        self.LLM_USE_MLOCK = safe_bool("LLM_USE_MLOCK", True) # Khoa model trong RAM, tranh swap
        self.LLM_OFFLOAD_KVCACHE = safe_bool("LLM_OFFLOAD_KVCACHE", True)  # Offload KV cache len GPU

        # KV cache quantization — giam memory bandwidth, tang throughput
        self.LLM_KV_CACHE_TYPE = safe_str("LLM_KV_CACHE_TYPE", "q8_0")
        # q8_0 = sweet spot (50% less bandwidth, minimal quality loss)
        # f16 = full precision (default truoc day)
        # q4_0 = aggressive (dung khi memory tight)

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
            "qwen3": {
                "temperature": 0.7,       # Khuyen nghi chinh thuc non-thinking mode
                "top_p": 0.8,             # Khuyen nghi chinh thuc non-thinking mode
                "top_k": 20,              # Khuyen nghi chinh thuc
                "repeat_penalty": 1.1,    # Nhe, tranh language mixing
                "max_tokens": 1500,
                "system_prompt_file": "system_prompt_qwen3.txt",
                "strip_thinking": True,   # Strip <think>...</think> block
                # Context budget — balance TTFT vs accuracy
                "max_context_tokens": 1200,   # keep Qwen3 prompt/context compact; subsection filter preserves key clauses
                "max_passages": 3,            # Hard cap: 3 passages
            },
        }

        # --- Server ---
        self.HOST = safe_str("HOST", "0.0.0.0")            # Dia chi server listen
        self.PORT = safe_int("PORT", 8000)                  # Cong server
        self.RATE_LIMIT_ASK_WINDOW_SEC = safe_float("RATE_LIMIT_ASK_WINDOW_SEC", 5.0)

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
        self.RERANKER_MIN_PASSAGES = safe_int("RERANKER_MIN_PASSAGES", 3)      # So passage toi thieu phai giu lai (tang tu 2 de dam bao du context cho LLM)

        # --- Context ---
        self.MAX_CONTEXT_TOKENS = safe_int("MAX_CONTEXT_TOKENS", 4096)  # So token toi da trong context gui LLM (tang tu 2560 de chua du passage lon hon)
        self.MAX_PASSAGE_CHARS = safe_int("MAX_PASSAGE_CHARS", 3000)    # So ky tu toi da moi passage (tang tu 2000 de giu du structured content nhu dieu kien a/b/c/d)
        self.SUBSECTION_RULES_ENABLED = safe_bool("SUBSECTION_RULES_ENABLED", True)
        self.SUBSECTION_RULES_PATH = Path(os.environ.get("SUBSECTION_RULES_PATH", str(self.ROOT / "config" / "subsection_rules.yaml")))

        # --- Parallel search (Phase 5) ---
        self.USE_PARALLEL_SEARCH = safe_bool("USE_PARALLEL_SEARCH", True)    # Chay FAISS+BM25 song song
        self.PARALLEL_SEARCH_WORKERS = safe_int("PARALLEL_SEARCH_WORKERS", 4)  # So worker song song

        # --- Adaptive retrieval (AdaGReS strategy) ---
        self.ADAPTIVE_RETRIEVAL = safe_bool("ADAPTIVE_RETRIEVAL", True)
        self.ADAPTIVE_SCORE_RATIO = safe_float("ADAPTIVE_SCORE_RATIO", 0.3)    # passage < top_score * ratio => drop
        self.ADAPTIVE_GAP_THRESHOLD = safe_float("ADAPTIVE_GAP_THRESHOLD", 0.3)  # gap > threshold => cut
        self.ADAPTIVE_MIN_PASSAGES = safe_int("ADAPTIVE_MIN_PASSAGES", 2)  # luon giu it nhat n passages
        self.RETRIEVAL_RETRY_ENABLED = safe_bool("RETRIEVAL_RETRY_ENABLED", False)
        self.RETRIEVAL_RETRY_MIN_SCORE = safe_float("RETRIEVAL_RETRY_MIN_SCORE", 0.2)
        self.RETRIEVAL_RETRY_POOL_MULTIPLIER = safe_float("RETRIEVAL_RETRY_POOL_MULTIPLIER", 1.5)
        self.RETRIEVAL_RETRY_TOP_K_MULTIPLIER = safe_float("RETRIEVAL_RETRY_TOP_K_MULTIPLIER", 1.5)
        self.SELECTIVE_QUERY_EXPANSION_ENABLED = safe_bool(
            "SELECTIVE_QUERY_EXPANSION_ENABLED", False
        )
        self.SELECTIVE_QUERY_EXPANSION_MAX_VARIANTS = safe_int(
            "SELECTIVE_QUERY_EXPANSION_MAX_VARIANTS", 2
        )

        # --- Processing ---
        self.STRICT_MODE = safe_bool("STRICT_MODE", False)   # Che do nghiem ngat (chi tra loi khi du can cu)
        self.CHUNK_SIZE = safe_int("CHUNK_SIZE", 1200)       # Kich thuoc chunk (ky tu)
        self.TOP_K_DEFAULT = safe_int("TOP_K_DEFAULT", 5)    # So ket qua tra ve mac dinh
        self.CONTEXTUAL_INDEXING_ENABLED = safe_bool("CONTEXTUAL_INDEXING_ENABLED", False)
        self.CONTEXTUAL_RERANKING_ENABLED = safe_bool("CONTEXTUAL_RERANKING_ENABLED", False)

        # --- Debug settings ---
        self.DEBUG_VERBOSITY = safe_str("DEBUG_VERBOSITY", "compact")
        # compact: chi scores/timing/metadata keys (production)
        # standard: text truncated 200 chars (default)
        # verbose: full dump 1000 chars (development debugging)

        # --- System prompt ---
        prompt_file = self.ROOT / "system_prompt_vi_v6.txt"
        self.SYSTEM_PROMPT = load_text_file(prompt_file, "Luôn trả lời tiếng Việt.")

        # --- Canonical QA ---
        self.CANON_QA = self.ROOT / "canon_qa.csv"  # File cau hoi-tra loi chuan

        # --- Strict schema validation ---
        self.STRICT_CONFIG_SCHEMA = safe_str("STRICT_CONFIG_SCHEMA", "warn").lower()
        if self.STRICT_CONFIG_SCHEMA not in ("warn", "forbid"):
            self.STRICT_CONFIG_SCHEMA = "warn"

    def reload(self):
        """Hot-reload: doc lai .env va cap nhat toan bo config.
        Vi la singleton, moi module dang giu reference se thay doi ngay.

        Not locked: reload runs only on rare admin /config calls (not a hot
        path). Under the GIL each single-attr assignment is atomic and almost
        every reader reads ONE attr, so a torn read needs a reader comparing 2+
        mutually-dependent attrs DURING an interleaving reload — no such
        cross-attr invariant exists here. Build-then-swap is infeasible: this is
        a singleton whose consumers hold `self` directly, so the object the
        readers already hold cannot be swapped."""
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
        # Metadata keys — khong phai generation params
        _META_KEYS = {"system_prompt_file", "strip_thinking"}
        path_lower = llm_path.lower()
        matched_profile = None
        matched_overrides = None
        for key, overrides in self.MODEL_PROFILES.items():
            if key in path_lower:
                matched_profile = key
                matched_overrides = overrides
                params.update(
                    {k: v for k, v in overrides.items() if k not in _META_KEYS}
                )
                break
        # Expose metadata cho caller
        params["_profile_name"] = matched_profile
        params["_strip_thinking"] = (
            matched_overrides.get("strip_thinking", False)
            if matched_overrides else False
        )
        return params

    def get_system_prompt_for_model(self, llm_path: str = "") -> str:
        """Tra ve system prompt toi uu theo model dang dung.
        Neu model co system_prompt_file rieng -> load file do.
        Neu khong -> tra ve SYSTEM_PROMPT mac dinh."""
        path_lower = llm_path.lower()
        for key, overrides in self.MODEL_PROFILES.items():
            if key in path_lower:
                prompt_file = overrides.get("system_prompt_file")
                if prompt_file:
                    full_path = self.ROOT / prompt_file
                    if full_path.exists():
                        return load_text_file(full_path, self.SYSTEM_PROMPT)
                break
        return self.SYSTEM_PROMPT

    def get_context_budget_for_model(self, llm_path: str = "") -> dict:
        """Lay context budget dua tren model profile.

        Returns:
            dict: {max_context_tokens: int, max_passages: int}
        """
        defaults = {
            "max_context_tokens": getattr(self, "MAX_CONTEXT_TOKENS", 4096),
            "max_passages": 10,  # Khong gioi han mac dinh
        }

        if not llm_path:
            return defaults

        llm_lower = llm_path.lower()
        for key, profile in self.MODEL_PROFILES.items():
            if key in llm_lower:
                return {
                    "max_context_tokens": profile.get(
                        "max_context_tokens", defaults["max_context_tokens"]
                    ),
                    "max_passages": profile.get(
                        "max_passages", defaults["max_passages"]
                    ),
                }

        return defaults


# --- Singleton accessor ---
_config: Optional[RAGConfig] = None


def get_config(root_path: Optional[Path] = None) -> RAGConfig:
    """Lay singleton config instance"""
    global _config
    if _config is None:
        _config = RAGConfig(root_path)
    return _config
