"""
=============================================================================
                    HỆ THỐNG RAG TIẾNG VIỆT - KHOA KỸ THUẬT CƠ SỞ
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================

Hệ thống Retrieval-Augmented Generation (RAG) với các tính năng nâng cao:
- Tìm kiếm hybrid (FAISS + BM25)
- Reranking với FlagEmbedding
- Multi-hop reasoning
- Advanced logging và performance tracking
- Step-by-step debugging system
- Model performance comparison

Tác giả: Khoa Kỹ thuật Cơ sở - Học viện Hải quân
Phiên bản: 2.0 - Advanced RAG System
"""

import argparse
import glob
import json
import os
import pickle
import re
import threading
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterator, List

import faiss
import numpy as np
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, File, Query, UploadFile
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from llama_cpp import Llama
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

# Import App Config Manager for settings persistence
from app_config import get_app_config
from core.chunking import legal_chunk_article_based
from core.config import (
    safe_bool_from_env as _safe_bool,
)
from core.config import (
    safe_float_from_env as _safe_float,
)
from core.config import (
    safe_int_from_env as _safe_int,
)
from core.config import (
    safe_str_from_env,
)
from core.constants import RE_ARTICLE, RE_SECTION, ROLE_HINTS, ROLE_KEYWORDS
from core.context import filter_context_by_query_intent
from core.kb_utils import (
    calculate_chunk_statistics,
    calculate_quality_metrics,
    update_kb_metadata_enhanced,
)
from core.model_loader import normalize_embedding_model_path as core_normalize_emb_path
from core.qa import try_canonical_answer as core_try_canonical_answer
from core.query import (
    EDU_EXPANSIONS,
    ROLE_EXPANSIONS,
    detect_role_from_query,
    expand_query,
)
from core.query import (
    decompose_query as core_decompose_query,
)
from core.search import (
    format_context_with_token_limit as core_format_context_with_token_limit,
)
from core.search import (
    multi_hop_context as core_multi_hop_context,
)
from core.search import (
    reorder_context as core_reorder_context,
)
from core.rrf_fusion import rag_fusion_search
from core.crag_evaluation import crag_lite_pipeline
from core.async_search import parallel_search_sync
from core.text_processing import (
    clean_response_text,
    estimate_tokens,
    nice_title,
    normalize_text,
    tokenize_vi,
)
from core.conversation_memory import get_conversation_manager

# Import KB Manager for advanced Knowledge Base management
from kb_manager import get_kb_manager
from model_performance_tracker import ModelInfo, model_tracker
from rag_debugger import rag_debugger

# Import advanced logging, performance tracking, and debugging systems
from rag_logger import rag_logger

# Import Vietnamese error messages
from utils.error_messages import (
    get_error_message,
    get_info_message,
    get_success_message,
)

try:
    from FlagEmbedding import FlagReranker
except Exception:
    FlagReranker = None

try:
    from rank_bm25 import BM25Okapi
except Exception:
    BM25Okapi = None

# =============================================================================
#                           CẤU HÌNH HỆ THỐNG
# =============================================================================

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

# ---------- Advanced Logging System ----------

# ---------- Directory Config ----------
DATA_DIR = ROOT / "data"
INDEX_DIR = ROOT / "index"
STATIC_DIR = ROOT / "static"
MODELS_DIR = ROOT / "models"

# ---------- Model Paths ----------
LLM_MODELS_DIR = MODELS_DIR / "model"
EMBEDDING_MODELS_DIR = MODELS_DIR / "embedding"

# Create model dirs
LLM_MODELS_DIR.mkdir(parents=True, exist_ok=True)
EMBEDDING_MODELS_DIR.mkdir(parents=True, exist_ok=True)

# Initialize App Config Manager
try:
    app_config = get_app_config()
    rag_logger.info("INIT", "App Config Manager initialized successfully")
except Exception as e:
    rag_logger.error("INIT", f"Failed to initialize App Config Manager: {e}")
    app_config = None

# Initialize KB Manager
try:
    kb_manager = get_kb_manager(ROOT, DATA_DIR, INDEX_DIR)
    rag_logger.info("INIT", "KB Manager initialized successfully")
except Exception as e:
    rag_logger.error("INIT", f"Failed to initialize KB Manager: {e}")
    kb_manager = None

