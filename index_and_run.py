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
from core.chunking import (
    legal_chunk,
    legal_chunk_article_based,
    section_aware_chunks,
)
from core.constants import (
    EXACT_ROLE_RANK_PATTERNS,
    INTENT_KWS,
    NEONODES,
    RE_ANNEX,
    RE_ARTICLE,
    RE_SECTION,
    ROLE_HINTS,
    ROLE_KEYWORDS,
    TERM_NORMALIZATION,
)
from core.context import (
    filter_context_by_query_intent,
    reorder_context_by_relevance,
    validate_citations_against_query,
)
from core.detection import (
    detect_intents,
    detect_role_from_chunk,
    detect_role_rank_from_chunk,
    guess_role_from_text,
    normalize_legal_terms,
)
from core.query import (
    EDU_EXPANSIONS,
    ROLE_EXPANSIONS,
    detect_rank_from_query,
    detect_role_from_query,
    expand_query,
)
from core.search import (
    apply_role_rank_boost,
    calculate_hybrid_score,
    format_context,
    reorder_context,
)
from core.search import (
    format_context_with_token_limit as search_format_context_with_token_limit,
)

# Import core modules (refactored functions)
from core.text_processing import (
    clean_response_text,
    estimate_tokens,
    nice_title,
    normalize_text,
    tokenize_vi,
)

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
# Hệ thống logging nâng cao được quản lý bởi rag_logger
# Cấu hình có thể được điều khiển qua:
# 1. Environment variables (RAG_LOG_*, xem rag_logger.py)
# 2. File rag_log_config.json (hot-reloadable)
# 3. API calls runtime

# ---------- Cấu hình thư mục ----------
DATA_DIR = ROOT / "data"  # Thư mục chứa dữ liệu documents
INDEX_DIR = ROOT / "index"  # Thư mục chứa FAISS index và BM25
STATIC_DIR = ROOT / "static"  # Thư mục chứa giao diện web
MODELS_DIR = ROOT / "models"  # Thư mục gốc chứa models

# ---------- Cấu hình đường dẫn Models ----------
# Thư mục chứa LLM models (GGUF format)
LLM_MODELS_DIR = MODELS_DIR / "model"
# Thư mục chứa Embedding models (SentenceTransformer format)
EMBEDDING_MODELS_DIR = MODELS_DIR / "embedding"

# Tạo thư mục models nếu chưa tồn tại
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

# ---------- Cấu hình Models mặc định ----------
rag_logger.info("STARTUP", "Loading model configurations...")
# Đường dẫn LLM model mặc định
GGUF_PATH = os.environ.get(
    "GGUF_PATH", str(LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf")
)
# Hỗ trợ nhiều embedding models - sử dụng vietnamese-bi-encoder chuyên biệt cho tiếng Việt
EMB_MODEL_NAME = os.environ.get(
    "EMB_MODEL", str(EMBEDDING_MODELS_DIR / "vietnamese-bi-encoder")
)
RERANKER_PATH = os.environ.get("RERANKER_PATH", str(MODELS_DIR / "bge-reranker-v2-m3"))
rag_logger.info("STARTUP", "Model configurations loaded")


# ---------- Cấu hình LLM ----------
def safe_int_from_env(env_var, default_value):
    """Safely parse integer from environment variable, handling comments and whitespace"""
    try:
        value = os.environ.get(env_var, str(default_value))
        # Remove comments and whitespace
        value = value.split("#")[0].strip()
        return int(value)
    except (ValueError, TypeError):
        rag_logger.warning(
            "CONFIG", f"Invalid value for {env_var}, using default: {default_value}"
        )
        return default_value


def safe_float_from_env(env_var, default_value):
    """Safely parse float from environment variable, handling comments and whitespace"""
    try:
        value = os.environ.get(env_var, str(default_value))
        # Remove comments and whitespace
        value = value.split("#")[0].strip()
        return float(value)
    except (ValueError, TypeError):
        rag_logger.warning(
            "CONFIG", f"Invalid value for {env_var}, using default: {default_value}"
        )
        return default_value


CTX_LEN = safe_int_from_env(
    "CTX_LEN", 16384
)  # Độ dài context tối đa cho LLM (increased from 8192)
N_GPU_LAYERS = safe_int_from_env(
    "N_GPU_LAYERS", 0
)  # Số layers chạy trên GPU (0 = CPU only)
N_THREADS = safe_int_from_env(
    "N_THREADS", os.cpu_count() or 4
)  # Số threads cho CPU inference

# ---------- Cấu hình Server ----------
HOST = (
    os.environ.get("HOST", "0.0.0.0").split("#")[0].strip()
)  # Host address cho FastAPI server
PORT = safe_int_from_env("PORT", 8000)  # Port cho FastAPI server

# ---------- Cấu hình Hybrid Search - TỐI ỨU CHO VĂN BẢN PHÁP QUY ----------
HYBRID_ALPHA = safe_float_from_env(
    "HYBRID_ALPHA", 0.9
)  # Tăng lên 0.9 - nghiêng về FAISS cho semantic search tốt hơn
BM25_BOOST = safe_float_from_env(
    "BM25_BOOST", 0.7
)  # Giảm xuống 0.7 - vẫn bám từ khóa "Điều/Khoản/Phụ lục" nhưng không quá mạnh
HYBRID_POOL = safe_int_from_env(
    "HYBRID_POOL", 60
)  # Giảm xuống 60 - giảm nhiễu, tập trung vào kết quả chất lượng cao


# ---------- Cấu hình Processing - TỐI ỨU CHO PHÁP QUY ----------
def safe_bool_from_env(env_var, default_value):
    """Safely parse boolean from environment variable"""
    try:
        value = os.environ.get(env_var, "1" if default_value else "0")
        value = value.split("#")[0].strip()
        return value == "1"
    except:
        return default_value


STRICT_MODE = safe_bool_from_env(
    "STRICT_MODE", False
)  # Chế độ nghiêm ngặt cho validation
CHUNK_SIZE = safe_int_from_env(
    "CHUNK_SIZE", 1200
)  # Giữ 1200 - đảm bảo tiêu đề + 1-2 khoản trong cùng chunk
TOP_K_DEFAULT = safe_int_from_env(
    "TOP_K_DEFAULT", 5
)  # Giảm top_k mặc định xuống 10 để giảm nhiễu sau rerank

# ---------- Cấu hình Prompts và QA ----------
rag_logger.info("STARTUP", "Loading system prompt...")
SYSTEM_PROMPT = (
    (ROOT / "system_prompt_vi_v6.txt").read_text(encoding="utf-8")
    if (ROOT / "system_prompt_vi_v6.txt").exists()
    else "Luôn trả lời tiếng Việt."
)
rag_logger.info("STARTUP", "System prompt loaded")
CANON_QA = ROOT / "canon_qa.csv"  # File chứa các câu hỏi-đáp án chuẩn
rag_logger.info("STARTUP", "Configuration loading completed")

# =============================================================================
#                           CÁC HÀM TIỆN ÍCH
# =============================================================================
rag_logger.info("STARTUP", "Defining utility functions...")

# NOTE: normalize_text, tokenize_vi imported from core.text_processing


def kb_paths(kb: str):
    """
    Lấy đường dẫn các file index cho knowledge base
    Hỗ trợ cả cấu trúc mới (v2.0) và legacy (v1.0)

    Args:
        kb (str): Tên knowledge base

    Returns:
        tuple: (faiss_path, metadata_path, bm25_path)
    """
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
    """
    Liệt kê tất cả knowledge bases có sẵn
    Sử dụng KB Manager nếu có sẵn

    Returns:
        list: Danh sách tên knowledge bases
    """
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


def load_llm(model_path=None):
    """
    Tải LLM model với caching và performance tracking

    Args:
        model_path (str, optional): Đường dẫn đến model GGUF.
                                   Nếu None, sử dụng model mặc định.

    Returns:
        Llama: Instance của LLM model đã được tải

    Raises:
        RuntimeError: Nếu không tìm thấy file model
    """
    global _llm_cache, _current_llm_path
    if model_path is None:
        model_path = _current_llm_path

    # Kiểm tra xem có cần reload model không
    if _llm_cache is None or model_path != _current_llm_path:
        with _cache_lock:
            if (
                _llm_cache is None or model_path != _current_llm_path
            ):  # Double-check locking
                # Kiểm tra file tồn tại
                model_file = Path(model_path)
                if not model_file.exists():
                    # Thử tìm trong thư mục LLM models nếu chỉ có tên file
                    if not model_file.is_absolute():
                        model_file = LLM_MODELS_DIR / model_path
                        model_path = str(model_file)

                    if not model_file.exists():
                        raise RuntimeError(f"Không tìm thấy GGUF model: {model_path}")

                # Đăng ký model cho performance tracking
                model_info = ModelInfo(
                    name=model_file.stem,
                    path=str(model_path),
                    type="llm",
                    size_bytes=model_file.stat().st_size if model_file.exists() else 0,
                    quantization="Q4_K_M" if "Q4_K_M" in model_file.name else "unknown",
                )
                model_id = model_tracker.register_model(model_info)

                # Bắt đầu tracking session
                session_id = model_tracker.start_session(
                    model_id,
                    "model_loading",
                    {
                        "model_path": model_path,
                        "context_length": CTX_LEN,
                        "gpu_layers": N_GPU_LAYERS,
                    },
                )

                rag_logger.model_loading(f"Đang tải LLM model: {model_path}")
                # Xóa model cũ để giải phóng memory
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

                # Tải model mới
                _llm_cache = Llama(
                    model_path=model_path,
                    n_ctx=context_length,
                    n_gpu_layers=N_GPU_LAYERS,
                    n_threads=N_THREADS,
                    verbose=False,
                )
                _current_llm_path = model_path

                # Kết thúc performance tracking
                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(
                    f"LLM model đã tải thành công - thời gian={load_metrics.get('response_time', 0):.3f}s"
                )

    return _llm_cache


def normalize_embedding_model_path(model_path: str) -> str:
    """
    Normalize embedding model path to avoid duplication

    Args:
        model_path: Raw model path from config or parameter

    Returns:
        Normalized path that can be used to load the model
    """
    if not model_path:
        return str(EMBEDDING_MODELS_DIR / "vietnamese-bi-encoder")

    model_path_obj = Path(model_path)

    # If it's an absolute path and exists, use it directly
    if model_path_obj.is_absolute() and model_path_obj.exists():
        return str(model_path_obj)

    # If it's a relative path that already contains the embedding models directory
    embedding_models_str = str(EMBEDDING_MODELS_DIR).replace("\\", "/")
    model_path_normalized = model_path.replace("\\", "/")

    if embedding_models_str in model_path_normalized:
        # Path already contains models/embedding/, use as-is
        return model_path
    else:
        # Path doesn't contain models/embedding/, prepend it
        return str(EMBEDDING_MODELS_DIR / model_path)


def load_emb(model_path=None):
    """
    Tải Embedding model với caching và performance tracking

    Args:
        model_path (str, optional): Đường dẫn đến embedding model.
                                   Nếu None, sử dụng model mặc định.

    Returns:
        SentenceTransformer: Instance của embedding model đã được tải

    Raises:
        RuntimeError: Nếu không tìm thấy model
    """
    global _emb_cache, _current_emb_path
    if model_path is None:
        model_path = _current_emb_path

    # Normalize the model path to avoid duplication
    model_path = normalize_embedding_model_path(model_path)

    # Kiểm tra xem có cần reload model không
    if _emb_cache is None or model_path != _current_emb_path:
        with _cache_lock:
            if (
                _emb_cache is None or model_path != _current_emb_path
            ):  # Double-check locking
                # Xử lý đường dẫn model
                model_path_obj = Path(model_path)
                if not model_path_obj.exists():
                    raise RuntimeError(f"Không tìm thấy embedding model: {model_path}")

                # Tính kích thước model (thư mục)
                model_size = 0
                if model_path_obj.exists() and model_path_obj.is_dir():
                    # Tính tổng kích thước các file trong thư mục
                    model_size = sum(
                        f.stat().st_size
                        for f in model_path_obj.rglob("*")
                        if f.is_file()
                    )

                # Đăng ký model cho performance tracking
                model_info = ModelInfo(
                    name=model_path_obj.name,
                    path=str(model_path),
                    type="embedding",
                    size_bytes=model_size,
                )
                model_id = model_tracker.register_model(model_info)

                # Bắt đầu tracking session
                session_id = model_tracker.start_session(
                    model_id, "model_loading", {"model_path": model_path}
                )

                rag_logger.model_loading(f"Đang tải embedding model: {model_path}")
                # Xóa model cũ để giải phóng memory
                if _emb_cache is not None:
                    del _emb_cache

                # Tải model mới
                _emb_cache = SentenceTransformer(model_path)
                _current_emb_path = model_path

                # Kết thúc performance tracking
                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(
                    f"Embedding model đã tải thành công - thời gian={load_metrics.get('response_time', 0):.3f}s"
                )

    return _emb_cache


def load_reranker():
    if FlagReranker is None:
        rag_logger.warning("RERANK", "FlagEmbedding not installed; reranker OFF")
        return None
    try:
        rr = FlagReranker(RERANKER_PATH, use_fp16=False)
        rag_logger.model_loading(f"Reranker loaded: {RERANKER_PATH}")
        return rr
    except Exception as e:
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


# NOTE: Constants (RE_ARTICLE, RE_ANNEX, RE_SECTION, ROLE_HINTS, etc.) imported from core.constants
# NOTE: Detection functions (guess_role_from_text, detect_role_from_chunk, etc.) imported from core.detection
# NOTE: section_aware_chunks, legal_chunk_article_based, legal_chunk imported from core.chunking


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
    """
    Xây dựng index cho Knowledge Base với metadata tracking và consistency checking
    """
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

# Từ điển mở rộng cho giáo dục
EDU_EXPANSIONS = [
    (
        "không đạt",
        "học lại thi lại cải thiện điểm đăng ký học lại điểm F điểm D đánh giá lại phúc khảo",
    ),
    ("học phần", "môn học mô-đun tín chỉ chương trình đào tạo"),
    ("điểm", "điểm chữ điểm số thang điểm quy định đánh giá kết quả"),
]

# NOTE: ROLE_EXPANSIONS, ROLE_KEYWORDS imported from core.query and core.constants


# NOTE: detect_role_from_query, expand_query imported from core.query


# NOTE: nice_title, clean_response_text imported from core.text_processing


# NOTE: filter_context_by_query_intent, validate_citations_against_query imported from core.context
# NOTE: estimate_tokens imported from core.text_processing


def format_context_with_token_limit(items, max_tokens=12000):
    """
    Format context with token limit to prevent context window overflow
    """
    lines = []
    total_tokens = 0

    for i, it in enumerate(items, 1):
        art = it["meta"].get("article", "")
        src = it["meta"]["source"]
        title = nice_title(src)

        # Format this item
        item_text = f"[{i}] {art} {title}\n{it['text']}\n"
        item_tokens = estimate_tokens(item_text)

        # Check if adding this item would exceed token limit
        if total_tokens + item_tokens > max_tokens:
            rag_logger.step_debugging(
                f"Context truncated at item {i - 1} to stay within {max_tokens} token limit"
            )
            break

        lines.append(item_text)
        total_tokens += item_tokens

    context = "\n".join(lines)
    rag_logger.step_debugging(
        f"Context formatted: {len(lines)} items, ~{total_tokens} tokens, {len(context)} chars"
    )
    return context


def format_context(items):
    """Legacy format_context function - now uses token-aware version"""
    return format_context_with_token_limit(items)


def reorder_context(items: List[Dict]) -> List[Dict]:
    """
    Sắp xếp lại danh sách context items để chống hiệu ứng "Lost in the Middle".
    Đặt các chunk có điểm số cao nhất ở đầu và cuối, các chunk còn lại ở giữa.
    """
    if not items or "rerank_score" not in items[0]:
        return items

    # Sắp xếp các items theo rerank_score giảm dần
    sorted_items = sorted(items, key=lambda x: x.get("rerank_score", 0), reverse=True)

    if len(sorted_items) < 3:
        return sorted_items

    # Lấy item tốt nhất, tốt thứ hai và các items còn lại
    best_item = sorted_items[0]
    second_best_item = sorted_items[1]
    rest_items = sorted_items[2:]

    # Tạo danh sách đã sắp xếp lại: item tốt nhất -> các item còn lại -> item tốt thứ hai
    reordered_list = [best_item] + rest_items + [second_best_item]

    rag_logger.step_debugging("Context reordered to combat 'Lost in the Middle'")
    return reordered_list


# =============================================================================
#                           RAG PIPELINE - TÌM KIẾM HYBRID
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
):
    """
    Tìm kiếm hybrid kết hợp FAISS vector search và BM25 keyword search

    Quy trình:
    1. Mở rộng query (query expansion)
    2. Tìm kiếm vector similarity với FAISS
    3. Tìm kiếm keyword với BM25
    4. Chuẩn hóa scores và kết hợp (hybrid fusion)
    5. Trả về top_k kết quả tốt nhất

    Args:
        query (str): Câu hỏi của người dùng
        index (faiss.Index): FAISS vector index
        bm25 (BM25Okapi): BM25 index cho keyword search
        chunks (list): Danh sách các text chunks
        emb_model (SentenceTransformer): Model để encode query
        top_k (int): Số lượng kết quả trả về
        pool (int): Số candidates từ mỗi search method
        alpha (float): Trọng số FAISS vs BM25 (0.85 = 85% FAISS, 15% BM25)
        bm25_boost (float): Hệ số tăng cường cho BM25 scores

    Returns:
        list: Danh sách các chunks được ranked theo relevance score
    """
    t0 = time.perf_counter()
    if pool is None:
        pool = HYBRID_POOL
    if alpha is None:
        alpha = HYBRID_ALPHA
    if bm25_boost is None:
        bm25_boost = BM25_BOOST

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
    )

    rag_logger.retrieval_performance(
        f"query_norm='{normalize_text(query)}' | query_expanded='{q_aug}' | chunks={len(chunks)} | pool={effective_pool}"
    )

    # Debug: Embedding encoding
    rag_logger.start_timer("embedding_encode")
    q_emb = emb_model.encode([q_aug], normalize_embeddings=True).astype("float32")
    D, I = index.search(q_emb, effective_pool)
    faiss_ids = I[0].tolist()
    faiss_s = D[0].tolist()
    fa_map = {
        cid: sc for cid, sc in zip(faiss_ids, faiss_s) if cid >= 0
    }  # Filter invalid IDs
    embed_time = rag_logger.end_timer("embedding_encode", log_result=False)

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

    # POST-FILTER THEO ROLE: Phát hiện role từ query và ưu tiên chunks phù hợp
    # POST-FILTERING NÂNG CAO THEO ROLE VÀ RANK VỚI SCORE ADJUSTMENT
    expected_role = detect_role_from_query(query)
    expected_rank = None
    query_lower = query.lower()

    # IMPORTANT: Kiểm tra "cao cấp" TRƯỚC "chính" để tránh match sai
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
        # Sắp xếp theo score thông thường nếu không phát hiện role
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