# ---------- Default Models ----------
rag_logger.info("STARTUP", "Loading model configurations...")
GGUF_PATH = os.environ.get(
    "GGUF_PATH", str(LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf")
)
EMB_MODEL_NAME = os.environ.get(
    "EMB_MODEL", str(EMBEDDING_MODELS_DIR / "vietnamese-bi-encoder")
)
RERANKER_PATH = os.environ.get("RERANKER_PATH", str(MODELS_DIR / "bge-reranker-v2-m3"))
rag_logger.info("STARTUP", "Model configurations loaded")


# Config helpers with logging
def safe_int_from_env(env_var, default_value):
    return _safe_int(env_var, default_value, rag_logger)


def safe_float_from_env(env_var, default_value):
    return _safe_float(env_var, default_value, rag_logger)


def safe_bool_from_env(env_var, default_value):
    return _safe_bool(env_var, default_value)


# ---------- LLM Config ----------
CTX_LEN = safe_int_from_env("CTX_LEN", 16384)
N_GPU_LAYERS = safe_int_from_env("N_GPU_LAYERS", 0)
N_THREADS = safe_int_from_env("N_THREADS", os.cpu_count() or 4)

# ---------- Server Config ----------
HOST = safe_str_from_env("HOST", "0.0.0.0")
PORT = safe_int_from_env("PORT", 8000)

# ---------- Hybrid Search Config ----------
HYBRID_ALPHA = safe_float_from_env("HYBRID_ALPHA", 0.9)
BM25_BOOST = safe_float_from_env("BM25_BOOST", 0.7)
HYBRID_POOL = safe_int_from_env("HYBRID_POOL", 60)

# ---------- RAG Fusion Config (Phase 1) ----------
USE_RAG_FUSION = safe_bool_from_env("USE_RAG_FUSION", False)
RRF_K = safe_int_from_env("RRF_K", 60)
MAX_QUERY_VARIANTS = safe_int_from_env("MAX_QUERY_VARIANTS", 3)
USE_LLM_QUERY_EXPANSION = safe_bool_from_env("USE_LLM_QUERY_EXPANSION", True)

# ---------- CRAG-lite Config (Phase 2) ----------
USE_CRAG_EVALUATION = safe_bool_from_env("USE_CRAG_EVALUATION", False)
CRAG_THRESHOLD = safe_float_from_env("CRAG_THRESHOLD", 0.5)
CRAG_MAX_RETRIES = safe_int_from_env("CRAG_MAX_RETRIES", 1)
CRAG_BATCH_SIZE = safe_int_from_env("CRAG_BATCH_SIZE", 5)

# ---------- Processing Config ----------
STRICT_MODE = safe_bool_from_env("STRICT_MODE", False)
CHUNK_SIZE = safe_int_from_env("CHUNK_SIZE", 1200)
TOP_K_DEFAULT = safe_int_from_env("TOP_K_DEFAULT", 5)

# ---------- Prompts & QA ----------
rag_logger.info("STARTUP", "Loading system prompt...")
SYSTEM_PROMPT = (
    (ROOT / "system_prompt_vi_v6.txt").read_text(encoding="utf-8")
    if (ROOT / "system_prompt_vi_v6.txt").exists()
    else "Luôn trả lời tiếng Việt."
)
rag_logger.info("STARTUP", "System prompt loaded")
CANON_QA = ROOT / "canon_qa.csv"
rag_logger.info("STARTUP", "Configuration loading completed")

# =============================================================================
#                           UTILITY FUNCTIONS
# =============================================================================
rag_logger.info("STARTUP", "Defining utility functions...")


def kb_paths(kb: str):
    """Get index file paths for knowledge base (faiss, metadata, bm25)"""
    if kb_manager is None:
        # Fallback to legacy structure
        fi = INDEX_DIR / f"regulations_{kb}.faiss"
        mj = INDEX_DIR / f"meta_{kb}.json"
        bm = INDEX_DIR / f"bm25_{kb}.pkl"
        return fi, mj, bm

    # Check if KB uses legacy structure
    if kb_manager.is_legacy_structure(kb):
        # Auto-migrate if possible
        rag_logger.info("KB_PATHS", f"Attempting auto-migration for legacy KB: {kb}")
        if kb_manager.migrate_legacy_kb(kb):
            rag_logger.info(
                "KB_PATHS", f"Successfully migrated KB {kb} to new structure"
            )
        else:
            rag_logger.warning(
                "KB_PATHS", f"Failed to migrate KB {kb}, using legacy paths"
            )
            return kb_manager.get_kb_paths_legacy(kb)

    # Use new structure
    faiss_path, metadata_path, bm25_path, _, _ = kb_manager.get_kb_paths_new(kb)
    return faiss_path, metadata_path, bm25_path


def list_kbs():
    """List all available knowledge bases"""
    if kb_manager is not None:
        return kb_manager.list_kbs()

    # Fallback to legacy method
    kbs = set(["default"])
    if DATA_DIR.exists():
        for p in DATA_DIR.iterdir():
            if p.is_dir():
                kbs.add(p.name)
    for p in INDEX_DIR.glob("regulations_*.faiss"):
        kbs.add(p.stem.replace("regulations_", ""))
    return sorted(kbs)


# Global model cache
_llm_cache = None
_emb_cache = None
_index_cache = {}
_cache_lock = threading.Lock()

# Current model paths - will be updated from config
_current_llm_path = GGUF_PATH
_current_emb_path = EMB_MODEL_NAME

# Load saved model paths from config
rag_logger.info("STARTUP", "Loading saved model paths from config...")
if app_config is not None:
    rag_logger.info("STARTUP", "Getting saved LLM model path...")
    saved_llm_path = app_config.get_setting("llm_model_path")
    rag_logger.info("STARTUP", "Getting saved embedding model path...")
    saved_emb_path = app_config.get_setting("embedding_model_path")

    rag_logger.info("STARTUP", "Checking LLM model path...")
    if saved_llm_path and Path(saved_llm_path).exists():
        _current_llm_path = saved_llm_path
        rag_logger.info("INIT", f"Loaded saved LLM model path: {saved_llm_path}")

    rag_logger.info("STARTUP", "Checking embedding model path...")
    if saved_emb_path and Path(saved_emb_path).exists():
        _current_emb_path = saved_emb_path
        rag_logger.info("INIT", f"Loaded saved embedding model path: {saved_emb_path}")

    rag_logger.info("STARTUP", "Updating config with current paths...")
    # Update config with current paths if they weren't saved
    # FIXED: Config system no longer causes blocking
    try:
        if not saved_llm_path:
            rag_logger.info("STARTUP", "Setting LLM model path in config...")
            app_config.set_setting("llm_model_path", _current_llm_path)
            rag_logger.info("STARTUP", "LLM model path set successfully")
        if not saved_emb_path:
            rag_logger.info("STARTUP", "Setting embedding model path in config...")
            app_config.set_setting("embedding_model_path", _current_emb_path)
            rag_logger.info("STARTUP", "Embedding model path set successfully")
    except Exception as e:
        rag_logger.warning("STARTUP", f"Failed to update config: {e}")
        import traceback

        rag_logger.warning(
            "STARTUP", f"Config update traceback: {traceback.format_exc()}"
        )
    rag_logger.info("STARTUP", "Model paths configuration completed")


def normalize_llm_model_path(model_path: str) -> str:
    """Normalize LLM model path to ensure consistent comparison"""
    if not model_path:
        return str(LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf")

    model_path_obj = Path(model_path)

    # Resolve to absolute path for consistent comparison
    if model_path_obj.is_absolute():
        return str(model_path_obj.resolve())

    # If relative, try to find in LLM_MODELS_DIR
    full_path = LLM_MODELS_DIR / model_path
    if full_path.exists():
        return str(full_path.resolve())

    # Return resolved path even if doesn't exist (will error later)
    return str(model_path_obj.resolve())


def load_llm(model_path=None):
    """Load LLM model with caching and performance tracking.

    Phase 4 optimizations:
    - Configurable n_batch for prompt processing speed
    - use_mmap for faster model loading
    - use_mlock for keeping model in RAM (optional)
    - offload_kqv for GPU KV cache offloading
    - Warmup after loading for consistent first-query latency
    """
    global _llm_cache, _current_llm_path
    if model_path is None:
        model_path = _current_llm_path

    # Normalize path to avoid reload due to path format differences
    model_path = normalize_llm_model_path(model_path)
    cached_path = normalize_llm_model_path(_current_llm_path) if _current_llm_path else None

    # Check if reload needed (compare normalized paths)
    if _llm_cache is None or model_path != cached_path:
        with _cache_lock:
            # Double-check with normalized paths
            cached_path_inner = normalize_llm_model_path(_current_llm_path) if _current_llm_path else None
            if _llm_cache is None or model_path != cached_path_inner:
                # Check file exists
                model_file = Path(model_path)
                if not model_file.exists():
                    # Try LLM models dir if relative path
                    if not model_file.is_absolute():
                        model_file = LLM_MODELS_DIR / model_path
                        model_path = str(model_file)

                    if not model_file.exists():
                        raise RuntimeError(f"Không tìm thấy GGUF model: {model_path}")

                # Get LLM optimization params from config (Phase 4)
                from core.config_values import get_config
                config = get_config()
                n_batch = config.LLM_N_BATCH
                use_mmap = config.LLM_USE_MMAP
                use_mlock = config.LLM_USE_MLOCK
                offload_kqv = config.LLM_OFFLOAD_KVCACHE and N_GPU_LAYERS > 0

                # Register for performance tracking
                model_info = ModelInfo(
                    name=model_file.stem,
                    path=str(model_path),
                    type="llm",
                    size_bytes=model_file.stat().st_size if model_file.exists() else 0,
                    quantization="Q4_K_M" if "Q4_K_M" in model_file.name else "unknown",
                )
                model_id = model_tracker.register_model(model_info)

                # Start tracking session
                session_id = model_tracker.start_session(
                    model_id,
                    "model_loading",
                    {
                        "model_path": model_path,
                        "context_length": CTX_LEN,
                        "gpu_layers": N_GPU_LAYERS,
                        "n_batch": n_batch,
                        "use_mmap": use_mmap,
                        "use_mlock": use_mlock,
                        "offload_kqv": offload_kqv,
                    },
                )

                rag_logger.model_loading(f"Đang tải LLM model: {model_path}")
                rag_logger.model_loading(
                    f"LLM params: n_batch={n_batch}, use_mmap={use_mmap}, "
                    f"use_mlock={use_mlock}, offload_kqv={offload_kqv}"
                )

                # Release old model memory
                if _llm_cache is not None:
                    del _llm_cache

                # Get context length from config or use default
                context_length = CTX_LEN  # Default fallback
                if app_config is not None:
                    try:
                        context_length = (
                            app_config.get_setting("context_length") or CTX_LEN
                        )
                        rag_logger.model_loading(
                            f"Using context_length from config: {context_length}"
                        )
                    except Exception as e:
                        rag_logger.warning(
                            "MODEL", f"Failed to get context_length from config: {e}"
                        )

                # Build Llama constructor kwargs
                llama_kwargs = {
                    "model_path": model_path,
                    "n_ctx": context_length,
                    "n_gpu_layers": N_GPU_LAYERS,
                    "n_threads": N_THREADS,
                    "n_batch": n_batch,
                    "use_mmap": use_mmap,
                    "use_mlock": use_mlock,
                    "verbose": False,
                }

                # Add offload_kqv only if GPU layers > 0 (GPU mode)
                if N_GPU_LAYERS > 0 and offload_kqv:
                    llama_kwargs["offload_kqv"] = True

                # Load new model with optimized params
                _llm_cache = Llama(**llama_kwargs)
                _current_llm_path = model_path

                # End performance tracking
                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(
                    f"LLM model đã tải thành công - thời gian={load_metrics.get('response_time', 0):.3f}s"
                )

                # Warmup: Run a short inference to initialize internal states
                try:
                    rag_logger.model_loading("Running LLM warmup...")
                    _llm_cache.create_chat_completion(
                        messages=[{"role": "user", "content": "Hi"}],
                        max_tokens=1,
                        temperature=0.0,
                    )
                    rag_logger.model_loading("LLM warmup completed")
                except Exception as e:
                    rag_logger.warning("MODEL", f"LLM warmup failed (non-critical): {e}")

    return _llm_cache


def normalize_embedding_model_path(model_path: str) -> str:
    """Wrapper for core normalize function with local EMBEDDING_MODELS_DIR"""
    return core_normalize_emb_path(model_path, EMBEDDING_MODELS_DIR)


def load_emb(model_path=None):
    """Load Embedding model with caching and performance tracking"""
    global _emb_cache, _current_emb_path
    if model_path is None:
        model_path = _current_emb_path

    # Normalize the model path to avoid duplication
    model_path = normalize_embedding_model_path(model_path)

    # Check if reload needed
    if _emb_cache is None or model_path != _current_emb_path:
        with _cache_lock:
            if (
                _emb_cache is None or model_path != _current_emb_path
            ):  # Double-check locking
                # Process model path
                model_path_obj = Path(model_path)
                if not model_path_obj.exists():
                    raise RuntimeError(f"Không tìm thấy embedding model: {model_path}")

                # Calculate model size (directory)
                model_size = 0
                if model_path_obj.exists() and model_path_obj.is_dir():
                    model_size = sum(
                        f.stat().st_size
                        for f in model_path_obj.rglob("*")
                        if f.is_file()
                    )

                # Register for performance tracking
                model_info = ModelInfo(
                    name=model_path_obj.name,
                    path=str(model_path),
                    type="embedding",
                    size_bytes=model_size,
                )
                model_id = model_tracker.register_model(model_info)

                # Start tracking session
                session_id = model_tracker.start_session(
                    model_id, "model_loading", {"model_path": model_path}
                )

                rag_logger.model_loading(f"Đang tải embedding model: {model_path}")
                # Release old model memory
                if _emb_cache is not None:
                    del _emb_cache

                # Load new model
                _emb_cache = SentenceTransformer(model_path)
                _current_emb_path = model_path

                # End performance tracking
                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(
                    f"Embedding model đã tải thành công - thời gian={load_metrics.get('response_time', 0):.3f}s"
                )

    return _emb_cache


# Reranker singleton cache
_reranker_cache = None


def load_reranker():
    """Load reranker with singleton caching, GPU support, and FP16 optimization"""
    global _reranker_cache
    if _reranker_cache is not None:
        return _reranker_cache
    if FlagReranker is None:
        rag_logger.warning("RERANK", "FlagEmbedding not installed; reranker OFF")
        return None

    # Phase 3: Get reranker config
    from core.config_values import get_config
    config = get_config()
    use_gpu = config.RERANKER_USE_GPU
    use_fp16 = config.RERANKER_USE_FP16

    # Auto-detect GPU if enabled
    device = "cpu"
    if use_gpu:
        try:
            import torch
            if torch.cuda.is_available():
                device = "cuda"
                rag_logger.info("RERANK", "GPU detected, using CUDA for reranker")
            else:
                rag_logger.info("RERANK", "GPU requested but not available, falling back to CPU")
                use_fp16 = False  # FP16 not beneficial on CPU
        except ImportError:
            rag_logger.info("RERANK", "PyTorch not available, using CPU")
            use_fp16 = False

    # CPU doesn't benefit from FP16
    if device == "cpu":
        use_fp16 = False

    try:
        # Try loading with device parameter (newer FlagEmbedding versions)
        try:
            _reranker_cache = FlagReranker(RERANKER_PATH, use_fp16=use_fp16, device=device)
            rag_logger.model_loading(f"Reranker loaded: {RERANKER_PATH} (device={device}, fp16={use_fp16})")
        except TypeError:
            # Fallback for older versions without device parameter
            _reranker_cache = FlagReranker(RERANKER_PATH, use_fp16=use_fp16)
            rag_logger.model_loading(f"Reranker loaded: {RERANKER_PATH} (fp16={use_fp16}, device param not supported)")
        return _reranker_cache
    except Exception as e:
        # Fallback to basic loading if GPU/FP16 fails
        if use_gpu or use_fp16:
            rag_logger.warning("RERANK", f"GPU/FP16 loading failed: {e}, trying CPU fallback")
            try:
                _reranker_cache = FlagReranker(RERANKER_PATH, use_fp16=False)
                rag_logger.model_loading(f"Reranker loaded (CPU fallback): {RERANKER_PATH}")
                return _reranker_cache
            except Exception as e2:
                rag_logger.error("RERANK", f"CPU fallback also failed: {e2}; reranker OFF")
                return None
        rag_logger.error("RERANK", f"Failed to load: {e}; reranker OFF")
        return None


def load_index(kb: str):
    """Load index with caching"""
    global _index_cache

    # Check cache first
    if kb in _index_cache:
        return _index_cache[kb]

    with _cache_lock:
        # Double-check locking
        if kb in _index_cache:
            return _index_cache[kb]

        fi, mj, bm = kb_paths(kb)
        if not fi.exists() or not mj.exists():
            raise RuntimeError(
                f"KB '{kb}' chưa có chỉ mục. Hãy build: python index_and_run.py --build-index --kb {kb}"
            )

        rag_logger.info("INDEX", f"Loading index for KB: {kb}")
        index = faiss.read_index(str(fi))
        chunks = json.loads(mj.read_text(encoding="utf-8"))["chunks"]
        bm25 = None
        if bm.exists() and BM25Okapi is not None:
            with open(bm, "rb") as f:
                bm25 = pickle.load(f).get("bm25")

        # Cache the result
        _index_cache[kb] = (index, chunks, bm25)
        rag_logger.info("INDEX", f"Index cached for KB: {kb}")

    return _index_cache[kb]


def load_docs_for_kb(kb: str):
    docs = []
    base = DATA_DIR if kb == "default" else DATA_DIR / kb
    if not base.exists():
        return []
    for p in glob.glob(str(base / "**/*"), recursive=True):
        if os.path.isdir(p):
            continue
        ext = p.lower().split(".")[-1]
        text = ""
        if ext in ["txt", "md"]:
            text = Path(p).read_text(encoding="utf-8", errors="ignore")
        elif ext == "docx":
            try:
                from docx import Document

                d = Document(p)
                text = "\n".join([para.text for para in d.paragraphs])
            except Exception:
                continue
        elif ext == "pdf":
            try:
                import pypdf

                pdf = pypdf.PdfReader(p)
                text = "\n".join([page.extract_text() or "" for page in pdf.pages])
            except Exception:
                continue
        else:
            continue
        # FIXED: Don't normalize text to preserve line breaks for article-based chunking
        docs.append({"path": p, "text": text})
    return docs


def clear_index_cache(kb: str | None = None):
    """Clear index cache for specific KB or all KBs"""
    global _index_cache
    with _cache_lock:
        if kb is None:
            _index_cache.clear()
            rag_logger.info("CACHE", "Cleared all index cache")
        elif kb in _index_cache:
            del _index_cache[kb]
            rag_logger.info("CACHE", f"Cleared index cache for KB: {kb}")


def build_index_for_kb(kb: str):
    """Build index for Knowledge Base with metadata tracking and consistency checking"""
    import time

    start_time = time.perf_counter()

    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    # Check embedding consistency if KB Manager is available
    if kb_manager is not None:
        current_model_path = _current_emb_path
        consistency_check = kb_manager.check_embedding_consistency(
            kb, current_model_path
        )

        if not consistency_check["consistent"]:
            rag_logger.warning(
                "BUILD_INDEX",
                f"Embedding model inconsistency detected for KB '{kb}': {consistency_check['message']}",
            )
            rag_logger.warning(
                "BUILD_INDEX",
                f"Stored model: {consistency_check.get('stored_model', 'unknown')}",
            )
            rag_logger.warning(
                "BUILD_INDEX",
                f"Current model: {consistency_check.get('current_model', 'unknown')}",
            )
            rag_logger.warning(
                "BUILD_INDEX",
                "This may affect search quality. Consider using the same embedding model.",
            )

    # Load documents and create chunks
    docs = load_docs_for_kb(kb)
    chunks = []
    total_size_bytes = 0

    for d in docs:
        # FIXED: Use article-based chunking to avoid role-rank confusion
        chunks.extend(legal_chunk_article_based(d["text"], d["path"]))
        total_size_bytes += len(d["text"].encode("utf-8"))

    if not chunks:
        raise RuntimeError(
            f"KB '{kb}': không tìm thấy tài liệu trong data/{'' if kb == 'default' else kb + '/'}"
        )

    # Load embedding model and create embeddings
    emb_model = load_emb()
    texts = [c["text"] for c in chunks]
    embs = emb_model.encode(
        texts, batch_size=64, show_progress_bar=True, normalize_embeddings=True
    )
    embs = np.asarray(embs, dtype="float32")

    # Create FAISS index
    index = faiss.IndexFlatIP(embs.shape[1])
    index.add(embs)  # type: ignore

    # Get paths and save index files
    fi, mj, bm = kb_paths(kb)

    # Ensure parent directories exist
    fi.parent.mkdir(parents=True, exist_ok=True)
    mj.parent.mkdir(parents=True, exist_ok=True)

    # Save FAISS index
    faiss.write_index(index, str(fi))

    # Save chunks metadata
    mj.write_text(json.dumps({"chunks": chunks}, ensure_ascii=False), encoding="utf-8")

    # Save BM25 index if available
    if BM25Okapi is not None:
        corpus = [tokenize_vi(c["text"]) for c in chunks]
        bm25 = BM25Okapi(corpus)
        bm.parent.mkdir(parents=True, exist_ok=True)
        with open(bm, "wb") as f:
            pickle.dump({"bm25": bm25}, f)

    # Calculate build duration
    build_duration = time.perf_counter() - start_time

    # Calculate quality metrics and statistics
    quality_metrics = calculate_quality_metrics(chunks, embs)
    statistics = calculate_chunk_statistics(chunks)

    # Update KB metadata if KB Manager is available
    if kb_manager is not None:
        model_name = Path(_current_emb_path).name
        embedding_dimension = embs.shape[1]
        total_documents = len(docs)

        # Enhanced metadata update with quality metrics
        success = update_kb_metadata_enhanced(
            kb_manager=kb_manager,
            kb_name=kb,
            embedding_model_name=model_name,
            embedding_model_path=_current_emb_path,
            embedding_dimension=embedding_dimension,
            total_documents=total_documents,
            total_chunks=len(chunks),
            total_size_bytes=total_size_bytes,
            build_duration=build_duration,
            docs=docs,
            chunks=chunks,
            quality_metrics=quality_metrics,
            statistics=statistics,
        )

        if success:
            rag_logger.info(
                "BUILD_INDEX",
                f"Updated enhanced metadata for KB '{kb}' - model: {model_name}, "
                f"docs: {total_documents}, chunks: {len(chunks)}, "
                f"dimension: {embedding_dimension}, duration: {build_duration:.2f}s, "
                f"quality_score: {quality_metrics.get('overall_score', 0):.2f}",
            )
        else:
            rag_logger.warning(
                "BUILD_INDEX", f"Failed to update enhanced metadata for KB '{kb}'"
            )

    # Clear cache for this KB to force reload
    clear_index_cache(kb)

    rag_logger.info(
        "BUILD_INDEX",
        f"Successfully built index for KB '{kb}' with {len(chunks)} chunks",
    )
    return len(chunks)


# =============================================================================
#                           QUERY EXPANSION - CHUYÊN BIỆT CHO CHỨC DANH
# =============================================================================

# EDU_EXPANSIONS, ROLE_EXPANSIONS imported from core.query


def format_context_with_token_limit(items, max_tokens=6000):
    """Wrapper for core format_context_with_token_limit with rag_logger"""
    return core_format_context_with_token_limit(items, max_tokens, logger=rag_logger)


def reorder_context(items: List[Dict]) -> List[Dict]:
    """Wrapper for core reorder_context with rag_logger"""
    return core_reorder_context(items, logger=rag_logger)


# =============================================================================
#                           RAG PIPELINE - HYBRID SEARCH
# =============================================================================


@rag_debugger.trace_function()
def hybrid_search(
    query,
    index,
    bm25,
    chunks,
    emb_model,
    top_k=5,
    pool=None,
    alpha=None,
    bm25_boost=None,
    session_id=None,
    use_parallel=None,
):
    """Hybrid search combining FAISS vector search and BM25 keyword search

    Args:
        use_parallel: If True, run FAISS and BM25 in parallel. Defaults to config.USE_PARALLEL_SEARCH.
    """
    t0 = time.perf_counter()
    if pool is None:
        pool = HYBRID_POOL
    if alpha is None:
        alpha = HYBRID_ALPHA
    if bm25_boost is None:
        bm25_boost = BM25_BOOST

    # Phase 5: Get parallel search config
    from core.config_values import get_config
    config = get_config()
    if use_parallel is None:
        use_parallel = config.USE_PARALLEL_SEARCH

    # Use smaller pool for better performance
    effective_pool = min(pool, len(chunks))

    q_aug = expand_query(query)

    # Debug: Query preprocessing
    rag_debugger.breakpoint(
        "query_preprocessing",
        session_id=session_id,
        query=query,
        normalized_query=normalize_text(query),
        augmented_query=q_aug,
        effective_pool=effective_pool,
        total_chunks=len(chunks),
        use_parallel=use_parallel,
    )

    rag_logger.retrieval_performance(
        f"query_norm='{normalize_text(query)}' | query_expanded='{q_aug}' | chunks={len(chunks)} | pool={effective_pool} | parallel={use_parallel}"
    )

    # Debug: Embedding encoding (with cache)
    rag_logger.start_timer("embedding_encode")
    from core.cache import get_embedding_cache
    emb_cache = get_embedding_cache()
    cached_emb = emb_cache.get(q_aug)
    if cached_emb is not None:
        q_emb = cached_emb.reshape(1, -1)
        rag_logger.step_debugging("Embedding cache HIT")
    else:
        q_emb = emb_model.encode([q_aug], normalize_embeddings=True).astype("float32")
        emb_cache.put(q_aug, q_emb[0])
        rag_logger.step_debugging("Embedding cache MISS - computed and stored")
    embed_time = rag_logger.end_timer("embedding_encode", log_result=False)

    # Phase 5: Parallel or sequential FAISS+BM25 search
    if use_parallel:
        # Run FAISS and BM25 in parallel using ThreadPoolExecutor
        rag_logger.start_timer("parallel_search")
        fa_map, bm_map = parallel_search_sync(
            index=index,
            bm25=bm25,
            q_emb=q_emb,
            q_aug=q_aug,
            effective_pool=effective_pool,
            max_workers=config.PARALLEL_SEARCH_WORKERS,
        )
        parallel_time = rag_logger.end_timer("parallel_search", log_result=False)
        rag_logger.step_debugging(f"Parallel search completed in {parallel_time:.3f}s")

        # Log top results for debugging
        top_f = sorted(fa_map.items(), key=lambda x: x[1], reverse=True)[:5]
        top_b = sorted(bm_map.items(), key=lambda x: x[1], reverse=True)[:5]
        rag_logger.step_debugging(f"FAISS top results: {top_f}")
        rag_logger.step_debugging(f"BM25 top results: {top_b}")

        rag_debugger.breakpoint(
            "parallel_search",
            session_id=session_id,
            query=q_aug,
            parallel_time=parallel_time,
            faiss_results_count=len(fa_map),
            bm25_results_count=len(bm_map),
            top_faiss_scores=[s for _, s in top_f],
        )
    else:
        # Sequential search (original behavior)
        rag_logger.start_timer("faiss_search")
        D, I = index.search(q_emb, effective_pool)
        faiss_ids = I[0].tolist()
        faiss_s = D[0].tolist()
        fa_map = {
            cid: sc for cid, sc in zip(faiss_ids, faiss_s) if cid >= 0
        }  # Filter invalid IDs
        faiss_time = rag_logger.end_timer("faiss_search", log_result=False)

        rag_debugger.breakpoint(
            "embedding_encode",
            session_id=session_id,
            query=q_aug,
            embedding_time=embed_time,
            embedding_shape=q_emb.shape,
            faiss_results_count=len([x for x in faiss_ids if x >= 0]),
            top_faiss_scores=faiss_s[:5],
        )

        top_f = sorted(zip(faiss_ids, faiss_s), key=lambda x: x[1], reverse=True)[
            : min(5, len(faiss_ids))
        ]
        rag_logger.step_debugging(f"FAISS top results: {top_f}")

        # Debug: BM25 search
        rag_logger.start_timer("bm25_search")
        bm_map = {}
        if bm25 is not None:
            token_q = tokenize_vi(q_aug)
            if token_q:  # Only proceed if we have tokens
                scores = bm25.get_scores(token_q)
                # Use numpy for faster operations
                top_indices = np.argpartition(scores, -effective_pool)[-effective_pool:]
                bm_map = {int(i): float(scores[i]) for i in top_indices if scores[i] > 0}
                top_b = sorted(
                    [(int(i), float(scores[i])) for i in top_indices],
                    key=lambda x: x[1],
                    reverse=True,
                )[: min(5, len(top_indices))]
                rag_logger.step_debugging(f"BM25 top results: {top_b}")
        bm25_time = rag_logger.end_timer("bm25_search", log_result=False)

    rag_debugger.breakpoint(
        "bm25_search",
        session_id=session_id,
        query=q_aug,
        tokenized_query=tokenize_vi(q_aug) if bm25 else None,
        bm25_scores=dict(list(bm_map.items())[:10]),
        bm25_time=bm25_time,
        bm25_enabled=bm25 is not None,
    )

    def norm(d):
        if not d:
            return {}
        vals = list(d.values())
        if not vals:
            return {}
        mn, mx = min(vals), max(vals)
        if mx - mn < 1e-9:
            return {k: 1.0 for k in d}
        return {k: (v - mn) / (mx - mn) for k, v in d.items()}

    fa = norm(fa_map)
    bm = norm(bm_map)
    ids = set(list(fa.keys()) + list(bm.keys()))
    scores = {
        cid: alpha * fa.get(cid, 0.0) + (1 - alpha) * bm25_boost * bm.get(cid, 0.0)
        for cid in ids
    }

    # POST-FILTER BY ROLE: Detect role from query and prioritize matching chunks
    expected_role = detect_role_from_query(query)
    expected_rank = None
    query_lower = query.lower()

    # Check "cao cấp" BEFORE "chính" to avoid false matches
    if "cao cấp" in query_lower or "cao cap" in query_lower:
        expected_rank = "cao_cap"
    elif "chính" in query_lower or "chinh" in query_lower:
        expected_rank = "chinh"

    if expected_role:
        rag_logger.step_debugging(
            f"Post-filtering with Role: {expected_role}, Rank: {expected_rank}"
        )

        # Apply score adjustment based on role-rank matching
        adjusted_scores = {}
        for cid, score in scores.items():
            if cid < len(chunks):
                chunk_meta = chunks[cid]["meta"]
                chunk_role = chunk_meta.get("role", "khac")
                chunk_rank = chunk_meta.get("rank")

                # Score adjustment multipliers
                score_multiplier = 1.0

                # Perfect match: role + rank
                if (
                    chunk_role == expected_role
                    and expected_rank
                    and chunk_rank == expected_rank
                ):
                    score_multiplier = 3.0  # Strong boost for perfect match
                    rag_logger.step_debugging(
                        f"  Perfect match chunk {cid}: role={chunk_role}, rank={chunk_rank}, boost=3.0x"
                    )

                # Role match only (no rank specified or rank matches)
                elif chunk_role == expected_role and not expected_rank:
                    score_multiplier = 1.8  # Moderate boost for role match

                # Wrong rank penalty (role matches but rank is different)
                elif (
                    chunk_role == expected_role
                    and expected_rank
                    and chunk_rank != expected_rank
                    and chunk_rank
                ):
                    score_multiplier = 0.2  # Heavy penalty for wrong rank
                    rag_logger.step_debugging(
                        f"  Wrong rank penalty chunk {cid}: expected={expected_rank}, got={chunk_rank}, penalty=0.2x"
                    )

                # Role doesn't match
                elif chunk_role != expected_role:
                    score_multiplier = 0.5  # Penalty for wrong role

                adjusted_scores[cid] = score * score_multiplier
            else:
                adjusted_scores[cid] = score

        # Sort by adjusted scores
        top = sorted(adjusted_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

        # Count matches for logging
        perfect_matches = sum(
            1
            for cid, _ in top
            if cid < len(chunks)
            and chunks[cid]["meta"].get("role") == expected_role
            and chunks[cid]["meta"].get("rank") == expected_rank
        )
        role_matches = sum(
            1
            for cid, _ in top
            if cid < len(chunks) and chunks[cid]["meta"].get("role") == expected_role
        )

        rag_logger.step_debugging(
            f"Filtering results: Perfect={perfect_matches}, Role={role_matches}, Total={len(top)}"
        )
    else:
        # Sort by normal score if no role detected
        top = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

    items = [chunks[i] for i, _ in top if i < len(chunks)]

    t3 = time.perf_counter()

    # Debug: Hybrid fusion
    rag_debugger.breakpoint(
        "hybrid_fusion",
        session_id=session_id,
        faiss_results=dict(list(fa_map.items())[:5]),
        bm25_results=dict(list(bm_map.items())[:5]),
        final_scores=dict(top),
        fusion_alpha=alpha,
        bm25_boost=bm25_boost,
        total_candidates=len(ids),
    )

    titles = [
        (i, nice_title(chunks[i]["meta"]["source"])) for i, _ in top if i < len(chunks)
    ]
    rag_logger.retrieval_performance(
        f"hybrid_selected={[(i, round(scores[i], 3)) for i, _ in top]} | titles={titles}"
    )
    rag_logger.timing_benchmark(
        f"Retrieval timing - embed={embed_time:.3f}s bm25={bm25_time:.3f}s total={t3 - t0:.3f}s"
    )

    # Track performance metrics
    rag_logger.track_metric("retrieval_time", t3 - t0, "performance")
    rag_logger.track_metric("embedding_time", embed_time, "performance")
    rag_logger.track_metric("bm25_time", bm25_time, "performance")
    rag_logger.track_metric("chunks_retrieved", len(items), "retrieval")

    return items


# =============================================================================
#                           RAG FUSION WRAPPER
# =============================================================================


def retrieval_with_fusion(
    query,
    index,
    bm25,
    chunks,
    emb_model,
    top_k=5,
    pool=None,
    session_id=None,
):
    """
    Wrapper for hybrid search with optional RAG Fusion.

    When USE_RAG_FUSION is enabled:
    - Generates multiple query variants (LLM or rule-based)
    - Runs parallel hybrid_search for each variant
    - Merges results using Reciprocal Rank Fusion (RRF)

    When disabled, falls back to standard hybrid_search.
    """
    if not USE_RAG_FUSION:
        return hybrid_search(
            query, index, bm25, chunks, emb_model,
            top_k=top_k, pool=pool, session_id=session_id
        )

    rag_logger.info("RAG_FUSION", f"RAG Fusion enabled, generating query variants...")

    # Get LLM for query expansion if configured
    llm = None
    if USE_LLM_QUERY_EXPANSION:
        try:
            llm = load_llm()
        except Exception as e:
            rag_logger.warning("RAG_FUSION", f"LLM not available for query expansion: {e}")

    # Use RAG Fusion search
    results = rag_fusion_search(
        query=query,
        hybrid_search_fn=hybrid_search,
        index=index,
        bm25=bm25,
        chunks=chunks,
        emb_model=emb_model,
        llm=llm,
        top_k=top_k,
        rrf_k=RRF_K,
        use_llm=USE_LLM_QUERY_EXPANSION and llm is not None,
        max_variants=MAX_QUERY_VARIANTS,
        session_id=session_id,
        rag_logger=rag_logger
    )

    rag_logger.info("RAG_FUSION", f"RAG Fusion returned {len(results)} documents")

    # Debug breakpoint for RAG Fusion
    rag_debugger.breakpoint(
        "rag_fusion",
        session_id=session_id,
        query=query,
        use_llm=USE_LLM_QUERY_EXPANSION and llm is not None,
        max_variants=MAX_QUERY_VARIANTS,
        rrf_k=RRF_K,
        results_count=len(results),
        top_rrf_scores=[r.get("rrf_score", 0) for r in results[:5]] if results else []
    )

    return results


def rerank_passages(query, passages, top_k=5, session_id=None, min_score=None):
    """Rerank passages with threshold filtering using cross-encoder model with batching"""
    rag_logger.start_timer("reranking")
    rr = load_reranker()
    if rr is None or not passages:
        rag_logger.info(
            "RERANK",
            f"Bỏ qua reranking: reranker_exists={rr is not None}, passages_count={len(passages) if passages else 0}",
        )
        return passages[:top_k]

    # Phase 3: Get reranker config
    from core.config_values import get_config
    config = get_config()
    batch_size = config.RERANKER_BATCH_SIZE
    if min_score is None:
        min_score = config.RERANKER_MIN_SCORE

    # Phase 2: Use rerank cache
    from core.cache import get_rerank_cache
    rerank_cache = get_rerank_cache()

    # Check cache for each passage
    doc_texts = [p["text"] for p in passages]
    cached_scores = rerank_cache.batch_get(query, doc_texts)

    # Identify which passages need reranking
    uncached_indices = [i for i in range(len(passages)) if i not in cached_scores]
    cache_hits = len(cached_scores)
    cache_misses = len(uncached_indices)

    rag_logger.step_debugging(f"Rerank cache: {cache_hits} hits, {cache_misses} misses")

    # Phase 3: Compute scores with batching for uncached passages
    if uncached_indices:
        uncached_pairs = [(query, passages[i]["text"]) for i in uncached_indices]

        # Batch processing for better performance
        all_uncached_scores = []
        for batch_start in range(0, len(uncached_pairs), batch_size):
            batch_end = min(batch_start + batch_size, len(uncached_pairs))
            batch_pairs = uncached_pairs[batch_start:batch_end]
            batch_scores = rr.compute_score(batch_pairs, normalize=True)
            # Handle single score vs list
            if isinstance(batch_scores, (int, float)):
                all_uncached_scores.append(batch_scores)
            else:
                all_uncached_scores.extend(batch_scores)

        uncached_scores = all_uncached_scores

        # Store in cache and merge with cached scores
        uncached_texts = [passages[i]["text"] for i in uncached_indices]
        rerank_cache.batch_put(query, uncached_texts, uncached_scores)

        # Merge scores
        for idx, score in zip(uncached_indices, uncached_scores):
            cached_scores[idx] = score

    # Assign scores to passages
    scores = [cached_scores.get(i, 0.0) for i in range(len(passages))]
    for p, s in zip(passages, scores):
        p["rerank_score"] = s

    # NEW: Filter by minimum score threshold before sorting
    filtered_passages = [p for p in passages if p.get("rerank_score", 0) >= min_score]

    if not filtered_passages:
        rag_logger.warning(
            "RERANK",
            f"No passages meet min_score={min_score}, returning top passages anyway",
        )
        filtered_passages = passages  # fallback to original passages

    # Sort filtered passages
    out = sorted(
        filtered_passages, key=lambda p: p.get("rerank_score", 0), reverse=True
    )[:top_k]
    rerank_time = rag_logger.end_timer("reranking", log_result=False)
    # Get score from passage
    preview = [
        (nice_title(p["meta"]["source"]), round(p.get("rerank_score", 0), 3))
        for p in out[: min(5, len(out))]
    ]
    rag_logger.retrieval_performance(f"Rerank preview: {preview}")
    rag_logger.timing_benchmark(f"Reranking time: {rerank_time:.3f}s (batch_size={batch_size})")

    # Debug: Reranking results
    rag_debugger.breakpoint(
        "reranking",
        session_id=session_id,
        query=query,
        input_passages_count=len(passages),
        output_passages_count=len(out),
        reranking_time=rerank_time,
        reranker_model="FlagEmbedding",
        top_scores=scores[:5] if len(scores) >= 5 else scores,
        score_improvement=max(scores) - min(scores) if scores else 0,
        rerank_preview=preview[:3],
        batch_size=batch_size,
    )

    # Track metrics
    rag_logger.track_metric("rerank_time", rerank_time, "performance")
    rag_logger.track_metric("passages_reranked", len(passages), "retrieval")

    return out


def try_canonical_answer(q_text: str, emb_model, threshold=0.85):
    """Wrapper for core try_canonical_answer with local CANON_QA path"""
    return core_try_canonical_answer(q_text, emb_model, CANON_QA, threshold)


def decompose_query(llm, q):
    """Wrapper for core decompose_query with local rag_logger"""
    return core_decompose_query(llm, q, rag_logger)


# =============================================================================
#                           RAG PIPELINE - MULTI-HOP REASONING
# =============================================================================


def multi_hop_context(q, kb, emb_model, llm, top_k=5, session_id=None):
    """Wrapper for core multi_hop_context with local dependencies"""
    return core_multi_hop_context(
        q=q,
        kb=kb,
        emb_model=emb_model,
        llm=llm,
        load_index_fn=load_index,
        decompose_query_fn=decompose_query,
        hybrid_search_fn=hybrid_search,
        rerank_passages_fn=rerank_passages,
        hybrid_pool=HYBRID_POOL,
        top_k=top_k,
        session_id=session_id,
        logger=rag_logger,
    )


rag_logger.info("STARTUP", "Initializing FastAPI app...")
app = FastAPI(title="RAG Vietnamese CPU", version="2.3.0")
rag_logger.info("STARTUP", "FastAPI app created successfully")

rag_logger.info("STARTUP", f"Mounting static files from: {STATIC_DIR}")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
rag_logger.info("STARTUP", "Static files mounted successfully")

# Mount debug directory for direct access to debug JSON files
# Note: Mount at /debug-files to avoid conflict with /debug API routes
DEBUG_DIR = Path(__file__).parent / "debug"
if DEBUG_DIR.exists():
    rag_logger.info("STARTUP", f"Mounting debug files from: {DEBUG_DIR}")
    app.mount("/debug-files", StaticFiles(directory=str(DEBUG_DIR)), name="debug-files")
    rag_logger.info("STARTUP", "Debug files mounted successfully at /debug-files")
else:
    rag_logger.info("STARTUP", f"Debug directory not found: {DEBUG_DIR}")

# =============================================================================
#                    KHỞI TẠO APP STATE VÀ ROUTERS
# =============================================================================

# Initialize app state for dependency injection
from routes import (
    ask_router,
    init_kb_dependencies,
    init_model_dirs,
    init_system_dependencies,
)
from routes.state import get_app_state, init_app_state

rag_logger.info("STARTUP", "Initializing app state for routers...")
init_app_state(
    llm_loader=load_llm,
    emb_loader=load_emb,
    index_loader=load_index,
    reranker_loader=load_reranker,
    kb_manager=kb_manager,
    app_config=app_config,
    rag_logger=rag_logger,
    rag_debugger=rag_debugger,
    model_tracker=model_tracker,
    current_llm_path=_current_llm_path,
    current_emb_path=_current_emb_path,
    hybrid_search=retrieval_with_fusion,  # Use RAG Fusion wrapper
    rerank_passages=rerank_passages,
    multi_hop_context=multi_hop_context,
    try_canonical_answer=try_canonical_answer,
    format_context=format_context_with_token_limit,
    reorder_context=reorder_context,
    system_prompt=SYSTEM_PROMPT,
    filter_context_by_query_intent=filter_context_by_query_intent,
    normalize_text=normalize_text,
    clean_response_text=clean_response_text,
    nice_title=nice_title,
    strict_mode=STRICT_MODE,
    hybrid_pool=HYBRID_POOL,
    conversation_manager=get_conversation_manager(),
)

# Initialize route dependencies
init_model_dirs(ROOT, MODELS_DIR, LLM_MODELS_DIR, EMBEDDING_MODELS_DIR)
init_kb_dependencies(DATA_DIR, list_kbs, load_docs_for_kb, build_index_for_kb)
init_system_dependencies(
    DATA_DIR, INDEX_DIR, build_index_for_kb, load_emb, _llm_cache, _emb_cache
)

rag_logger.info("STARTUP", "App state initialized successfully")

# Include routers
from routes.analytics import router as analytics_router
from routes.api_v1 import init_api_v1_dependencies
from routes.api_v1 import router as api_v1_router
from routes.debug import router as debug_router
from routes.knowledge_base import router as kb_router
from routes.models import router as models_router
from routes.prompts import router as prompts_router
from routes.system import router as system_router

# Initialize API v1 dependencies
init_api_v1_dependencies(
    app_state_getter=get_app_state,
    data_dir=DATA_DIR,
    index_dir=INDEX_DIR,
)

app.include_router(ask_router)
app.include_router(debug_router)
app.include_router(models_router)
app.include_router(kb_router)
app.include_router(system_router)
app.include_router(api_v1_router)
app.include_router(analytics_router)
app.include_router(prompts_router)
rag_logger.info("STARTUP", "All routers included successfully")


@app.get("/")
def redirect_to_index():
    """Redirect root path to main interface"""
    return RedirectResponse(url="/static/index.html")


# AskReq moved to routes/ask.py


class ModelChangeReq(BaseModel):
    model_config = {"protected_namespaces": ()}
    model_type: str  # "llm" or "embedding"
    model_path: str


# KB, Models, Config endpoints moved to routes/
# - routes/knowledge_base.py
# - routes/models.py
# - routes/system.py
# - routes/ask.py (ask endpoints)


# Config, System, Embedding, Migration endpoints moved to routes/system.py


# Document Management APIs moved to routes/knowledge_base.py


@app.post("/upload")
def api_upload(file: UploadFile = File(...)):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    filename = file.filename or "uploaded_file"
    dest = DATA_DIR / filename
    with open(dest, "wb") as f:
        f.write(file.file.read())
    return {"ok": True, "saved": str(dest)}


# Logging and Performance endpoints moved to routes/system.py


# Debug endpoints moved to routes/debug.py
# Include router via: app.include_router(debug_router)


def preload_models():
    """Pre-load LLM and embedding models during startup to reduce first-request latency"""
    rag_logger.info("PRELOAD", "Starting model pre-loading...")

    # Pre-load embedding model
    try:
        rag_logger.info("PRELOAD", f"Pre-loading embedding model: {_current_emb_path}")
        start_time = time.perf_counter()

        emb_model = load_emb()
        load_time = time.perf_counter() - start_time

        rag_logger.info(
            "PRELOAD",
            f"Embedding model pre-loaded successfully - time={load_time:.3f}s",
        )
        rag_logger.info("PRELOAD", f"Embedding model path: {_current_emb_path}")

        # Test encoding to ensure model is working
        test_text = "Test embedding"
        test_embedding = emb_model.encode([test_text], normalize_embeddings=True)
        try:
            if (
                isinstance(test_embedding, list)
                and len(test_embedding) > 0
                and hasattr(test_embedding[0], "shape")
            ):
                rag_logger.info(
                    "PRELOAD",
                    f"Embedding model test successful - dimension={test_embedding[0].shape[-1]}",
                )
            elif hasattr(test_embedding, "__len__"):
                rag_logger.info(
                    "PRELOAD",
                    f"Embedding model test successful - length={len(test_embedding)}",
                )
            else:
                rag_logger.info(
                    "PRELOAD",
                    f"Embedding model test successful - type={type(test_embedding)}",
                )
        except Exception as e:
            rag_logger.info(
                "PRELOAD",
                f"Embedding model test successful - info extraction failed: {e}",
            )

    except Exception as e:
        rag_logger.warning("PRELOAD", f"Failed to pre-load embedding model: {e}")
        rag_logger.warning("PRELOAD", "Embedding model will be loaded on first request")

    # Pre-load LLM model
    try:
        rag_logger.info("PRELOAD", f"Pre-loading LLM model: {_current_llm_path}")

        # Check if LLM model file exists
        if not Path(_current_llm_path).exists():
            rag_logger.warning(
                "PRELOAD", f"LLM model file not found: {_current_llm_path}"
            )
            rag_logger.warning("PRELOAD", "LLM model will be loaded on first request")
            return

        start_time = time.perf_counter()

        llm = load_llm()
        load_time = time.perf_counter() - start_time

        rag_logger.info(
            "PRELOAD", f"LLM model pre-loaded successfully - time={load_time:.3f}s"
        )
        rag_logger.info("PRELOAD", f"LLM model path: {_current_llm_path}")

        # Test generation to ensure model is working
        test_response = llm.create_chat_completion(
            messages=[{"role": "user", "content": "Hello"}],
            max_tokens=5,
            temperature=0.1,
            stream=False,
        )

        # Type-safe handling for both dict (non-stream) and iterator (stream) responses
        is_valid = False
        try:
            if isinstance(test_response, dict):
                # Handle non-streaming response first
                if "choices" in test_response and test_response["choices"]:
                    is_valid = True
            elif isinstance(test_response, Iterator):
                # Handle streaming response
                first_chunk = next(test_response, None)
                if (
                    first_chunk
                    and isinstance(first_chunk, dict)
                    and "choices" in first_chunk
                    and first_chunk["choices"]
                ):
                    is_valid = True
        except Exception as e:
            rag_logger.warning(
                "PRELOAD", f"Error during LLM test response validation: {e}"
            )

        if is_valid:
            rag_logger.info("PRELOAD", "LLM model test successful")
        else:
            rag_logger.warning(
                "PRELOAD", "LLM model test returned unexpected or invalid response"
            )

    except Exception as e:
        rag_logger.warning("PRELOAD", f"Failed to pre-load LLM model: {e}")
        rag_logger.warning("PRELOAD", "LLM model will be loaded on first request")

    # Pre-load reranker model
    try:
        rag_logger.info("PRELOAD", "Pre-loading reranker model...")
        start_time = time.perf_counter()

        reranker = load_reranker()
        load_time = time.perf_counter() - start_time

        if reranker is not None:
            rag_logger.info(
                "PRELOAD", f"Reranker model pre-loaded successfully - time={load_time:.3f}s"
            )
        else:
            rag_logger.warning("PRELOAD", "Reranker model not available")

    except Exception as e:
        rag_logger.warning("PRELOAD", f"Failed to pre-load reranker model: {e}")
        rag_logger.warning("PRELOAD", "Reranker will be loaded on first request")

    rag_logger.info("PRELOAD", "Model pre-loading completed")


# =============================================================================
#                    ENHANCED FEATURES INTEGRATION
# =============================================================================

try:
    from server_integration import integrate_enhanced_features

    integrate_enhanced_features(app)
    rag_logger.info("ENHANCED", "Enhanced features integrated successfully")
    rag_logger.info(
        "ENHANCED",
        "New endpoints: /ask/stream, /analytics, /api/analytics/*, /api/conversations/*",
    )
except ImportError as e:
    rag_logger.warning("ENHANCED", f"Enhanced features not available: {e}")
except Exception as e:
    rag_logger.error("ENHANCED", f"Failed to integrate enhanced features: {e}")

if __name__ == "__main__":
    rag_logger.info("STARTUP", "Starting RAG application...")

    parser = argparse.ArgumentParser()
    parser.add_argument("--build-index", action="store_true")
    parser.add_argument("--kb", default="default")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument(
        "--no-preload", action="store_true", help="Skip model pre-loading"
    )
    args = parser.parse_args()

    rag_logger.info(
        "STARTUP",
        f"Parsed arguments: build_index={args.build_index}, kb={args.kb}, host={args.host}, port={args.port}, no_preload={args.no_preload}",
    )

    if args.build_index:
        rag_logger.info("STARTUP", f"Building index for KB: {args.kb}")
        total = build_index_for_kb(args.kb)
        rag_logger.info("BUILD", f"Built KB '{args.kb}' with {total} chunks.")

    # Pre-load models unless explicitly disabled
    if not args.no_preload:
        try:
            preload_models()
        except Exception as e:
            rag_logger.error(
                "PRELOAD", f"Model pre-loading failed with unexpected error: {e}"
            )
            rag_logger.warning("PRELOAD", "Continuing with server startup...")

    rag_logger.info("STARTUP", f"Starting Uvicorn server on {args.host}:{args.port}")
    try:
        uvicorn.run(app, host=args.host, port=args.port, reload=False)
    except Exception as e:
        rag_logger.error("STARTUP", f"Failed to start server: {e}")
        raise