def load_reranker_singleton():
    if not hasattr(load_reranker_singleton, "_obj"):
        load_reranker_singleton._obj = load_reranker()
    return load_reranker_singleton._obj


def rerank_passages(query, passages, top_k=5, session_id=None, min_score=0.15):
    """
    Enhanced rerank với threshold filtering để loại bỏ passages không liên quan

    Reranking là bước tinh chỉnh cuối cùng để sắp xếp lại các passages
    theo mức độ liên quan thực sự với câu hỏi, sử dụng model chuyên dụng.

    Args:
        query (str): Câu hỏi của người dùng
        passages (list): Danh sách passages từ hybrid search
        top_k (int): Số lượng passages cuối cùng cần trả về
        min_score (float): Điểm tối thiểu để giữ lại passage (0.15 = 15%)

    Returns:
        list: Danh sách passages đã được rerank và filtered theo relevance score
    """
    rag_logger.start_timer("reranking")
    rr = load_reranker_singleton()
    if rr is None or not passages:
        rag_logger.info(
            "RERANK",
            f"Bỏ qua reranking: reranker_exists={rr is not None}, passages_count={len(passages) if passages else 0}",
        )
        return passages[:top_k]

    pairs = [(query, p["text"]) for p in passages]
    scores = rr.compute_score(pairs, normalize=True)

    # THÊM DÒNG NÀY ĐỂ GÁN ĐIỂM SỐ VÀO TỪNG CHUNK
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

    # sắp xếp lại list passages đã filtered
    out = sorted(
        filtered_passages, key=lambda p: p.get("rerank_score", 0), reverse=True
    )[:top_k]
    rerank_time = rag_logger.end_timer("reranking", log_result=False)
    # lấy điểm từ chính passage
    preview = [
        (nice_title(p["meta"]["source"]), round(p.get("rerank_score", 0), 3))
        for p in out[: min(5, len(out))]
    ]
    rag_logger.retrieval_performance(f"Rerank preview: {preview}")
    rag_logger.timing_benchmark(f"Reranking time: {rerank_time:.3f}s")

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
    )

    # Track metrics
    rag_logger.track_metric("rerank_time", rerank_time, "performance")
    rag_logger.track_metric("passages_reranked", len(passages), "retrieval")

    return out


def calculate_quality_metrics(
    chunks: List[Dict], embeddings: np.ndarray
) -> Dict[str, Any]:
    """Calculate quality metrics for the built index"""
    try:
        metrics = {
            "embedding_coverage": 100.0,  # All chunks have embeddings
            "bm25_coverage": 100.0 if BM25Okapi is not None else 0.0,
            "duplicate_chunks": 0,
            "empty_chunks": 0,
            "validation_passed": True,
            "overall_score": 0.0,
        }

        # Check for empty chunks
        empty_count = sum(1 for chunk in chunks if not chunk.get("text", "").strip())
        metrics["empty_chunks"] = empty_count

        # Check for duplicate chunks (simple text comparison)
        texts = [chunk.get("text", "") for chunk in chunks]
        unique_texts = set(texts)
        metrics["duplicate_chunks"] = len(texts) - len(unique_texts)

        # Calculate overall quality score
        total_chunks = len(chunks)
        if total_chunks > 0:
            quality_score = (
                (total_chunks - empty_count) / total_chunks * 0.3  # Non-empty chunks
                + (total_chunks - metrics["duplicate_chunks"])
                / total_chunks
                * 0.3  # Unique chunks
                + (metrics["embedding_coverage"] / 100.0) * 0.2  # Embedding coverage
                + (metrics["bm25_coverage"] / 100.0) * 0.2  # BM25 coverage
            ) * 100
            metrics["overall_score"] = min(100.0, max(0.0, quality_score))

        # Validation
        metrics["validation_passed"] = (
            empty_count == 0
            and metrics["duplicate_chunks"]
            < total_chunks * 0.1  # Less than 10% duplicates
            and embeddings.shape[0] == total_chunks
        )

        return metrics

    except Exception as e:
        rag_logger.error("QUALITY_METRICS", f"Failed to calculate quality metrics: {e}")
        return {
            "embedding_coverage": 0.0,
            "bm25_coverage": 0.0,
            "duplicate_chunks": 0,
            "empty_chunks": 0,
            "validation_passed": False,
            "overall_score": 0.0,
            "error": str(e),
        }


def calculate_chunk_statistics(chunks: List[Dict]) -> Dict[str, Any]:
    """Calculate detailed statistics for chunks"""
    try:
        if not chunks:
            return {}

        # Basic length statistics
        lengths = [len(chunk.get("text", "")) for chunk in chunks]

        statistics = {
            "avg_chunk_length": sum(lengths) / len(lengths),
            "min_chunk_length": min(lengths),
            "max_chunk_length": max(lengths),
            "articles_detected": 0,
            "annexes_detected": 0,
            "sections_detected": 0,
        }

        # Count legal structure elements
        for chunk in chunks:
            meta = chunk.get("meta", {})
            if meta.get("article"):
                statistics["articles_detected"] += 1
            if meta.get("annex"):
                statistics["annexes_detected"] += 1
            if meta.get("section_type"):
                statistics["sections_detected"] += 1

        return statistics

    except Exception as e:
        rag_logger.error("CHUNK_STATS", f"Failed to calculate chunk statistics: {e}")
        return {"error": str(e)}


def update_kb_metadata_enhanced(
    kb_manager,
    kb_name: str,
    embedding_model_name: str,
    embedding_model_path: str,
    embedding_dimension: int,
    total_documents: int,
    total_chunks: int,
    total_size_bytes: int,
    build_duration: float,
    docs: List[Dict],
    chunks: List[Dict],
    quality_metrics: Dict,
    statistics: Dict,
) -> bool:
    """Update KB metadata with enhanced information"""
    # Note: docs parameter reserved for future use
    _ = docs  # Suppress unused parameter warning
    try:
        # Basic metadata update
        success = kb_manager.update_kb_metadata(
            kb_name=kb_name,
            embedding_model_name=embedding_model_name,
            embedding_model_path=embedding_model_path,
            embedding_dimension=embedding_dimension,
            total_documents=total_documents,
            total_chunks=total_chunks,
            total_size_bytes=total_size_bytes,
            build_duration=build_duration,
        )

        if not success:
            return False

        # Get paths for enhanced metadata
        _, _, _, _, _, _, kb_metadata_path = kb_manager._get_kb_paths(kb_name)

        # Load existing metadata
        if kb_metadata_path.exists():
            with open(kb_metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
        else:
            return False

        # Add enhanced information (documents field temporarily disabled to avoid KBMetadata compatibility issues)
        # metadata["documents"] = []
        # for doc in docs:
        #     doc_chunks = [c for c in chunks if c.get("meta", {}).get("source") == doc["path"]]
        #     metadata["documents"].append({
        #         "path": doc["path"],
        #         "size_bytes": len(doc["text"].encode('utf-8')),
        #         "chunks_count": len(doc_chunks),
        #         "processed_at": datetime.now().isoformat()
        #     })

        metadata["statistics"] = statistics
        metadata["quality_metrics"] = quality_metrics

        # Role distribution analysis
        role_distribution = {}
        keyword_density = {}

        for chunk in chunks:
            role = chunk.get("meta", {}).get("role", "khac")
            role_distribution[role] = role_distribution.get(role, 0) + 1

            # Simple keyword counting
            text_lower = chunk.get("text", "").lower()
            for keyword in ["giảng viên", "nghiên cứu", "chức danh", "tiêu chuẩn"]:
                if keyword in text_lower:
                    keyword_density[keyword] = keyword_density.get(
                        keyword, 0
                    ) + text_lower.count(keyword)

        metadata["search_optimization"] = {
            "role_distribution": role_distribution,
            "keyword_density": keyword_density,
        }

        # Version history
        if "version_history" not in metadata:
            metadata["version_history"] = []

        metadata["version_history"].append(
            {
                "version": "2.0",
                "created_at": datetime.now().isoformat(),
                "embedding_model": embedding_model_name,
                "chunks": total_chunks,
                "changes": "Enhanced metadata with quality metrics and statistics",
            }
        )

        # Save enhanced metadata
        with open(kb_metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        return True

    except Exception as e:
        rag_logger.error(
            "ENHANCED_METADATA", f"Failed to update enhanced metadata: {e}"
        )
        return False


def try_canonical_answer(q_text: str, emb_model, threshold=0.85):
    if not CANON_QA.exists():
        return None
    import csv

    qs, ans = [], []
    with open(CANON_QA, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            qs.append(normalize_text(r["question"]))
            ans.append(r["answer"])
    if not qs:
        return None
    emb_q = emb_model.encode([q_text], normalize_embeddings=True)
    emb_c = emb_model.encode(qs, normalize_embeddings=True)
    sims = (emb_q @ emb_c.T)[0]
    j = int(np.argmax(sims))
    if sims[j] >= threshold:
        return ans[j] + " [Q&A chuẩn]"
    return None


def decompose_query(llm, q):
    prompt = f"""Bạn là trợ lý phân tích câu hỏi tiếng Việt.
Hãy tách câu hỏi phức tạp thành 1–3 tiểu câu hỏi ngắn gọn, mỗi dòng một mục, không thêm ký tự trang trí.
Câu hỏi: {q}
"""
    out = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": "Luôn trả lời tiếng Việt."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        max_tokens=1200,  # OPTIMIZED: Consistent token limit
    )
    text = out["choices"][0]["message"]["content"]
    subs = [normalize_text(s) for s in text.splitlines() if s.strip()]
    rag_logger.step_debugging(f"Query decomposition: {subs[:3] if subs else [q]}")
    return subs[:3] if subs else [q]


# =============================================================================
#                           RAG PIPELINE - MULTI-HOP REASONING
# =============================================================================


def multi_hop_context(q, kb, emb_model, llm, top_k=5, session_id=None):
    """
    Thực hiện multi-hop reasoning để trả lời câu hỏi phức tạp

    Multi-hop reasoning chia câu hỏi phức tạp thành các sub-queries đơn giản,
    tìm kiếm thông tin cho từng sub-query, sau đó kết hợp kết quả.

    Quy trình:
    1. Phân tách câu hỏi thành các sub-queries (query decomposition)
    2. Tìm kiếm thông tin cho từng sub-query
    3. Kết hợp và loại bỏ trùng lặp
    4. Trả về context tổng hợp

    Args:
        q (str): Câu hỏi phức tạp của người dùng
        kb (str): Tên knowledge base
        emb_model (SentenceTransformer): Embedding model
        llm (Llama): LLM model để phân tách câu hỏi
        top_k (int): Số lượng passages cho mỗi sub-query

    Returns:
        list: Danh sách passages tổng hợp từ tất cả sub-queries
    """
    rag_logger.start_timer("multi_hop")
    index, chunks, bm25 = load_index(kb)

    # Bước 1: Phân tách câu hỏi thành các sub-queries
    subs = decompose_query(llm, q)
    rag_logger.retrieval_performance(f"Multi-hop sub-queries: {subs}")

    bag, seen = [], set()
    for s in subs:
        cands = hybrid_search(
            s,
            index,
            bm25,
            chunks,
            emb_model,
            top_k=top_k,
            pool=HYBRID_POOL,
            session_id=session_id,
        )
        cands = rerank_passages(s, cands, top_k=min(3, top_k), session_id=session_id)
        for c in cands:
            uid = (c["meta"].get("source"), c["meta"].get("order"))
            if uid not in seen:
                bag.append(c)
                seen.add(uid)
    out = bag[: max(6, top_k)]

    mhop_time = rag_logger.end_timer("multi_hop", log_result=False)
    rag_logger.retrieval_performance(f"Multi-hop merged context items: {len(out)}")
    rag_logger.timing_benchmark(f"Multi-hop total time: {mhop_time:.3f}s")

    # Track metrics
    rag_logger.track_metric("multihop_time", mhop_time, "performance")
    rag_logger.track_metric("subqueries_count", len(subs), "retrieval")
    rag_logger.track_metric("merged_contexts", len(out), "retrieval")

    return out


rag_logger.info("STARTUP", "Initializing FastAPI app...")
app = FastAPI(title="RAG VI CPU v6.3", version="1.3")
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
from routes import init_kb_dependencies, init_model_dirs, init_system_dependencies
from routes.state import init_app_state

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
)

# Initialize route dependencies
init_model_dirs(ROOT, MODELS_DIR, LLM_MODELS_DIR, EMBEDDING_MODELS_DIR)
init_kb_dependencies(DATA_DIR, list_kbs, load_docs_for_kb, build_index_for_kb)
init_system_dependencies(
    DATA_DIR, INDEX_DIR, build_index_for_kb, load_emb, _llm_cache, _emb_cache
)

rag_logger.info("STARTUP", "App state initialized successfully")

# Include routers
from routes.debug import router as debug_router
from routes.knowledge_base import router as kb_router
from routes.models import router as models_router
from routes.system import router as system_router

app.include_router(debug_router)
app.include_router(models_router)
app.include_router(kb_router)
app.include_router(system_router)
rag_logger.info("STARTUP", "All routers included successfully")


@app.get("/")
def redirect_to_index():
    """Redirect root path to main interface"""
    return RedirectResponse(url="/static/index.html")


class AskReq(BaseModel):
    question: str
    kb: str = "default"
    top_k: int = 5
    force_vietnamese: bool = True
    use_hybrid: bool = True
    use_reranker: bool = True
    multi_hop: bool = False
    llm_model: str | None = None
    emb_model: str | None = None
    include_debug: bool = False


class ModelChangeReq(BaseModel):
    model_config = {"protected_namespaces": ()}
    model_type: str  # "llm" or "embedding"
    model_path: str


# KB, Models, Config endpoints moved to routes/
# - routes/knowledge_base.py
# - routes/models.py
# - routes/system.py


# Config, System, Embedding, Migration endpoints moved to routes/system.py


# Document Management APIs moved to routes/knowledge_base.py


# =============================================================================
#                           STREAMING RESPONSE HELPERS
# =============================================================================


def create_streaming_response_generator(
    req: AskReq,
    debug_session_id: str,
    emb_model,  # Reserved for future use
    llm,
    index,  # Reserved for future use
    chunks,  # Reserved for future use
    bm25,  # Reserved for future use
    ctx_items: List[Dict],
    context: str,
    sys: str,
    user_prompt: str,
    q: str,  # Reserved for future use
    retrieval_time: float,
    emb_session_id: str,
    llm_session_id: str,
    request_start_time: float,
) -> Iterator[str]:
    """
    Generator function để tạo streaming response cho LLM generation

    Yields:
        str: JSON-encoded chunks của response data
    """
    # Suppress unused parameter warnings
    _ = emb_model, index, chunks, bm25, q

    try:
        rag_logger.info("STREAMING", "Starting streaming response generator")
        # Yield initial metadata
        initial_data = {
            "type": "metadata",
            "data": {
                "session_id": debug_session_id,
                "kb": req.kb,
                "question": req.question,
                "context_length": len(context),
                "citations_count": len(ctx_items),
                "retrieval_time": retrieval_time,
                "models": {
                    "llm": req.llm_model or _current_llm_path,
                    "embedding": req.emb_model or _current_emb_path,
                },
            },
        }
        yield f"data: {json.dumps(initial_data, ensure_ascii=False)}\n\n"
        rag_logger.info("STREAMING", "Yielded initial metadata")

        # Start LLM generation with streaming
        rag_logger.start_timer("llm_generation")
        rag_logger.info("STREAMING", "Starting LLM generation")

        # Create streaming chat completion with enhanced parameters
        stream = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": sys},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,  # Increased for better diversity
            max_tokens=1200,  # Increased for complete answers
            top_p=0.9,
            repeat_penalty=1.1,
            stream=True,  # Enable streaming
        )

        # Track streaming generation
        full_answer = ""
        tokens_count = 0

        for chunk in stream:
            if chunk and "choices" in chunk and len(chunk["choices"]) > 0:
                delta = chunk["choices"][0].get("delta", {})
                content = delta.get("content", "")

                if content:
                    full_answer += content
                    tokens_count += 1

                    # Yield content chunk
                    chunk_data = {
                        "type": "content",
                        "data": {"content": content, "tokens_so_far": tokens_count},
                    }
                    yield f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"

        try:
            generation_time = rag_logger.end_timer("llm_generation", log_result=False)
        except:
            generation_time = 0.0

        # Clean the response
        ans = clean_response_text(full_answer)

        # Calculate final metrics
        total_time = time.perf_counter() - request_start_time
        tokens_per_second = tokens_count / generation_time if generation_time > 0 else 0

        # End performance tracking sessions
        model_tracker.end_session(
            emb_session_id,
            {
                "retrieval_time": retrieval_time,
                "context_length": len(context),
                "chunks_retrieved": len(ctx_items),
            },
        )

        model_tracker.end_session(
            llm_session_id,
            {
                "tokens_generated": tokens_count,
                "tokens_per_second": tokens_per_second,
                "answer_length": len(ans),
                "context_utilization": len(context) / 8000,
            },
        )

        # Create citations
        cites = []
        for i, s in enumerate(ctx_items):
            source_path = s["meta"]["source"]
            title = nice_title(source_path)
            article = s["meta"].get("article", "")

            citation = {
                "source": source_path,
                "title": title,
                "article": article,
                "citation_number": i + 1,
            }
            cites.append(citation)

        # Debug logging
        rag_debugger.breakpoint(
            "llm_generation",
            session_id=debug_session_id,
            prompt_length=len(user_prompt),
            context_length=len(context),
            generation_time=generation_time,
            tokens_used=tokens_count,
            tokens_per_second=tokens_per_second,
            answer_length=len(ans),
            llm_model=req.llm_model or _current_llm_path,
            temperature=0.1,
            max_tokens=1200,
            answer_preview=ans[:200] + "..." if ans and len(ans) > 200 else ans,
        )

        rag_debugger.breakpoint(
            "response_complete",
            session_id=debug_session_id,
            answer=ans,
            answer_length=len(ans),
            citations_count=len(cites),
            total_time=total_time,
            generation_time=generation_time,
            retrieval_time=retrieval_time,
            tokens_used=tokens_count,
            tokens_per_second=tokens_per_second,
            context_length=len(context),
            context_passages_count=len(ctx_items),
            llm_model_used=req.llm_model or _current_llm_path,
            emb_model_used=req.emb_model or _current_emb_path,
            reranker_used=req.use_reranker,
            hybrid_search_used=req.use_hybrid,
            multi_hop_used=req.multi_hop,
            kb_used=req.kb,
            response_mode="rag_streaming",
        )

        # Log generation results
        rag_logger.llm_generation(
            f"Streaming generation completed - tokens={tokens_count}, gen_time={generation_time:.3f}s, total_time={total_time:.3f}s, tps={tokens_per_second:.1f}"
        )

        # Track metrics
        rag_logger.track_metric("generation_time", generation_time, "performance")
        rag_logger.track_metric("total_request_time", total_time, "performance")
        rag_logger.track_metric("tokens_used", tokens_count, "usage")
        rag_logger.track_metric("context_length", len(context), "usage")
        rag_logger.track_metric("citations_count", len(cites), "usage")
        rag_logger.track_metric("tokens_per_second", tokens_per_second, "performance")

        # Yield final response with complete data
        final_data = {
            "type": "complete",
            "data": {
                "answer": ans,
                "citations": cites,
                "mode": "rag_streaming",
                "kb": req.kb,
                "metrics": {
                    "total_time": total_time,
                    "generation_time": generation_time,
                    "retrieval_time": retrieval_time,
                    "tokens_used": tokens_count,
                    "tokens_per_second": tokens_per_second,
                    "context_length": len(context),
                    "citations_count": len(cites),
                },
            },
        }

        # Add debug info if requested
        if hasattr(req, "include_debug") and req.include_debug:
            debug_summary = rag_debugger.end_session(debug_session_id)
            final_data["data"]["debug"] = {
                "session_id": debug_session_id,
                "summary": debug_summary.summary if debug_summary else None,
            }
        else:
            rag_debugger.end_session(debug_session_id)

        yield f"data: {json.dumps(final_data, ensure_ascii=False)}\n\n"

    except Exception as e:
        # Handle errors in streaming
        rag_logger.error("STREAMING", f"Error in streaming response: {e}")
        error_data = {
            "type": "error",
            "data": {"error": str(e), "session_id": debug_session_id},
        }
        yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"


# =============================================================================
#                           API ENDPOINT CHÍNH - RAG QUERY
# =============================================================================


@app.post("/ask/stream")
def api_ask_stream(req: AskReq):
    """
    Streaming version của API endpoint chính để xử lý câu hỏi RAG

    Trả về StreamingResponse với real-time generation từ LLM

    Args:
        req (AskReq): Request object chứa câu hỏi và các tùy chọn

    Returns:
        StreamingResponse: Server-sent events stream với real-time generation
    """
    # Bắt đầu debug session
    debug_session_id = rag_debugger.start_session()

    try:
        request_start_time = time.perf_counter()
        rag_logger.start_timer("total_request")

        # Log thông tin request
        rag_logger.info(
            "ASK_STREAM",
            f"Streaming request - kb={req.kb} top_k={req.top_k} hybrid={req.use_hybrid} reranker={req.use_reranker} multi_hop={req.multi_hop}",
        )
        rag_logger.info(
            "ASK_STREAM",
            f"Models - llm={req.llm_model or _current_llm_path} emb={req.emb_model or _current_emb_path}",
        )

        # Debug breakpoint
        rag_debugger.breakpoint(
            "request_start",
            session_id=debug_session_id,
            question=req.question,
            kb=req.kb,
            top_k=req.top_k,
            use_hybrid=req.use_hybrid,
            use_reranker=req.use_reranker,
            multi_hop=req.multi_hop,
            llm_model=req.llm_model or _current_llm_path,
            emb_model=req.emb_model or _current_emb_path,
            request_timestamp=datetime.now().isoformat(),
            force_vietnamese=getattr(req, "force_vietnamese", False),
            include_debug=getattr(req, "include_debug", False),
            streaming=True,
        )

        # Load models
        rag_logger.start_timer("model_loading")
        emb_model = load_emb(req.emb_model) if req.emb_model else load_emb()
        rag_logger.end_timer("model_loading", log_result=False)

        # Get model IDs for performance tracking
        emb_model_info = ModelInfo(
            name=Path(_current_emb_path).name,
            path=_current_emb_path,
            type="embedding",
            size_bytes=0,
        )
        emb_model_id = model_tracker.register_model(emb_model_info)

        # Start embedding performance session
        emb_session_id = model_tracker.start_session(
            emb_model_id,
            "inference",
            {
                "question_length": len(req.question),
                "kb": req.kb,
                "top_k": req.top_k,
                "streaming": True,
            },
        )

        q_norm = normalize_text(req.question)
        canon = try_canonical_answer(q_norm, emb_model)
        if canon:
            # For canonical answers, return immediately without streaming
            model_tracker.end_session(emb_session_id)
            total_time = rag_logger.end_timer("total_request", log_result=False)
            rag_logger.info(
                "ASK_STREAM", f"Served from canonical QA - total_time={total_time:.3f}s"
            )

            def canonical_generator():
                data = {
                    "type": "complete",
                    "data": {
                        "answer": canon,
                        "citations": [],
                        "mode": "canonical",
                        "kb": req.kb,
                        "metrics": {
                            "total_time": total_time,
                            "generation_time": 0,
                            "retrieval_time": 0,
                            "tokens_used": 0,
                            "tokens_per_second": 0,
                            "context_length": 0,
                            "citations_count": 0,
                        },
                    },
                }
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

            rag_debugger.end_session(debug_session_id)
            return StreamingResponse(
                canonical_generator(),
                media_type="text/plain",
                headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
            )

        # Load LLM and continue with normal RAG pipeline
        llm = load_llm(req.llm_model) if req.llm_model else load_llm()
        index, chunks, bm25 = load_index(req.kb)

        # Get LLM model ID for performance tracking
        llm_model_info = ModelInfo(
            name=Path(_current_llm_path).stem,
            path=_current_llm_path,
            type="llm",
            size_bytes=0,
        )
        llm_model_id = model_tracker.register_model(llm_model_info)

        # Start LLM performance session
        llm_session_id = model_tracker.start_session(
            llm_model_id,
            "generation",
            {
                "question_length": len(q_norm),
                "max_tokens": 1200,
                "temperature": 0.1,
                "streaming": True,
            },
        )

        q = q_norm

        # Retrieval phase
        rag_logger.start_timer("retrieval_phase")
        if req.multi_hop:
            ctx_items = multi_hop_context(
                q, req.kb, emb_model, llm, top_k=req.top_k, session_id=debug_session_id
            )
            rag_logger.retrieval_performance(
                f"Multi-hop retrieval completed - items={len(ctx_items)}"
            )
        else:
            # OPTIMIZATION: Fetch more candidates to allow for filtering
            # This ensures we have enough relevant results after role/rank filtering
            fetch_top_k = min(req.top_k * 2, 15)  # Fetch 2x candidates, max 15

            ctx_items = hybrid_search(
                q,
                index,
                bm25,
                chunks,
                emb_model,
                top_k=fetch_top_k,
                pool=HYBRID_POOL,
                session_id=debug_session_id,
            )
            if req.use_reranker:
                ctx_items = rerank_passages(
                    q, ctx_items, top_k=fetch_top_k, session_id=debug_session_id
                )
                ctx_items = reorder_context(ctx_items)
            rag_logger.retrieval_performance(
                f"Standard retrieval completed - items={len(ctx_items)} (fetched {fetch_top_k} for filtering)"
            )

        retrieval_time = rag_logger.end_timer("retrieval_phase", log_result=False)

        # Filter context by query intent BEFORE formatting (PHASE 1 improvement)
        # This prevents LLM from seeing irrelevant sources
        filtered_ctx_items, filter_warnings = filter_context_by_query_intent(
            q_norm, ctx_items
        )
        if filter_warnings:
            for warning in filter_warnings:
                rag_logger.info("CONTEXT_FILTER", warning)
            # Use filtered items and trim to requested top_k
            ctx_items = filtered_ctx_items[: req.top_k]
            rag_logger.info(
                "CONTEXT_FILTER",
                f"After filter: {len(ctx_items)} items (requested top_k={req.top_k})",
            )
        else:
            # No filtering needed, just trim to requested top_k
            ctx_items = ctx_items[: req.top_k]

        # Context formatting
        rag_logger.start_timer("context_formatting")
        context = format_context(ctx_items)
        format_time = rag_logger.end_timer("context_formatting", log_result=False)

        # System prompt and user prompt preparation
        sys = SYSTEM_PROMPT
        user_prompt = f"Câu hỏi: {q}\n\nThông tin tham khảo:\n{context}\n\nTrả lời:"

        rag_logger.info(
            "ASK_STREAM",
            f"Context prepared - length={len(context)} chars, format_time={format_time:.3f}s",
        )

        # Create streaming response
        return StreamingResponse(
            create_streaming_response_generator(
                req=req,
                debug_session_id=debug_session_id,
                emb_model=emb_model,
                llm=llm,
                index=index,
                chunks=chunks,
                bm25=bm25,
                ctx_items=ctx_items,
                context=context,
                sys=sys,
                user_prompt=user_prompt,
                q=q,
                retrieval_time=retrieval_time,
                emb_session_id=emb_session_id,
                llm_session_id=llm_session_id,
                request_start_time=request_start_time,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Cache-Control",
            },
        )

    except Exception as e:
        rag_logger.error("ASK_STREAM", f"Streaming request failed: {e}")
        rag_debugger.end_session(debug_session_id)

        def error_generator():
            data = {
                "type": "error",
                "data": {"error": str(e), "session_id": debug_session_id},
            }
            yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            error_generator(),
            media_type="text/plain",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
        )


@app.post("/ask")
def api_ask(req: AskReq):
    """
    API endpoint chính để xử lý câu hỏi RAG

    Quy trình RAG hoàn chỉnh:
    1. Khởi tạo debug session và logging
    2. Load models (LLM + Embedding)
    3. Kiểm tra canonical QA (câu trả lời có sẵn)
    4. Retrieval: Tìm kiếm thông tin liên quan
       - Standard search: Hybrid search + optional reranking
       - Multi-hop search: Phân tách câu hỏi + tìm kiếm từng phần
    5. Context formatting: Định dạng thông tin tìm được
    6. Generation: LLM tạo câu trả lời dựa trên context
    7. Response formatting: Định dạng kết quả cuối cùng

    Args:
        req (AskReq): Request object chứa câu hỏi và các tùy chọn

    Returns:
        dict: Response chứa answer, citations, mode, và debug info (nếu có)
    """
    # Bắt đầu debug session để theo dõi toàn bộ pipeline
    debug_session_id = rag_debugger.start_session()

    rag_logger.start_timer("total_request")

    # Log thông tin request để debugging
    rag_logger.info(
        "ASK",
        f"Request - kb={req.kb} top_k={req.top_k} hybrid={req.use_hybrid} reranker={req.use_reranker} multi_hop={req.multi_hop}",
    )
    rag_logger.info(
        "ASK",
        f"Models - llm={req.llm_model or _current_llm_path} emb={req.emb_model or _current_emb_path}",
    )
    rag_logger.step_debugging(
        f"Raw question: '{req.question}' | debug_session={debug_session_id}"
    )

    # Debug: Ghi lại thông tin khởi tạo request với comprehensive metadata
    rag_debugger.breakpoint(
        "request_start",
        session_id=debug_session_id,
        question=req.question,
        kb=req.kb,
        top_k=req.top_k,
        use_hybrid=req.use_hybrid,
        use_reranker=req.use_reranker,
        multi_hop=req.multi_hop,
        llm_model=req.llm_model or _current_llm_path,
        emb_model=req.emb_model or _current_emb_path,
        request_timestamp=datetime.now().isoformat(),
        force_vietnamese=getattr(req, "force_vietnamese", False),
        include_debug=getattr(req, "include_debug", False),
    )

    # Load models with optional custom paths
    rag_logger.start_timer("model_loading")
    emb_model = load_emb(req.emb_model) if req.emb_model else load_emb()
    rag_logger.end_timer("model_loading", log_result=False)

    # Get model IDs for performance tracking
    emb_model_info = ModelInfo(
        name=Path(_current_emb_path).name,
        path=_current_emb_path,
        type="embedding",
        size_bytes=0,
    )
    emb_model_id = model_tracker.register_model(emb_model_info)

    # Start embedding performance session
    emb_session_id = model_tracker.start_session(
        emb_model_id,
        "inference",
        {"question_length": len(req.question), "kb": req.kb, "top_k": req.top_k},
    )

    q_norm = normalize_text(req.question)
    canon = try_canonical_answer(q_norm, emb_model)
    if canon:
        model_tracker.end_session(emb_session_id)
        total_time = rag_logger.end_timer("total_request", log_result=False)
        rag_logger.info(
            "ASK", f"Served from canonical QA - total_time={total_time:.3f}s"
        )
        rag_logger.track_metric("canonical_answers", 1, "usage")

        # Debug: Canonical answer served
        rag_debugger.breakpoint(
            "canonical_answer",
            session_id=debug_session_id,
            answer=canon,
            total_time=total_time,
        )

        rag_debugger.end_session(debug_session_id)
        return {"answer": canon, "citations": [], "mode": "canonical"}

    llm = load_llm(req.llm_model) if req.llm_model else load_llm()
    index, chunks, bm25 = load_index(req.kb)

    # Get LLM model ID for performance tracking
    llm_model_info = ModelInfo(
        name=Path(_current_llm_path).stem,
        path=_current_llm_path,
        type="llm",
        size_bytes=Path(_current_llm_path).stat().st_size
        if Path(_current_llm_path).exists()
        else 0,
    )
    llm_model_id = model_tracker.register_model(llm_model_info)

    q = q_norm

    # Retrieval phase
    rag_logger.start_timer("retrieval_phase")
    if req.multi_hop:
        ctx_items = multi_hop_context(
            q, req.kb, emb_model, llm, top_k=req.top_k, session_id=debug_session_id
        )
        rag_logger.retrieval_performance(
            f"Multi-hop retrieval completed - items={len(ctx_items)}"
        )
    else:
        # OPTIMIZATION: Fetch more candidates to allow for filtering
        # This ensures we have enough relevant results after role/rank filtering
        fetch_top_k = min(req.top_k * 2, 15)  # Fetch 2x candidates, max 15

        ctx_items = hybrid_search(
            q,
            index,
            bm25,
            chunks,
            emb_model,
            top_k=fetch_top_k,
            pool=HYBRID_POOL,
            session_id=debug_session_id,
        )
        if req.use_reranker:
            ctx_items = rerank_passages(
                q, ctx_items, top_k=fetch_top_k, session_id=debug_session_id
            )
            ctx_items = reorder_context(ctx_items)
        rag_logger.retrieval_performance(
            f"Standard retrieval completed - items={len(ctx_items)} (fetched {fetch_top_k} for filtering)"
        )

    retrieval_time = rag_logger.end_timer("retrieval_phase", log_result=False)

    # Filter context by query intent BEFORE formatting (PHASE 1 improvement)
    # This prevents LLM from seeing irrelevant sources
    filtered_ctx_items, filter_warnings = filter_context_by_query_intent(
        q_norm, ctx_items
    )
    if filter_warnings:
        for warning in filter_warnings:
            rag_logger.info("CONTEXT_FILTER", warning)
        # Use filtered items and trim to requested top_k
        ctx_items = filtered_ctx_items[: req.top_k]
        rag_logger.info(
            "CONTEXT_FILTER",
            f"After filter: {len(ctx_items)} items (requested top_k={req.top_k})",
        )
    else:
        # No filtering needed, just trim to requested top_k
        ctx_items = ctx_items[: req.top_k]

    # Context formatting
    rag_logger.start_timer("context_formatting")
    context = format_context(ctx_items)
    format_time = rag_logger.end_timer("context_formatting", log_result=False)

    # Debug: Context formatting
    rag_debugger.breakpoint(
        "context_formatting",
        session_id=debug_session_id,
        raw_passages_count=len(ctx_items),
        formatted_context_length=len(context),
        formatting_time=format_time,
        context_preview=context[:500] + "..." if len(context) > 500 else context,
        passages_sources=[
            item["meta"].get("source", "unknown") for item in ctx_items[:5]
        ],
    )

    rag_logger.info(
        "ASK",
        f"Context prepared - length={len(context)} chars, format_time={format_time:.3f}s",
    )
    rag_logger.step_debugging(f"Formatted context:\n{context}")

    # End embedding session with retrieval metrics
    model_tracker.end_session(
        emb_session_id,
        {
            "retrieval_time": retrieval_time,
            "context_length": len(context),
            "chunks_retrieved": len(ctx_items),
        },
    )

    sys = SYSTEM_PROMPT
    if req.force_vietnamese and "TIẾNG VIỆT" not in sys.upper():
        sys = "Luôn trả lời bằng TIẾNG VIỆT.\n" + sys

    tail = (
        "- Nếu thông tin còn thiếu: nêu rõ phần cần kiểm chứng thêm và đưa ra hướng dẫn dựa trên văn bản dẫn chiếu."
        if not STRICT_MODE
        else "- Nếu thiếu ngữ cảnh: nêu rõ “không đủ căn cứ”."
    )

    user_prompt = f"""[THÔNG TIN THAM KHẢO]
{context}

[CÂU HỎI]
{q}

[YÊU CẦU BẮT BUỘC]
1. CHỈ trả lời thông tin về đối tượng được hỏi. LỌC BỎ các đối tượng khác.
2. KHÔNG dùng markdown CODE BLOCK (```)
3. Xuống dòng cho mỗi ý. Có dòng trống trước danh sách.
4. Luôn có trích dẫn [n].
{tail}"""

    # Log prompts for debugging
    rag_logger.step_debugging(f"System prompt:\n{sys}")
    rag_logger.step_debugging(f"User prompt:\n{user_prompt}")

    # Start LLM performance tracking session
    llm_session_id = model_tracker.start_session(
        llm_model_id,
        "generation",
        {
            "question_length": len(q),
            "context_length": len(context),
            "max_tokens": 1200,
            "temperature": 0.1,
        },
    )

    # LLM generation phase
    rag_logger.start_timer("llm_generation")
    out = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": sys},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.1,  # Very low for consistency
        max_tokens=1200,  # OPTIMIZED: Reduced from 65536 for faster generation
        top_p=0.9,  # Focus on high probability tokens
        repeat_penalty=1.05,  # Reduce repetition
        stream=False,  # Ensure we get a dict response, not an iterator
    )
    generation_time = rag_logger.end_timer("llm_generation", log_result=False)

    # Type assertion to help type checker understand this is a dict, not an iterator
    raw_ans = out["choices"][0]["message"]["content"] or ""  # type: ignore

    # Làm sạch response để tránh các lỗi thuật ngữ
    ans = clean_response_text(raw_ans)

    total_time = rag_logger.end_timer("total_request", log_result=False)

    # Calculate tokens per second if available
    tokens_used = out.get("usage", {}).get("total_tokens", 0)  # type: ignore
    tokens_per_second = (
        tokens_used / generation_time
        if generation_time > 0 and isinstance(tokens_used, (int, float))
        else 0
    )

    # End LLM performance tracking with detailed metrics
    model_tracker.end_session(
        llm_session_id,
        {
            "tokens_generated": tokens_used,
            "tokens_per_second": tokens_per_second,
            "answer_length": len(ans),
            "context_utilization": len(context)
            / 8000,  # Rough estimate of context utilization
        },
    )

    # Debug: LLM generation
    rag_debugger.breakpoint(
        "llm_generation",
        session_id=debug_session_id,
        prompt_length=len(user_prompt),
        context_length=len(context),
        generation_time=generation_time,
        tokens_used=tokens_used,
        tokens_per_second=tokens_per_second,
        answer_length=len(ans) if ans else 0,
        llm_model=req.llm_model or _current_llm_path,
        temperature=0.1,
        max_tokens=1200,  # Consistent with actual setting
        answer_preview=ans[:200] + "..." if ans and len(ans) > 200 else ans,
    )

    # Log generation results
    rag_logger.llm_generation(
        f"Generation completed - tokens={tokens_used}, gen_time={generation_time:.3f}s, total_time={total_time:.3f}s, tps={tokens_per_second:.1f}"
    )
    rag_logger.step_debugging(f"Generated answer:\n{ans}")

    # Track comprehensive metrics
    rag_logger.track_metric("generation_time", generation_time, "performance")
    rag_logger.track_metric("total_request_time", total_time, "performance")
    rag_logger.track_metric(
        "tokens_used",
        tokens_used if isinstance(tokens_used, (int, float)) else 0,
        "usage",
    )
    rag_logger.track_metric("context_length", len(context), "usage")
    rag_logger.track_metric("citations_count", len(ctx_items), "usage")
    rag_logger.track_metric("tokens_per_second", tokens_per_second, "performance")

    # System resource tracking
    system_info = rag_logger.get_system_info()
    rag_logger.track_metric("cpu_usage", system_info.get("cpu_percent", 0), "system")
    rag_logger.track_metric(
        "memory_usage", system_info.get("memory_percent", 0), "system"
    )

    # Tạo citations theo thứ tự chính xác của ctx_items để khớp với citation numbers trong context
    # Điều này đảm bảo [1], [2], [3]... trong response khớp với danh sách nguồn
    cites = []
    for i, s in enumerate(ctx_items):
        source_path = s["meta"]["source"]
        title = nice_title(source_path)
        article = s["meta"].get("article", "")

        # Nếu không có article trong metadata, cố gắng trích xuất từ text
        if not article:
            import re

            text = s.get("text", "")
            # Tìm pattern "Điều X" hoặc "Điều X. Tên điều"
            match = re.search(r"Điều\s+(\d+)(?:\.\s*([^\.]{0,50}))?", text)
            if match:
                dieu_num = match.group(1)
                dieu_title = match.group(2).strip() if match.group(2) else ""
                article = f"Điều {dieu_num}" + (f". {dieu_title}" if dieu_title else "")

        citation = {
            "source": source_path,
            "title": title,
            "article": article,
            "citation_number": i + 1,  # Thêm số thứ tự để debug
        }
        cites.append(citation)

    # Debug logging để kiểm tra citation mapping
    rag_logger.info(
        "CITATIONS",
        f"Created {len(cites)} citations for {len(ctx_items)} context items",
    )
    for i, cite in enumerate(cites[:5]):  # Log first 5 citations
        rag_logger.debug(
            "CITATION_MAP",
            f"[{i + 1}] -> {cite['title']} (article: {cite.get('article', 'N/A')})",
        )

    # Debug: Final response với comprehensive metrics
    rag_debugger.breakpoint(
        "response_complete",
        session_id=debug_session_id,
        answer=ans,
        answer_length=len(ans) if ans else 0,
        citations_count=len(cites),
        citations_data=[
            {
                "source": cite.get("source", ""),
                "title": cite.get("title", ""),
                "article": cite.get("article", ""),
            }
            for cite in cites[:5]
        ],  # First 5 citations for debug
        total_time=total_time,
        generation_time=generation_time,
        retrieval_time=retrieval_time,
        tokens_used=tokens_used,
        tokens_per_second=tokens_per_second,
        context_length=len(context),
        context_passages_count=len(ctx_items),
        llm_model_used=req.llm_model or _current_llm_path,
        emb_model_used=req.emb_model or _current_emb_path,
        reranker_used=req.use_reranker,
        hybrid_search_used=req.use_hybrid,
        multi_hop_used=req.multi_hop,
        kb_used=req.kb,
        response_mode="rag",
    )

    # End debug session
    debug_summary = rag_debugger.end_session(debug_session_id)

    response = {"answer": ans, "citations": cites, "mode": "rag", "kb": req.kb}

    # Add debug info if requested
    if hasattr(req, "include_debug") and req.include_debug:
        response["debug"] = {
            "session_id": debug_session_id,
            "summary": debug_summary.summary if debug_summary else None,
        }

    return response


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
    """
    Pre-load default models during application startup

    This function attempts to load both LLM and embedding models
    to reduce first-request latency. It handles errors gracefully
    and doesn't block server startup if models fail to load.
    """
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

    rag_logger.info("PRELOAD", "Model pre-loading completed")


# =============================================================================
#                    ENHANCED FEATURES INTEGRATION
# =============================================================================
# Tích hợp các tính năng nâng cao: Streaming, Analytics Dashboard, Conversation Memory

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
        uvicorn.run("index_and_run:app", host=args.host, port=args.port, reload=False)
    except Exception as e:
        rag_logger.error("STARTUP", f"Failed to start server: {e}")
        raise
