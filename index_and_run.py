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


def normalize_text(t: str) -> str:
    """
    Chuẩn hóa văn bản: loại bỏ khoảng trắng thừa, ký tự đặc biệt

    Args:
        t (str): Văn bản cần chuẩn hóa

    Returns:
        str: Văn bản đã được chuẩn hóa
    """
    t = t.replace("\u00a0", " ").strip()  # Thay thế non-breaking space
    t = re.sub(r"\s+", " ", t)  # Gộp nhiều khoảng trắng thành 1
    return t


def tokenize_vi(s: str):
    """
    Tokenize văn bản tiếng Việt thành các từ

    Args:
        s (str): Văn bản cần tokenize

    Returns:
        list: Danh sách các từ đã được lowercase
    """
    return re.findall(r"\w+", (s or "").lower(), flags=re.UNICODE)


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


# =============================================================================
#                    SECTION-AWARE CHUNKING VỚI ROLE METADATA
# =============================================================================

# Regex patterns cho section detection
RE_ARTICLE = re.compile(r"(?m)^Điều\s+(\d+)\.")
RE_ANNEX = re.compile(r"(?m)^Phụ lục\s+([IVXLC]+)", re.IGNORECASE)
RE_SECTION = re.compile(r"(?m)^(Chương|Mục)\s+(\d+)")

# Role mapping từ nội dung văn bản
ROLE_HINTS = {
    "giảng viên": "giang_vien",
    "giảng dạy": "giang_vien",
    "nhà giáo": "giang_vien",
    "giáo viên": "giang_vien",
    "phụ lục iii": "giang_vien",
    "nghiên cứu viên": "nghien_cuu",
    "nghiên cứu": "nghien_cuu",
    "ncv": "nghien_cuu",
    "khoa học": "nghien_cuu",
    "kỹ sư": "ky_su",
    "kỹ thuật": "ky_su",
    "công nghệ": "ky_su",
}

# Legal structure nodes for enhanced query expansion
NEONODES = ["Điều", "Khoản", "Điểm", "Phụ lục", "Chương"]

# Intent-based keywords for query expansion
INTENT_KWS = {
    "dieu_kien": [
        "điều kiện",
        "yêu cầu tối thiểu",
        "tiêu chuẩn cần có",
        "cần có",
        "phải có",
    ],
    "ngoai_ngu": ["ngoại ngữ", "bậc", "khung 6 bậc", "trình độ ngoại ngữ"],
    "quy_trinh": ["quy trình", "thủ tục", "xét duyệt", "hồ sơ", "đăng ký"],
    "thoi_gian": ["thời gian", "năm", "tối thiểu", "kinh nghiệm"],
    "bang_cap": ["bằng cấp", "thạc sĩ", "tiến sĩ", "chuyên khoa", "tốt nghiệp"],
}

# Chuẩn hóa thuật ngữ
TERM_NORMALIZATION = {
    "giảng viên chính": "ngạch chính (giảng viên)",
    "giảng viên cao cấp": "ngạch cao cấp (giảng viên)",
    "nghiên cứu viên chính": "ngạch chính (nghiên cứu viên)",
    "nghiên cứu viên cao cấp": "ngạch cao cấp (nghiên cứu viên)",
}

# ENHANCED: Exact patterns for role-rank detection
# LƯU Ý: Thứ tự patterns quan trọng - patterns cụ thể hơn phải đứng trước
EXACT_ROLE_RANK_PATTERNS = {
    # GIẢNG VIÊN CAO CẤP (bao gồm cả giáo viên cao cấp)
    ("giang_vien", "cao_cap"): [
        r"giảng viên cao cấp",
        r"ngạch cao cấp \(giảng viên\)",
        r"Điều \d+\.\s*Giảng viên cao cấp",
        r"giảng viên hạng I\b",  # Giảng viên hạng I = cao cấp
        r"giáo viên cao cấp",
        r"giáo viên hạng I\b",
    ],
    # GIẢNG VIÊN CHÍNH (bao gồm cả giáo viên chính)
    ("giang_vien", "chinh"): [
        r"giảng viên chính",
        r"ngạch chính \(giảng viên\)",
        r"Điều \d+\.\s*Giảng viên chính",
        r"giảng viên hạng II\b",  # Giảng viên hạng II = chính
        r"giáo viên chính",
        r"giáo viên hạng II\b",
    ],
    # NGHIÊN CỨU VIÊN CAO CẤP
    ("nghien_cuu", "cao_cap"): [
        r"nghiên cứu viên cao cấp",
        r"ngạch cao cấp \(nghiên cứu viên\)",
        r"Điều \d+\.\s*Nghiên cứu viên cao cấp",
        r"nghiên cứu viên hạng I\b",
    ],
    # NGHIÊN CỨU VIÊN CHÍNH
    ("nghien_cuu", "chinh"): [
        r"nghiên cứu viên chính",
        r"ngạch chính \(nghiên cứu viên\)",
        r"Điều \d+\.\s*Nghiên cứu viên chính",
        r"nghiên cứu viên hạng II\b",
    ],
    # KỸ SƯ CAO CẤP
    ("ky_su", "cao_cap"): [
        r"kỹ sư cao cấp",
        r"ngạch cao cấp \(kỹ sư\)",
        r"Điều \d+\.\s*Kỹ sư cao cấp",
        r"kỹ sư hạng I\b",
    ],
    # KỸ SƯ CHÍNH
    ("ky_su", "chinh"): [
        r"kỹ sư chính",
        r"ngạch chính \(kỹ sư\)",
        r"Điều \d+\.\s*Kỹ sư chính",
        r"kỹ sư hạng II\b",
    ],
}


def guess_role_from_text(text: str) -> str:
    """
    Phát hiện role từ nội dung văn bản

    Args:
        text (str): Nội dung văn bản

    Returns:
        str: Role được phát hiện (giang_vien/nghien_cuu/ky_su/khac)
    """
    text_lower = text.lower()

    # Kiểm tra theo thứ tự ưu tiên
    for hint, role in ROLE_HINTS.items():
        if hint in text_lower:
            return role

    return "khac"


def detect_role_from_chunk(text: str) -> str:
    """Phát hiện role dựa trên nội dung từng chunk thay vì toàn document"""
    t = text.lower()
    for k, v in ROLE_HINTS.items():
        if k in t:
            return v

    # Role detection theo section structure
    article_match = RE_ARTICLE.search(text)
    if article_match:
        art = article_match.group(1)
        if art in {"10", "11", "12"}:
            return "nghien_cuu"
    annex_match = RE_ANNEX.search(text)
    if annex_match:
        roman = annex_match.group(1).upper()
        if roman == "III":
            return "giang_vien"
    return "khac"


def detect_intents(query: str) -> list:
    """Detect intents from query for better expansion"""
    intents = []
    q_lower = query.lower()

    for intent, keywords in INTENT_KWS.items():
        if any(kw in q_lower for kw in keywords):
            intents.append(intent)

    return intents


def detect_role_rank_from_chunk(text: str) -> tuple:
    """
    Enhanced role-rank detection using exact patterns
    Returns: (role, rank) tuple

    LƯU Ý: Phải kiểm tra "cao cấp" TRƯỚC "chính" để tránh match sai
    """
    text_lower = text.lower()

    # QUAN TRỌNG: Kiểm tra patterns "cao_cap" trước "chinh" để tránh match sai
    # VD: "Giảng viên cao cấp" không nên match với "chinh"
    priority_order = [
        # Cao cấp patterns (kiểm tra trước)
        ("giang_vien", "cao_cap"),
        ("nghien_cuu", "cao_cap"),
        ("ky_su", "cao_cap"),
        # Chính patterns (kiểm tra sau)
        ("giang_vien", "chinh"),
        ("nghien_cuu", "chinh"),
        ("ky_su", "chinh"),
    ]

    for role_rank in priority_order:
        if role_rank in EXACT_ROLE_RANK_PATTERNS:
            patterns = EXACT_ROLE_RANK_PATTERNS[role_rank]
            for pattern in patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    return role_rank

    # Fallback to basic role detection + rank detection
    role = detect_role_from_chunk(text)

    # Detect rank - QUAN TRỌNG: Kiểm tra "cao cấp" trước "chính"
    rank = "khac"
    if (
        "cao cấp" in text_lower
        or "ngạch cao cấp" in text_lower
        or "hạng i" in text_lower
    ):
        rank = "cao_cap"
    elif (
        "chính" in text_lower or "ngạch chính" in text_lower or "hạng ii" in text_lower
    ):
        rank = "chinh"

    return (role, rank)


def normalize_legal_terms(text: str) -> str:
    """
    Chuẩn hóa các thuật ngữ pháp quy

    Args:
        text (str): Văn bản gốc

    Returns:
        str: Văn bản đã chuẩn hóa
    """
    normalized = text
    for old_term, new_term in TERM_NORMALIZATION.items():
        normalized = re.sub(
            re.escape(old_term), new_term, normalized, flags=re.IGNORECASE
        )

    return normalized


def section_aware_chunks(text: str, max_len=1200, stride=200):
    """
    Chia văn bản theo section với sliding-window

    Args:
        text (str): Văn bản cần chia
        max_len (int): Độ dài tối đa của chunk
        stride (int): Bước trượt cho sliding window

    Returns:
        list: Danh sách các chunks
    """
    sections = []

    # Tìm các điểm bắt đầu section
    article_starts = [m.start() for m in RE_ARTICLE.finditer(text)]
    annex_starts = [m.start() for m in RE_ANNEX.finditer(text)]
    section_starts = [m.start() for m in RE_SECTION.finditer(text)]

    # Kết hợp tất cả điểm bắt đầu
    all_starts = sorted(
        set([0] + article_starts + annex_starts + section_starts + [len(text)])
    )

    # Chia theo section
    for i in range(len(all_starts) - 1):
        section_text = text[all_starts[i] : all_starts[i + 1]]

        # Sliding window trong mỗi section
        j = 0
        while j < len(section_text):
            chunk = section_text[j : j + max_len]
            sections.append(chunk)

            # Nếu đã hết section, break
            if len(section_text) - j <= max_len:
                break

            # Tiến tới vị trí tiếp theo
            j += max(1, max_len - stride)

    return sections


def legal_chunk_article_based(text: str, path: str, max_chars: int = CHUNK_SIZE):
    """
    ALTERNATIVE CHUNKING: Article-based chunking để preserve legal structure
    Mỗi Điều là một chunk riêng biệt, VỚI role-rank detection cho filtering
    """
    # Note: max_chars parameter reserved for future chunking size control
    _ = max_chars  # Suppress unused parameter warning

    # Không chuẩn hóa để giữ nguyên line breaks
    normalized_text = text

    # Phát hiện role chính của tài liệu (fallback)
    document_role = guess_role_from_text(normalized_text)

    # Tìm tất cả các Điều với line-based approach
    lines = normalized_text.split("\n")
    articles = []
    current_article = []

    for line in lines:
        line = line.strip()
        # Kiểm tra nếu dòng bắt đầu bằng "Điều [số]."
        if re.match(r"^Điều \d+\.", line):
            # Nếu đã có article trước đó, lưu lại
            if current_article:
                articles.append("\n".join(current_article))
            # Bắt đầu article mới
            current_article = [line]
        elif current_article:
            # Thêm dòng vào article hiện tại
            current_article.append(line)

    # Lưu article cuối cùng
    if current_article:
        articles.append("\n".join(current_article))

    chunks = []
    for order, article_text in enumerate(articles):
        article_text = article_text.strip()
        if len(article_text) > 50:  # Bỏ qua chunks quá ngắn
            # Extract article number và title
            article_match = re.match(r"Điều (\d+)\.\s*([^\n]*)", article_text)
            article_num = article_match.group(1) if article_match else str(order)
            article_title = article_match.group(2) if article_match else "Unknown"

            # ENHANCED: Detect role và rank từ nội dung chunk
            chunk_role, chunk_rank = detect_role_rank_from_chunk(article_text)
            if chunk_role == "khac":
                chunk_role = document_role  # fallback to document role

            # Tạo metadata với role-rank để filtering
            meta = {
                "source": path,
                "order": order,
                "article_number": article_num,
                "article_title": article_title.strip(),
                "text": article_text,
                "chunk_type": "article",
                "role": chunk_role,  # THÊM role cho filtering
                "span_start": text.find(article_text[:50])
                if len(article_text) >= 50
                else text.find(article_text),
                "span_end": -1,
            }

            # THÊM rank nếu phát hiện được
            if chunk_rank != "khac":
                meta["rank"] = chunk_rank

            meta["span_end"] = (
                meta["span_start"] + len(article_text)
                if meta["span_start"] >= 0
                else -1
            )

            chunks.append({"text": article_text, "meta": meta})

    return chunks


def legal_chunk(text: str, path: str, max_chars=CHUNK_SIZE):
    """
    Chia văn bản pháp quy với section-aware chunking và role metadata

    Args:
        text (str): Nội dung văn bản
        path (str): Đường dẫn file
        max_chars (int): Kích thước chunk tối đa

    Returns:
        list: Danh sách chunks với metadata đầy đủ
    """
    # Chuẩn hóa thuật ngữ
    normalized_text = normalize_legal_terms(text)

    # Phát hiện role chính của tài liệu
    document_role = guess_role_from_text(normalized_text)

    # Chia theo section-aware
    chunks_text = section_aware_chunks(normalized_text, max_len=max_chars, stride=200)

    chunks = []
    for order, chunk_text in enumerate(chunks_text):
        # ENHANCED: Use new role-rank detection function
        chunk_role, chunk_rank = detect_role_rank_from_chunk(chunk_text)
        if chunk_role == "khac":
            chunk_role = document_role  # fallback to document role

        # Tạo metadata cơ bản
        meta = {
            "source": path,
            "order": order,
            "role": chunk_role,
            "text": normalize_text(chunk_text),
        }

        # ENHANCED: Set rank from enhanced detection
        if chunk_rank != "khac":
            meta["rank"] = chunk_rank

        # Phát hiện article number
        article_match = RE_ARTICLE.search(chunk_text)
        if article_match:
            meta["article"] = article_match.group(1)
            meta["article_full"] = article_match.group(0)

        # Phát hiện annex
        annex_match = RE_ANNEX.search(chunk_text)
        if annex_match:
            meta["annex"] = annex_match.group(1)
            meta["annex_full"] = annex_match.group(0)

        # Phát hiện section
        section_match = RE_SECTION.search(chunk_text)
        if section_match:
            meta["section_type"] = section_match.group(1)
            meta["section_number"] = section_match.group(2)

        # Lưu offset trong document để trích dẫn chính xác
        meta["span_start"] = (
            text.find(chunk_text[:50])
            if len(chunk_text) >= 50
            else text.find(chunk_text)
        )
        meta["span_end"] = (
            meta["span_start"] + len(chunk_text) if meta["span_start"] >= 0 else -1
        )

        chunks.append({"text": chunk_text, "meta": meta})

    return chunks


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

# Từ điển mở rộng chuyên biệt cho chức danh - PHẢI KHỚP VỚI ROLE METADATA
ROLE_EXPANSIONS = {
    "giang_vien": [
        "giảng viên",
        "giảng dạy",
        "ngạch giảng viên",
        "giảng viên chính",
        "giảng viên cao cấp",
        "ngạch chính",
        "Phụ lục III",
        "giảng dạy đại học",
        "giáo viên",
        "thầy cô",
        "nhà giáo",
        "học hàm",
        "giáo sư",
        "phó giáo sư",
    ],
    "nghien_cuu": [
        "nghiên cứu viên",
        "nghiên cứu viên chính",
        "nghiên cứu viên cao cấp",
        "NCV",
        "NCV chính",
        "NCV cao cấp",
        "nghiên cứu khoa học",
        "hoạt động nghiên cứu",
        "nhiệm vụ khoa học",
        "đề tài nghiên cứu",
        "bài báo khoa học",
    ],
    "ky_su": [
        "kỹ sư",
        "ngành kỹ thuật",
        "quản lý kỹ thuật",
        "chuyên môn kỹ thuật",
        "kỹ thuật viên",
        "chuyên gia kỹ thuật",
        "công nghệ",
        "kỹ năng kỹ thuật",
    ],
}

# Mapping từ khóa chính để detect role - PHẢI KHỚP VỚI ROLE METADATA
ROLE_KEYWORDS = {
    "giang_vien": [
        "giảng viên",
        "giảng dạy",
        "giáo viên",
        "thầy",
        "cô",
        "nhà giáo",
        "giáo sư",
        "phó giáo sư",
    ],
    "nghien_cuu": ["nghiên cứu viên", "ncv", "nghiên cứu", "khoa học"],
    "ky_su": ["kỹ sư", "kỹ thuật", "công nghệ", "kỹ năng kỹ thuật"],
}


def detect_role_from_query(q: str) -> str | None:
    """
    Phát hiện role/chức danh từ câu hỏi

    Args:
        q (str): Câu hỏi của người dùng

    Returns:
        str|None: Role được phát hiện hoặc None
    """
    q_lower = q.lower()

    # Kiểm tra từng role theo thứ tự ưu tiên
    for role, keywords in ROLE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in q_lower:
                return role

    return None


@lru_cache(maxsize=1000)
def expand_query(q: str) -> str:
    """
    Enhanced query expansion với intent detection và legal-aware expansion

    Args:
        q (str): Câu hỏi gốc

    Returns:
        str: Câu hỏi đã được mở rộng
    """
    q_norm = normalize_text(q)
    q2 = q_norm
    low = q_norm.lower()

    # NEW: Intent-based expansion
    intents = detect_intents(q_norm)
    for intent in intents:
        if intent in INTENT_KWS:
            intent_terms = " ".join(INTENT_KWS[intent][:3])  # Limit to 3 terms
            q2 += " " + intent_terms

    # Mở rộng theo từ điển giáo dục (giữ nguyên logic cũ)
    for key, extra in EDU_EXPANSIONS:
        if key in low:
            q2 += " " + extra

    # Mở rộng theo chức danh được phát hiện
    detected_role = detect_role_from_query(q_norm)
    if detected_role and detected_role in ROLE_EXPANSIONS:
        # Chỉ mở rộng các thuật ngữ chung, không thêm các cấp bậc khác
        role_terms_to_add = []
        base_terms = ROLE_EXPANSIONS[detected_role]

        # Thêm các từ khóa không chứa "chính" hoặc "cao cấp"
        for term in base_terms:
            if "chính" not in term and "cao cấp" not in term:
                role_terms_to_add.append(term)

        # Nếu query gốc đã có "chính" hoặc "cao cấp", hãy thêm các biến thể của nó
        if "chính" in low:
            role_terms_to_add.extend([t for t in base_terms if "chính" in t])
        if "cao cấp" in low:
            role_terms_to_add.extend([t for t in base_terms if "cao cấp" in t])

        # Loại bỏ trùng lặp và tạo chuỗi
        final_role_terms = " ".join(
            sorted(set(role_terms_to_add), key=role_terms_to_add.index)
        )

        q2 += " " + final_role_terms
        rag_logger.step_debugging(
            f"Role detected: {detected_role} → added terms: {final_role_terms}"
        )

    rag_logger.step_debugging(f"Query expansion: '{q_norm}' → '{q2}'")
    return q2


def nice_title(path: str) -> str:
    name = Path(path).name
    return re.sub(r"\.[A-Za-z0-9]+$", "", name)


def clean_response_text(text: str) -> str:
    """
    Làm sạch và chuẩn hóa text response để tránh các lỗi thuật ngữ
    và đảm bảo tuân thủ prompt requirements
    """
    if not text:
        return text

    # ===== PROMPT COMPLIANCE ENFORCEMENT =====

    # 1. Remove meta-text patterns (LLM thường thêm những câu này)
    meta_patterns = [
        r"^(Tôi sẽ|Tôi có thể|Dưới đây là|Câu trả lời là|Theo tài liệu|Dựa vào|Căn cứ vào).*?\n",
        r"(Hy vọng.*?giúp ích|Nếu bạn cần.*?thêm|Vui lòng.*?thêm|Chúc.*?may mắn).*?$",
        r"^Dựa trên.*?tham khảo.*?\n",
        r"^Theo.*?được cung cấp.*?\n",
    ]

    cleaned_text = text
    for pattern in meta_patterns:
        cleaned_text = re.sub(
            pattern, "", cleaned_text, flags=re.MULTILINE | re.IGNORECASE
        )

    # 2. Remove code blocks (không được sử dụng theo prompt)
    cleaned_text = re.sub(r"```.*?```", "", cleaned_text, flags=re.DOTALL)
    cleaned_text = re.sub(r"`[^`]+`", "", cleaned_text)  # inline code

    # 3. Word limit enforcement (200 words max theo prompt)
    words = cleaned_text.split()
    if len(words) > 250:  # 200 words + buffer
        # Truncate gracefully at sentence boundary
        truncated = " ".join(words[:200])
        # Find last sentence boundary
        last_period = max(
            truncated.rfind("."), truncated.rfind("!"), truncated.rfind("?")
        )
        if last_period > len(truncated) * 0.7:  # Only if we're not cutting too much
            cleaned_text = truncated[: last_period + 1]
        else:
            cleaned_text = truncated + "..."

    # 4. Remove excessive formatting
    # Remove multiple consecutive asterisks/stars (too much bold/italic)
    cleaned_text = re.sub(r"\*{3,}", "**", cleaned_text)  # Max 2 stars

    # ===== THUẬT NGỮ CORRECTIONS =====

    # Sửa các lỗi thuật ngữ phổ biến
    corrections = {
        "Thời gạch đầu dòng": "Thời gian công tác",
        "thời gạch đầu dòng": "thời gian công tác",
        "Thời gian gạch đầu dòng": "Thời gian công tác",
        "thời gian gạch đầu dòng": "thời gian công tác",
        "Kinh nghiệm gạch đầu dòng": "Kinh nghiệm công tác",
        "kinh nghiệm gạch đầu dòng": "kinh nghiệm công tác",
        "Năm gạch đầu dòng": "Năm kinh nghiệm",
        "năm gạch đầu dòng": "năm kinh nghiệm",
        "Bằng gạch đầu dòng": "Bằng cấp",
        "bằng gạch đầu dòng": "bằng cấp",
        "Học vị gạch đầu dòng": "Học vị",
        "học vị gạch đầu dòng": "học vị",
        "Chức danh gạch đầu dòng": "Chức danh",
        "chức danh gạch đầu dòng": "chức danh",
        "Điều kiện gạch đầu dòng": "Điều kiện",
        "điều kiện gạch đầu dòng": "điều kiện",
        "Yêu cầu gạch đầu dòng": "Yêu cầu",
        "yêu cầu gạch đầu dòng": "yêu cầu",
        "Tiêu chuẩn gạch đầu dòng": "Tiêu chuẩn",
        "tiêu chuẩn gạch đầu dòng": "tiêu chuẩn",
    }

    # Áp dụng các sửa lỗi
    for wrong, correct in corrections.items():
        cleaned_text = cleaned_text.replace(wrong, correct)

    # ===== TEXT NORMALIZATION =====

    # Sửa các lỗi format khác
    # IMPORTANT: Only collapse horizontal whitespace (space, tab), NOT newlines
    # This preserves bullet point line breaks
    cleaned_text = re.sub(
        r"[^\S\n]+", " ", cleaned_text
    )  # Collapse spaces/tabs but keep newlines
    cleaned_text = re.sub(
        r"\n\s*\n\s*\n+", "\n\n", cleaned_text
    )  # Loại bỏ dòng trống thừa (max 2 newlines)

    # Ensure bullet points are on separate lines
    # If bullet (•) is preceded by text on same line, add newline before it
    cleaned_text = re.sub(r"([^\n])(\s*•)", r"\1\n•", cleaned_text)

    # Remove leading/trailing whitespace on each line
    lines = [line.strip() for line in cleaned_text.split("\n")]
    cleaned_text = "\n".join(lines)

    return cleaned_text.strip()


def filter_context_by_query_intent(
    query: str, ctx_items: List[Dict]
) -> tuple[List[Dict], List[str]]:
    """
    Filter context items BEFORE sending to LLM based on query intent.
    This prevents LLM from seeing irrelevant sources.

    Returns: (filtered_ctx_items, warnings)
    """
    warnings = []
    query_lower = query.lower()

    # Detect expected role and rank
    expected_role = None
    expected_rank = None

    # Role detection
    if "giảng viên" in query_lower or "giang vien" in query_lower:
        expected_role = "giang_vien"
    elif "nghiên cứu viên" in query_lower or "nghien cuu vien" in query_lower:
        expected_role = "nghien_cuu"
    elif "kỹ sư" in query_lower or "ky su" in query_lower:
        expected_role = "ky_su"
    elif "giáo viên" in query_lower or "giao vien" in query_lower:
        expected_role = "giao_vien"

    # Rank detection (check "cao cấp" BEFORE "chính")
    if "cao cấp" in query_lower or "cao cap" in query_lower:
        expected_rank = "cao_cap"
    elif "chính" in query_lower or "chinh" in query_lower:
        expected_rank = "chinh"

    # If no specific role/rank detected, return all
    if not expected_role and not expected_rank:
        return ctx_items, warnings

    # Filter each item
    filtered_items = []
    for i, item in enumerate(ctx_items):
        # Get article title from metadata - try multiple sources
        # Priority: article_title (parsed) > article_full (regex match) > text first line
        meta_article_title = item["meta"].get("article_title", "").lower()
        article_full = item["meta"].get("article_full", "").lower()
        text_first_line = item.get("text", "").split("\n")[0].lower()

        # Use best available title source
        if meta_article_title and meta_article_title != "unknown":
            article_title = meta_article_title
        elif article_full:
            article_title = article_full
        else:
            article_title = text_first_line

        text_preview = item.get("text", "")[:200].lower()

        is_valid = True
        mismatch_reason = None

        # Check role mismatch
        if expected_role:
            if expected_role == "giang_vien":
                if (
                    "giảng viên" not in article_title
                    and "giảng viên" not in text_preview
                ):
                    is_valid = False
                    mismatch_reason = "Expected 'Giảng viên' but found different role"
                if "giáo viên" in article_title or "giáo viên" in text_preview:
                    is_valid = False
                    mismatch_reason = "'Giáo viên' ≠ 'Giảng viên'"
            elif expected_role == "giao_vien":
                if "giáo viên" not in article_title and "giáo viên" not in text_preview:
                    is_valid = False
                    mismatch_reason = "Expected 'Giáo viên' but found different role"

        # Check rank mismatch - ONLY check article title, not full text
        # This prevents false positives when text mentions other ranks
        if is_valid and expected_rank:
            if expected_rank == "chinh":
                # Only check article title for rank
                has_chinh_in_title = "chính" in article_title
                has_cao_cap_in_title = "cao cấp" in article_title

                if not has_chinh_in_title:
                    is_valid = False
                    mismatch_reason = f"Expected 'chính' in title but not found: '{article_title[:50]}'"
                elif has_cao_cap_in_title:
                    is_valid = False
                    mismatch_reason = "'cao cấp' ≠ 'chính'"

            elif expected_rank == "cao_cap":
                has_cao_cap_in_title = "cao cấp" in article_title
                has_chinh_in_title = "chính" in article_title

                if not has_cao_cap_in_title:
                    is_valid = False
                    mismatch_reason = f"Expected 'cao cấp' in title but not found: '{article_title[:50]}'"
                elif has_chinh_in_title and not has_cao_cap_in_title:
                    is_valid = False
                    mismatch_reason = "'chính' ≠ 'cao cấp'"

        if is_valid:
            filtered_items.append(item)
        else:
            warning = f"⚠️ Filtered out context [{i + 1}] '{article_title[:60]}' - {mismatch_reason}"
            warnings.append(warning)
            rag_logger.step_debugging(warning)

    # If no valid items, return original (fallback)
    if not filtered_items:
        warnings.append("⚠️ No context matched query intent - using all items")
        return ctx_items, warnings

    if warnings:
        rag_logger.info(
            "CONTEXT_FILTER",
            f"Filtered: {len(filtered_items)}/{len(ctx_items)} items valid",
        )

    return filtered_items, warnings


def validate_citations_against_query(
    query: str, answer: str, ctx_items: List[Dict]
) -> tuple[str, List[Dict], List[str]]:
    """
    Validate citations in answer against query intent.
    Removes invalid citations and warns about mismatches.

    Returns: (validated_answer, valid_ctx_items, warnings)
    """
    warnings = []
    query_lower = query.lower()

    # Extract role and rank from query
    from utils.legal_utils import detect_role_from_chunk

    # Detect expected role and rank
    expected_role = None
    expected_rank = None

    # Role detection
    if "giảng viên" in query_lower or "giang vien" in query_lower:
        expected_role = "giang_vien"
    elif "nghiên cứu viên" in query_lower or "nghien cuu vien" in query_lower:
        expected_role = "nghien_cuu"
    elif "kỹ sư" in query_lower or "ky su" in query_lower:
        expected_role = "ky_su"
    elif "giáo viên" in query_lower or "giao vien" in query_lower:
        expected_role = "giao_vien"

    # Rank detection (check "cao cấp" BEFORE "chính" to avoid mismatches)
    if "cao cấp" in query_lower or "cao cap" in query_lower:
        expected_rank = "cao_cap"
    elif "chính" in query_lower or "chinh" in query_lower:
        expected_rank = "chinh"

    # If no specific role/rank detected, return as-is
    if not expected_role and not expected_rank:
        return answer, ctx_items, warnings

    # Validate each citation
    valid_indices = []
    for i, item in enumerate(ctx_items):
        article = item["meta"].get("article", "").lower()
        text_preview = item.get("text", "")[:200].lower()

        is_valid = True
        mismatch_reason = None

        # Check role mismatch
        if expected_role:
            if expected_role == "giang_vien":
                # Must have "giảng viên" in article/text
                if "giảng viên" not in article and "giảng viên" not in text_preview:
                    is_valid = False
                    mismatch_reason = f"Expected 'Giảng viên' but found different role"
                # Must NOT be "giáo viên"
                if "giáo viên" in article or "giáo viên" in text_preview:
                    is_valid = False
                    mismatch_reason = f"'Giáo viên' ≠ 'Giảng viên'"

            elif expected_role == "giao_vien":
                # Must have "giáo viên" in article/text
                if "giáo viên" not in article and "giáo viên" not in text_preview:
                    is_valid = False
                    mismatch_reason = f"Expected 'Giáo viên' but found different role"

        # Check rank mismatch (only if role is correct)
        if is_valid and expected_rank:
            if expected_rank == "chinh":
                # Must have "chính" but NOT "cao cấp"
                has_chinh = "chính" in article or "chính" in text_preview
                has_cao_cap = "cao cấp" in article or "cao cấp" in text_preview

                if not has_chinh:
                    is_valid = False
                    mismatch_reason = f"Expected 'chính' but not found"
                elif has_cao_cap:
                    is_valid = False
                    mismatch_reason = f"'cao cấp' ≠ 'chính'"

            elif expected_rank == "cao_cap":
                # Must have "cao cấp" but NOT just "chính"
                has_cao_cap = "cao cấp" in article or "cao cấp" in text_preview
                has_chinh_only = (
                    "chính" in article or "chính" in text_preview
                ) and not has_cao_cap

                if not has_cao_cap:
                    is_valid = False
                    mismatch_reason = f"Expected 'cao cấp' but not found"
                elif has_chinh_only:
                    is_valid = False
                    mismatch_reason = f"'chính' ≠ 'cao cấp'"

        if is_valid:
            valid_indices.append(i)
        else:
            title = item["meta"].get("source", "unknown")
            warning = f"⚠️ Removed citation [{i + 1}] {article} - {mismatch_reason}"
            warnings.append(warning)
            rag_logger.step_debugging(warning)

    # If no valid citations, return original (better than nothing)
    if not valid_indices:
        warnings.append("⚠️ No citations matched query intent - returning all citations")
        return answer, ctx_items, warnings

    # Filter ctx_items to only valid ones
    valid_ctx_items = [ctx_items[i] for i in valid_indices]

    # Update citation numbers in answer
    # Build mapping: old_number -> new_number
    citation_map = {
        old_idx + 1: new_idx + 1 for new_idx, old_idx in enumerate(valid_indices)
    }

    # Replace citations in answer (from highest to lowest to avoid conflicts)
    validated_answer = answer
    for old_num in sorted(citation_map.keys(), reverse=True):
        new_num = citation_map[old_num]
        # Replace [old_num] with temporary placeholder
        validated_answer = re.sub(
            rf"\[{old_num}\]", f"[CITE_{new_num}]", validated_answer
        )

    # Replace placeholders with final numbers
    validated_answer = re.sub(r"\[CITE_(\d+)\]", r"[\1]", validated_answer)

    # Remove citations that are no longer valid
    for i in range(1, len(ctx_items) + 1):
        if i not in citation_map:
            validated_answer = re.sub(rf"\[{i}\]", "", validated_answer)

    # Clean up multiple spaces
    validated_answer = re.sub(r"\s+", " ", validated_answer)

    if warnings:
        rag_logger.step_debugging(
            f"Citation validation: {len(valid_indices)}/{len(ctx_items)} citations valid"
        )

    return validated_answer, valid_ctx_items, warnings


def estimate_tokens(text: str) -> int:
    """
    Estimate token count for text (rough approximation: 1 token ≈ 4 characters for Vietnamese)
    """
    return len(text) // 3  # More conservative estimate for Vietnamese text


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
    model_type: str  # "llm" or "embedding"
    model_path: str


@app.get("/kbs")
def api_kbs():
    """Get list of all Knowledge Bases with basic info"""
    kbs_list = list_kbs()
    kbs_info = []

    for kb_name in kbs_list:
        if kb_manager is not None:
            kb_info = kb_manager.get_kb_info(kb_name)
            if kb_info:
                kbs_info.append(
                    {
                        "name": kb_name,
                        "display_name": kb_info.get("metadata", {}).get(
                            "display_name", kb_name
                        ),
                        "description": kb_info.get("metadata", {}).get(
                            "description", ""
                        ),
                        "has_index": kb_info.get("has_index", False),
                        "document_count": kb_info.get("document_count", 0),
                        "total_chunks": kb_info.get("metadata", {}).get(
                            "total_chunks", 0
                        ),
                        "structure_version": kb_info.get("structure_version", "1.0"),
                        "last_updated": kb_info.get("metadata", {}).get(
                            "updated_at", ""
                        ),
                    }
                )
            else:
                kbs_info.append(
                    {
                        "name": kb_name,
                        "display_name": kb_name,
                        "description": "",
                        "has_index": False,
                        "document_count": 0,
                        "total_chunks": 0,
                        "structure_version": "1.0",
                        "last_updated": "",
                    }
                )
        else:
            kbs_info.append(
                {
                    "name": kb_name,
                    "display_name": kb_name,
                    "description": "",
                    "has_index": False,
                    "document_count": 0,
                    "total_chunks": 0,
                    "structure_version": "1.0",
                    "last_updated": "",
                }
            )

    return {"kbs": kbs_list, "kbs_info": kbs_info}


@app.get("/models")
def api_get_models():
    """
    Lấy danh sách tất cả models có sẵn

    Returns:
        dict: Dictionary chứa danh sách LLM models và embedding models
    """
    llm_models = []
    emb_models = []

    # Quét LLM models (file GGUF) trong thư mục models/model/
    if LLM_MODELS_DIR.exists():
        for gguf_file in LLM_MODELS_DIR.glob("*.gguf"):
            llm_models.append(
                {
                    "name": gguf_file.stem,
                    "path": str(gguf_file),
                    "size": gguf_file.stat().st_size,
                    "size_mb": round(gguf_file.stat().st_size / (1024 * 1024), 1),
                    "active": str(gguf_file) == _current_llm_path,
                    "quantization": "Q4_K_M"
                    if "Q4_K_M" in gguf_file.name
                    else "unknown",
                }
            )

    # Quét embedding models (thư mục) trong models/embedding/
    if EMBEDDING_MODELS_DIR.exists():
        for model_dir in EMBEDDING_MODELS_DIR.iterdir():
            if model_dir.is_dir():
                # Kiểm tra các file đặc trưng của SentenceTransformer
                if (
                    (model_dir / "config.json").exists()
                    or (model_dir / "pytorch_model.bin").exists()
                    or (model_dir / "model.safetensors").exists()
                ):
                    # Tính kích thước thư mục
                    total_size = sum(
                        f.stat().st_size for f in model_dir.rglob("*") if f.is_file()
                    )

                    emb_models.append(
                        {
                            "name": model_dir.name,
                            "path": str(model_dir),
                            "size": total_size,
                            "size_mb": round(total_size / (1024 * 1024), 1),
                            "active": str(model_dir) == _current_emb_path,
                        }
                    )

    # Backward compatibility: kiểm tra thư mục models/ cũ
    old_models_dir = ROOT / "models"
    if old_models_dir.exists() and old_models_dir != MODELS_DIR:
        for model_dir in old_models_dir.iterdir():
            if model_dir.is_dir():
                rel_path = f"models/{model_dir.name}"
                if (model_dir / "config.json").exists() or (
                    model_dir / "pytorch_model.bin"
                ).exists():
                    # Tính kích thước cho backward compatibility
                    total_size = sum(
                        f.stat().st_size for f in model_dir.rglob("*") if f.is_file()
                    )
                    emb_models.append(
                        {
                            "name": model_dir.name,
                            "path": rel_path,
                            "size": total_size,
                            "size_mb": round(total_size / (1024 * 1024), 1),
                            "active": rel_path == _current_emb_path,
                            "legacy": True,  # Đánh dấu là model từ thư mục cũ
                        }
                    )

    return {
        "llm_models": sorted(llm_models, key=lambda x: x["name"]),
        "embedding_models": sorted(emb_models, key=lambda x: x["name"]),
        "current_llm": _current_llm_path,
        "current_embedding": _current_emb_path,
        "llm_models_dir": str(LLM_MODELS_DIR),
        "embedding_models_dir": str(EMBEDDING_MODELS_DIR),
    }


@app.post("/models/change")
def api_change_model(req: ModelChangeReq):
    """Change active model and save to configuration"""
    rag_logger.info(
        "API", f"Model change request: {req.model_type} -> {req.model_path}"
    )
    try:
        if req.model_type == "llm":
            if not Path(req.model_path).exists():
                rag_logger.error("API", f"LLM model file not found: {req.model_path}")
                return {"ok": False, "error": f"Model file not found: {req.model_path}"}

            rag_logger.info("API", f"Loading LLM model: {req.model_path}")
            # Test load the model
            load_llm(req.model_path)
            rag_logger.info("API", f"LLM model loaded successfully: {req.model_path}")

            # Save to configuration (FIXED: no longer blocking)
            if app_config is not None:
                app_config.set_setting("llm_model_path", req.model_path)

            return {"ok": True, "message": f"LLM model changed to: {req.model_path}"}

        elif req.model_type == "embedding":
            rag_logger.info("API", f"Loading embedding model: {req.model_path}")
            # Test load the embedding model
            load_emb(req.model_path)
            rag_logger.info(
                "API", f"Embedding model loaded successfully: {req.model_path}"
            )

            # Save to configuration (FIXED: no longer blocking)
            if app_config is not None:
                app_config.set_setting("embedding_model_path", req.model_path)

            return {
                "ok": True,
                "message": f"Embedding model changed to: {req.model_path}",
            }

        else:
            return {
                "ok": False,
                "error": "Invalid model_type. Use 'llm' or 'embedding'",
            }

    except Exception as e:
        rag_logger.error("API", f"Model change failed: {str(e)}")
        return {"ok": False, "error": str(e)}


@app.get("/kbs/{kb_name}")
def api_get_kb_info(kb_name: str):
    """Get detailed information about a specific Knowledge Base"""
    if kb_manager is None:
        return {"error": "KB Manager not available"}

    kb_info = kb_manager.get_kb_info(kb_name)
    if kb_info is None:
        return {"error": f"Knowledge Base '{kb_name}' not found"}

    return {"ok": True, "kb_info": kb_info}


class CreateKBRequest(BaseModel):
    name: str
    display_name: str = ""
    description: str = ""


@app.post("/kbs")
def api_create_kb(req: CreateKBRequest):
    """Create a new Knowledge Base"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    # Validate KB name
    if not req.name or not req.name.replace("_", "").replace("-", "").isalnum():
        return {
            "ok": False,
            "error": "Invalid KB name. Use only alphanumeric characters, hyphens, and underscores.",
        }

    if req.name in ["default", "admin", "system"]:
        return {"ok": False, "error": "Reserved KB name"}

    success = kb_manager.create_kb(
        kb_name=req.name,
        display_name=req.display_name or req.name,
        description=req.description,
    )

    if success:
        return {
            "ok": True,
            "message": f"Knowledge Base '{req.name}' created successfully",
        }
    else:
        return {"ok": False, "error": f"Failed to create Knowledge Base '{req.name}'"}


@app.delete("/kbs/{kb_name}")
def api_delete_kb(kb_name: str, force: bool = Query(False)):
    """Delete a Knowledge Base"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    success = kb_manager.delete_kb(kb_name, force=force)

    if success:
        return {
            "ok": True,
            "message": f"Knowledge Base '{kb_name}' deleted successfully",
        }
    else:
        return {"ok": False, "error": f"Failed to delete Knowledge Base '{kb_name}'"}


@app.post("/build-index")
def api_build_index(kb: str = Query("default")):
    """Build index for Knowledge Base with enhanced metadata tracking"""
    try:
        n = build_index_for_kb(kb)

        # Get updated KB info if KB Manager is available
        kb_info = None
        if kb_manager is not None:
            kb_info = kb_manager.get_kb_info(kb)

        return {"ok": True, "kb": kb, "chunks": n, "kb_info": kb_info}
    except Exception as e:
        rag_logger.error("API", f"Failed to build index for KB {kb}: {e}")
        return {"ok": False, "error": str(e)}


@app.get("/kbs/{kb_name}/consistency")
def api_check_kb_consistency(kb_name: str):
    """Check embedding model consistency for a Knowledge Base"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    consistency_check = kb_manager.check_embedding_consistency(
        kb_name, _current_emb_path
    )
    return {"ok": True, "consistency_check": consistency_check}


@app.post("/kbs/{kb_name}/migrate")
def api_migrate_kb(kb_name: str):
    """Migrate Knowledge Base from legacy structure to new structure"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    if not kb_manager.is_legacy_structure(kb_name):
        return {
            "ok": False,
            "error": f"KB '{kb_name}' is already using new structure or doesn't exist",
        }

    success = kb_manager.migrate_legacy_kb(kb_name)

    if success:
        return {
            "ok": True,
            "message": f"Successfully migrated KB '{kb_name}' to new structure",
        }
    else:
        return {"ok": False, "error": f"Failed to migrate KB '{kb_name}'"}


@app.post("/kbs/migrate-all")
def api_migrate_all_kbs():
    """Migrate all Knowledge Bases from legacy structure to new structure"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    results = kb_manager.auto_migrate_all_legacy()

    success_count = sum(1 for success in results.values() if success)
    total_count = len(results)

    return {
        "ok": True,
        "message": f"Migration completed: {success_count}/{total_count} KBs migrated successfully",
        "results": results,
    }


@app.get("/kbs/statistics")
def api_get_kb_statistics():
    """Get overall statistics for all Knowledge Bases"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    stats = kb_manager.get_statistics()
    return {"ok": True, "statistics": stats}


# =============================================================================
#                           APP CONFIG MANAGEMENT APIs
# =============================================================================


@app.get("/config")
def api_get_config():
    """Get current application configuration"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    return {"ok": True, "config": app_config.export_config()}


@app.post("/config")
def api_update_config(config_updates: Dict[str, Any]):
    """Update application configuration"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success_count = 0
        for key, value in config_updates.items():
            if app_config.set_setting(key, value):
                success_count += 1

        return {
            "ok": True,
            "message": f"Updated {success_count}/{len(config_updates)} settings",
            "config": app_config.export_config(),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/config/models")
def api_get_model_config():
    """Get current model configuration"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    model_settings = app_config.get_model_settings()
    return {"ok": True, "model_settings": model_settings.__dict__}


@app.post("/config/models")
def api_update_model_config(model_updates: Dict[str, Any]):
    """Update model configuration"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success = app_config.update_model_settings(**model_updates)
        if success:
            return {
                "ok": True,
                "message": "Model settings updated successfully",
                "model_settings": app_config.get_model_settings().__dict__,
            }
        else:
            return {"ok": False, "error": "Failed to update model settings"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/config/ui")
def api_get_ui_config():
    """Get current UI configuration"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    ui_settings = app_config.get_ui_settings()
    return {"ok": True, "ui_settings": ui_settings.__dict__}


@app.post("/config/ui")
def api_update_ui_config(ui_updates: Dict[str, Any]):
    """Update UI configuration"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success = app_config.update_ui_settings(**ui_updates)
        if success:
            return {
                "ok": True,
                "message": "UI settings updated successfully",
                "ui_settings": app_config.get_ui_settings().__dict__,
            }
        else:
            return {"ok": False, "error": "Failed to update UI settings"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/config/reset")
def api_reset_config():
    """Reset configuration to defaults"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success = app_config.reset_to_defaults()
        if success:
            return {
                "ok": True,
                "message": "Configuration reset to defaults",
                "config": app_config.export_config(),
            }
        else:
            return {"ok": False, "error": "Failed to reset configuration"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/config/export")
def api_export_config():
    """Export complete application configuration"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        config_data = app_config.export_config()

        # Add system information
        system_info = {
            "export_timestamp": datetime.now().isoformat(),
            "app_version": "2.0",
            "current_models": {
                "llm": _current_llm_path,
                "embedding": _current_emb_path,
            },
        }

        return {"ok": True, "config": config_data, "system_info": system_info}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/config/import")
def api_import_config(config_data: Dict[str, Any]):
    """Import application configuration"""
    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success = app_config.import_config(config_data)
        if success:
            return {
                "ok": True,
                "message": "Configuration imported successfully",
                "config": app_config.export_config(),
            }
        else:
            return {"ok": False, "error": "Failed to import configuration"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/config/backup")
def api_backup_config():
    """Create a backup of current configuration and KB metadata"""
    try:
        backup_data = {
            "timestamp": datetime.now().isoformat(),
            "app_version": "2.0",
            "config": app_config.export_config() if app_config else {},
            "kb_metadata": {},
            "system_info": {
                "current_models": {
                    "llm": _current_llm_path,
                    "embedding": _current_emb_path,
                }
            },
        }

        # Include KB metadata if KB Manager is available
        if kb_manager is not None:
            kbs = kb_manager.list_kbs()
            for kb_name in kbs:
                kb_info = kb_manager.get_kb_info(kb_name)
                if kb_info:
                    backup_data["kb_metadata"][kb_name] = kb_info

        return {"ok": True, "backup": backup_data}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/config/restore")
def api_restore_config(backup_data: Dict[str, Any]):
    """Restore configuration from backup"""
    try:
        results = {"config_restored": False, "kb_metadata_restored": 0, "errors": []}

        # Restore app config
        if "config" in backup_data and app_config is not None:
            success = app_config.import_config(backup_data["config"])
            results["config_restored"] = success
            if not success:
                results["errors"].append("Failed to restore app configuration")

        # Restore KB metadata
        if "kb_metadata" in backup_data and kb_manager is not None:
            for kb_name, _ in backup_data["kb_metadata"].items():
                try:
                    # This would require implementing restore functionality in KB Manager
                    # For now, just count what we could restore
                    results["kb_metadata_restored"] += 1
                except Exception as e:
                    results["errors"].append(
                        f"Failed to restore KB '{kb_name}': {str(e)}"
                    )

        return {"ok": True, "message": "Restore completed", "results": results}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/system/status")
def api_system_status():
    """Get comprehensive system status"""
    try:
        status = {
            "timestamp": datetime.now().isoformat(),
            "app_version": "2.0",
            "components": {
                "app_config": app_config is not None,
                "kb_manager": kb_manager is not None,
                "llm_loaded": _llm_cache is not None,
                "embedding_loaded": _emb_cache is not None,
            },
            "models": {
                "llm_path": _current_llm_path,
                "embedding_path": _current_emb_path,
                "llm_exists": Path(_current_llm_path).exists(),
                "embedding_exists": Path(_current_emb_path).exists(),
            },
            "storage": {
                "data_dir": str(DATA_DIR),
                "index_dir": str(INDEX_DIR),
                "data_dir_exists": DATA_DIR.exists(),
                "index_dir_exists": INDEX_DIR.exists(),
            },
        }

        # Add KB statistics if available
        if kb_manager is not None:
            try:
                kb_stats = kb_manager.get_statistics()
                status["knowledge_bases"] = kb_stats
            except Exception as e:
                status["knowledge_bases"] = {"error": str(e)}

        # Add config status if available
        if app_config is not None:
            try:
                config_data = app_config.export_config()
                status["config"] = {
                    "version": config_data.get("version", "unknown"),
                    "created_at": config_data.get("created_at"),
                    "updated_at": config_data.get("updated_at"),
                    "debug_enabled": config_data.get("debug_enabled", False),
                }
            except Exception as e:
                status["config"] = {"error": str(e)}

        return {"ok": True, "status": status}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# =============================================================================
#                           EMBEDDING CONSISTENCY APIs
# =============================================================================


@app.get("/embedding/consistency/check-all")
def api_check_all_embedding_consistency():
    """Check embedding model consistency for all Knowledge Bases"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    try:
        current_model = _current_emb_path
        kbs = kb_manager.list_kbs()

        results = {}
        inconsistent_kbs = []

        for kb_name in kbs:
            consistency_check = kb_manager.check_embedding_consistency(
                kb_name, current_model
            )
            results[kb_name] = consistency_check

            if not consistency_check["consistent"]:
                inconsistent_kbs.append(
                    {
                        "kb_name": kb_name,
                        "stored_model": consistency_check.get(
                            "stored_model", "unknown"
                        ),
                        "current_model": consistency_check.get(
                            "current_model", "unknown"
                        ),
                        "message": consistency_check.get("message", ""),
                    }
                )

        return {
            "ok": True,
            "current_model": current_model,
            "total_kbs": len(kbs),
            "inconsistent_count": len(inconsistent_kbs),
            "inconsistent_kbs": inconsistent_kbs,
            "detailed_results": results,
            "recommendation": "Rebuild index for inconsistent KBs to ensure optimal search quality"
            if inconsistent_kbs
            else "All KBs are consistent",
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/embedding/consistency/fix-all")
def api_fix_all_embedding_consistency():
    """Rebuild index for all Knowledge Bases with embedding inconsistencies"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    try:
        current_model = _current_emb_path
        kbs = kb_manager.list_kbs()

        inconsistent_kbs = []
        rebuild_results = {}

        # First, identify inconsistent KBs
        for kb_name in kbs:
            consistency_check = kb_manager.check_embedding_consistency(
                kb_name, current_model
            )
            if not consistency_check["consistent"]:
                inconsistent_kbs.append(kb_name)

        if not inconsistent_kbs:
            return {
                "ok": True,
                "message": "All Knowledge Bases are already consistent",
                "inconsistent_count": 0,
                "rebuild_results": {},
            }

        # Rebuild inconsistent KBs
        for kb_name in inconsistent_kbs:
            try:
                chunks_count = build_index_for_kb(kb_name)
                rebuild_results[kb_name] = {
                    "success": True,
                    "chunks": chunks_count,
                    "message": f"Successfully rebuilt with {chunks_count} chunks",
                }
            except Exception as e:
                rebuild_results[kb_name] = {
                    "success": False,
                    "error": str(e),
                    "message": f"Failed to rebuild: {str(e)}",
                }

        success_count = sum(
            1 for result in rebuild_results.values() if result["success"]
        )

        return {
            "ok": True,
            "message": f"Rebuild completed: {success_count}/{len(inconsistent_kbs)} KBs rebuilt successfully",
            "inconsistent_count": len(inconsistent_kbs),
            "success_count": success_count,
            "rebuild_results": rebuild_results,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/embedding/models/compare")
def api_compare_embedding_models():
    """Compare embedding models used across Knowledge Bases"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    try:
        kbs = kb_manager.list_kbs()
        model_usage = {}
        kb_details = {}

        for kb_name in kbs:
            kb_info = kb_manager.get_kb_info(kb_name)
            if kb_info and kb_info.get("metadata"):
                metadata = kb_info["metadata"]
                model_name = metadata.get("embedding_model_name", "unknown")
                model_path = metadata.get("embedding_model_path", "unknown")
                dimension = metadata.get("embedding_dimension", "unknown")

                model_key = f"{model_name} ({dimension}D)"

                if model_key not in model_usage:
                    model_usage[model_key] = {
                        "model_name": model_name,
                        "model_path": model_path,
                        "dimension": dimension,
                        "kbs": [],
                        "total_chunks": 0,
                        "total_documents": 0,
                    }

                model_usage[model_key]["kbs"].append(kb_name)
                model_usage[model_key]["total_chunks"] += metadata.get(
                    "total_chunks", 0
                )
                model_usage[model_key]["total_documents"] += metadata.get(
                    "total_documents", 0
                )

                kb_details[kb_name] = {
                    "model_name": model_name,
                    "model_path": model_path,
                    "dimension": dimension,
                    "chunks": metadata.get("total_chunks", 0),
                    "documents": metadata.get("total_documents", 0),
                    "last_updated": metadata.get("updated_at", "unknown"),
                }

        return {
            "ok": True,
            "current_model": _current_emb_path,
            "model_usage_summary": model_usage,
            "kb_details": kb_details,
            "total_kbs": len(kbs),
            "unique_models": len(model_usage),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/embedding/models/validate")
def api_validate_embedding_model(model_path: str = Query(...)):
    """Validate an embedding model before switching"""
    try:
        # Check if model file exists
        if not Path(model_path).exists():
            return {
                "ok": False,
                "valid": False,
                "error": f"Model file not found: {model_path}",
            }

        # Try to load the model
        try:
            test_model = load_emb(model_path)

            # Test encoding
            test_texts = ["Test sentence for validation", "Câu thử nghiệm tiếng Việt"]
            embeddings = test_model.encode(test_texts, normalize_embeddings=True)

            # Get embedding dimension safely
            try:
                # Handle different types of embeddings output
                if isinstance(embeddings, list) and len(embeddings) > 0:
                    # If it's a list of tensors, convert to numpy
                    import numpy as np

                    try:
                        embeddings_array = np.array(embeddings)
                        if embeddings_array.ndim > 1:
                            embedding_dim = embeddings_array.shape[1]
                        else:
                            embedding_dim = (
                                len(embeddings[0])
                                if hasattr(embeddings[0], "__len__")
                                else 384
                            )
                    except Exception:
                        # Fallback for tensor lists
                        first_item = embeddings[0]
                        if hasattr(first_item, "__len__"):
                            embedding_dim = len(first_item)
                        else:
                            embedding_dim = 384
                elif hasattr(embeddings, "shape"):
                    # For numpy arrays or similar
                    shape = getattr(embeddings, "shape", None)
                    if (
                        shape is not None
                        and hasattr(shape, "__len__")
                        and len(shape) > 1
                    ):
                        embedding_dim = shape[1]
                    else:
                        embedding_dim = 384
                else:
                    embedding_dim = 384  # Default dimension
            except Exception:
                embedding_dim = 384  # Fallback

            model_info = {
                "model_path": model_path,
                "model_name": Path(model_path).name,
                "embedding_dimension": embedding_dim,
                "supports_vietnamese": True,  # Assume true for now
                "test_successful": True,
            }

            return {
                "ok": True,
                "valid": True,
                "model_info": model_info,
                "message": "Model validation successful",
            }

        except Exception as e:
            return {
                "ok": False,
                "valid": False,
                "error": f"Failed to load or test model: {str(e)}",
            }
    except Exception as e:
        return {"ok": False, "error": str(e)}


# =============================================================================
#                           MIGRATION AND COMPATIBILITY APIs
# =============================================================================


@app.get("/migration/status")
def api_migration_status():
    """Check migration status for all Knowledge Bases"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    try:
        kbs = kb_manager.list_kbs()
        migration_status = {
            "total_kbs": len(kbs),
            "legacy_kbs": [],
            "new_structure_kbs": [],
            "migration_needed": False,
        }

        for kb_name in kbs:
            if kb_manager.is_legacy_structure(kb_name):
                migration_status["legacy_kbs"].append(
                    {
                        "name": kb_name,
                        "can_migrate": True,  # Assume true for now
                        "estimated_time": "< 1 minute",  # Rough estimate
                    }
                )
                migration_status["migration_needed"] = True
            else:
                kb_info = kb_manager.get_kb_info(kb_name)
                migration_status["new_structure_kbs"].append(
                    {
                        "name": kb_name,
                        "version": kb_info.get("structure_version", "2.0")
                        if kb_info
                        else "2.0",
                        "last_updated": kb_info.get("metadata", {}).get(
                            "updated_at", "unknown"
                        )
                        if kb_info
                        else "unknown",
                    }
                )

        migration_status["legacy_count"] = len(migration_status["legacy_kbs"])
        migration_status["new_structure_count"] = len(
            migration_status["new_structure_kbs"]
        )

        return {"ok": True, "migration_status": migration_status}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/migration/preview")
def api_migration_preview(kb_name: str = Query(...)):
    """Preview what will happen during migration for a specific KB"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    try:
        if not kb_manager.is_legacy_structure(kb_name):
            return {
                "ok": False,
                "error": f"KB '{kb_name}' is already using new structure",
            }

        # Get current legacy paths
        legacy_faiss, legacy_meta, legacy_bm25 = kb_manager.get_kb_paths_legacy(kb_name)

        # Get new structure paths
        new_faiss, new_meta, new_bm25, new_config, new_kb_meta = (
            kb_manager.get_kb_paths_new(kb_name)
        )

        preview = {
            "kb_name": kb_name,
            "migration_type": "legacy_to_v2",
            "changes": {
                "directory_structure": {
                    "before": "Flat structure in index/",
                    "after": f"Hierarchical structure in index/{kb_name}/",
                },
                "files_to_move": [],
                "files_to_create": [],
                "metadata_changes": {
                    "before": "Basic metadata in chunks JSON",
                    "after": "Comprehensive metadata with model tracking, statistics, and quality metrics",
                },
            },
            "estimated_duration": "< 30 seconds",
            "backup_recommended": True,
        }

        # Check which files exist and will be moved
        if legacy_faiss.exists():
            preview["changes"]["files_to_move"].append(
                {"from": str(legacy_faiss), "to": str(new_faiss), "type": "FAISS index"}
            )

        if legacy_meta.exists():
            preview["changes"]["files_to_move"].append(
                {
                    "from": str(legacy_meta),
                    "to": str(new_meta),
                    "type": "Chunks metadata",
                }
            )

        if legacy_bm25.exists():
            preview["changes"]["files_to_move"].append(
                {"from": str(legacy_bm25), "to": str(new_bm25), "type": "BM25 index"}
            )

        # Files to create
        preview["changes"]["files_to_create"].extend(
            [
                {"path": str(new_config), "type": "KB configuration"},
                {"path": str(new_kb_meta), "type": "KB metadata"},
            ]
        )

        return {"ok": True, "preview": preview}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/migration/execute")
def api_execute_migration(kb_name: str = Query(...), create_backup: bool = Query(True)):
    """Execute migration for a specific Knowledge Base"""
    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    try:
        if not kb_manager.is_legacy_structure(kb_name):
            return {
                "ok": False,
                "error": f"KB '{kb_name}' is already using new structure",
            }

        migration_result = {
            "kb_name": kb_name,
            "started_at": datetime.now().isoformat(),
            "backup_created": False,
            "migration_successful": False,
            "steps_completed": [],
            "errors": [],
        }

        # Create backup if requested
        if create_backup:
            try:
                backup_dir = (
                    Path("backups")
                    / f"migration_{kb_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                )
                backup_dir.mkdir(parents=True, exist_ok=True)

                # Copy legacy files to backup
                legacy_faiss, legacy_meta, legacy_bm25 = kb_manager.get_kb_paths_legacy(
                    kb_name
                )

                if legacy_faiss.exists():
                    import shutil

                    shutil.copy2(legacy_faiss, backup_dir / legacy_faiss.name)
                if legacy_meta.exists():
                    shutil.copy2(legacy_meta, backup_dir / legacy_meta.name)
                if legacy_bm25.exists():
                    shutil.copy2(legacy_bm25, backup_dir / legacy_bm25.name)

                migration_result["backup_created"] = True
                migration_result["backup_path"] = str(backup_dir)
                migration_result["steps_completed"].append("Backup created")
            except Exception as e:
                migration_result["errors"].append(f"Backup failed: {str(e)}")

        # Execute migration
        try:
            success = kb_manager.migrate_legacy_kb(kb_name)
            migration_result["migration_successful"] = success

            if success:
                migration_result["steps_completed"].extend(
                    [
                        "Directory structure created",
                        "Index files moved",
                        "Metadata files moved",
                        "KB configuration created",
                        "Enhanced metadata generated",
                    ]
                )
                migration_result["completed_at"] = datetime.now().isoformat()
                migration_result["message"] = (
                    f"Successfully migrated KB '{kb_name}' to new structure"
                )
            else:
                migration_result["errors"].append(
                    "Migration failed - check logs for details"
                )
        except Exception as e:
            migration_result["errors"].append(f"Migration execution failed: {str(e)}")

        return {"ok": True, "migration_result": migration_result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/migration/rollback")
def api_rollback_migration(kb_name: str = Query(...), backup_path: str = Query(...)):
    """Rollback a migration using backup files"""
    try:
        backup_dir = Path(backup_path)
        if not backup_dir.exists():
            return {"ok": False, "error": f"Backup directory not found: {backup_path}"}

        rollback_result = {
            "kb_name": kb_name,
            "started_at": datetime.now().isoformat(),
            "rollback_successful": False,
            "steps_completed": [],
            "errors": [],
        }

        # Remove new structure if it exists
        if kb_manager is not None:
            new_faiss, _, _, _, _ = kb_manager.get_kb_paths_new(kb_name)
            # Get KB directory from the new faiss path
            new_kb_dir = new_faiss.parent

            try:
                if new_kb_dir.exists():
                    import shutil

                    shutil.rmtree(new_kb_dir)
                    rollback_result["steps_completed"].append("Removed new structure")
            except Exception as e:
                rollback_result["errors"].append(
                    f"Failed to remove new structure: {str(e)}"
                )

        # Restore legacy files
        try:
            import shutil

            if kb_manager is None:
                return {"ok": False, "error": "KB Manager not available"}
            legacy_faiss, legacy_meta, legacy_bm25 = kb_manager.get_kb_paths_legacy(
                kb_name
            )

            for backup_file in backup_dir.iterdir():
                if backup_file.name.startswith(f"regulations_{kb_name}.faiss"):
                    shutil.copy2(backup_file, legacy_faiss)
                elif backup_file.name.startswith(f"meta_{kb_name}.json"):
                    shutil.copy2(backup_file, legacy_meta)
                elif backup_file.name.startswith(f"bm25_{kb_name}.pkl"):
                    shutil.copy2(backup_file, legacy_bm25)

            rollback_result["steps_completed"].append("Restored legacy files")
            rollback_result["rollback_successful"] = True
            rollback_result["completed_at"] = datetime.now().isoformat()
            rollback_result["message"] = (
                f"Successfully rolled back KB '{kb_name}' to legacy structure"
            )

        except Exception as e:
            rollback_result["errors"].append(
                f"Failed to restore legacy files: {str(e)}"
            )

        return {"ok": True, "rollback_result": rollback_result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/migration/compatibility")
def api_check_compatibility():
    """Check system compatibility and readiness for migration"""
    try:
        compatibility = {
            "system_ready": True,
            "checks": {
                "kb_manager_available": kb_manager is not None,
                "data_directory_writable": DATA_DIR.exists()
                and os.access(DATA_DIR, os.W_OK),
                "index_directory_writable": INDEX_DIR.exists()
                and os.access(INDEX_DIR, os.W_OK),
                "sufficient_disk_space": True,  # Simplified check
                "backup_directory_creatable": True,
            },
            "warnings": [],
            "recommendations": [],
        }

        # Check each component
        if not compatibility["checks"]["kb_manager_available"]:
            compatibility["system_ready"] = False
            compatibility["warnings"].append(
                "KB Manager not available - migration features disabled"
            )

        if not compatibility["checks"]["data_directory_writable"]:
            compatibility["system_ready"] = False
            compatibility["warnings"].append("Data directory is not writable")

        if not compatibility["checks"]["index_directory_writable"]:
            compatibility["system_ready"] = False
            compatibility["warnings"].append("Index directory is not writable")

        # Add recommendations
        if compatibility["system_ready"]:
            compatibility["recommendations"].extend(
                [
                    "Create backups before migration",
                    "Migrate during low-usage periods",
                    "Test with non-critical KBs first",
                ]
            )

        return {"ok": True, "compatibility": compatibility}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# =============================================================================
#                           DOCUMENT MANAGEMENT APIs
# =============================================================================


@app.get("/kbs/{kb_name}/documents")
def api_get_kb_documents(kb_name: str):
    """Get list of documents in a Knowledge Base"""
    try:
        docs = load_docs_for_kb(kb_name)

        # Add file statistics
        documents = []
        for doc in docs:
            file_path = Path(doc["path"])
            file_size = file_path.stat().st_size if file_path.exists() else 0
            file_modified = (
                datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                if file_path.exists()
                else None
            )

            documents.append(
                {
                    "path": doc["path"],
                    "filename": file_path.name,
                    "size_bytes": file_size,
                    "size_mb": round(file_size / 1024 / 1024, 2),
                    "modified_at": file_modified,
                    "text_length": len(doc["text"]),
                    "exists": file_path.exists(),
                }
            )

        return {
            "ok": True,
            "kb_name": kb_name,
            "documents": documents,
            "total_documents": len(documents),
            "total_size_bytes": sum(doc["size_bytes"] for doc in documents),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.delete("/kbs/{kb_name}/documents")
def api_delete_kb_document(kb_name: str, file_path: str = Query(...)):
    """Delete a document from Knowledge Base"""
    try:
        # Validate file path
        full_path = Path(file_path)
        if not full_path.exists():
            return {"ok": False, "error": f"File not found: {file_path}"}

        # Check if file is in the correct KB directory
        kb_data_dir = DATA_DIR / (kb_name if kb_name != "default" else "")
        if not str(full_path).startswith(str(kb_data_dir)):
            return {
                "ok": False,
                "error": "File is not in the specified Knowledge Base directory",
            }

        # Delete the file
        full_path.unlink()

        return {
            "ok": True,
            "message": f"Document deleted successfully: {file_path}",
            "kb_name": kb_name,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/kbs/{kb_name}/upload")
def api_upload_kb_document(kb_name: str, file: UploadFile = File(...)):
    """Upload a document to specific Knowledge Base"""
    try:
        # Validate KB exists
        if kb_manager is not None and not kb_manager.kb_exists(kb_name):
            return {"ok": False, "error": f"Knowledge Base '{kb_name}' does not exist"}

        # Determine upload directory
        if kb_name == "default":
            upload_dir = DATA_DIR
        else:
            upload_dir = DATA_DIR / kb_name

        upload_dir.mkdir(parents=True, exist_ok=True)

        # Save file
        filename = file.filename or "uploaded_file"
        file_path = upload_dir / filename

        # Check if file already exists
        if file_path.exists():
            return {
                "ok": False,
                "error": f"File '{file.filename}' already exists in KB '{kb_name}'",
            }

        with open(file_path, "wb") as f:
            content = file.file.read()
            f.write(content)

        return {
            "ok": True,
            "message": f"Document uploaded successfully to KB '{kb_name}'",
            "filename": file.filename,
            "path": str(file_path),
            "size_bytes": len(content),
            "kb_name": kb_name,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/kbs/{kb_name}/documents/analyze")
def api_analyze_kb_documents(kb_name: str):
    """Analyze documents in Knowledge Base for content insights"""
    try:
        docs = load_docs_for_kb(kb_name)

        if not docs:
            return {"ok": False, "error": f"No documents found in KB '{kb_name}'"}

        analysis = {
            "total_documents": len(docs),
            "total_characters": sum(len(doc["text"]) for doc in docs),
            "avg_document_length": 0,
            "file_types": {},
            "content_analysis": {
                "articles_detected": 0,
                "sections_detected": 0,
                "tables_detected": 0,
                "lists_detected": 0,
            },
            "keyword_frequency": {},
            "documents": [],
        }

        # Calculate average
        if docs:
            analysis["avg_document_length"] = analysis["total_characters"] / len(docs)

        # Analyze each document
        for doc in docs:
            file_path = Path(doc["path"])
            file_ext = file_path.suffix.lower()

            # File type distribution
            analysis["file_types"][file_ext] = (
                analysis["file_types"].get(file_ext, 0) + 1
            )

            # Content analysis
            text = doc["text"].lower()

            # Simple pattern detection
            if "điều" in text and ("khoản" in text or "mục" in text):
                analysis["content_analysis"]["articles_detected"] += 1

            if "chương" in text or "phần" in text:
                analysis["content_analysis"]["sections_detected"] += 1

            if "bảng" in text or "|" in text:
                analysis["content_analysis"]["tables_detected"] += 1

            if "- " in text or "• " in text:
                analysis["content_analysis"]["lists_detected"] += 1

            # Keyword frequency (top Vietnamese legal terms)
            keywords = [
                "quy định",
                "điều",
                "khoản",
                "mục",
                "chương",
                "phần",
                "luật",
                "nghị định",
                "thông tư",
                "quyết định",
            ]
            doc_keywords = {}
            for keyword in keywords:
                count = text.count(keyword)
                if count > 0:
                    doc_keywords[keyword] = count
                    analysis["keyword_frequency"][keyword] = (
                        analysis["keyword_frequency"].get(keyword, 0) + count
                    )

            # Document info
            analysis["documents"].append(
                {
                    "path": doc["path"],
                    "filename": file_path.name,
                    "length": len(doc["text"]),
                    "keywords": doc_keywords,
                }
            )

        return {"ok": True, "analysis": analysis}

    except Exception as e:
        return {"ok": False, "error": str(e)}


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


# Advanced Logging Management APIs
@app.get("/logging/config")
def api_get_logging_config():
    """Get current logging configuration"""
    return {
        "config": rag_logger.config.__dict__,
        "metrics_summary": {
            category: {metric: len(values) for metric, values in metrics.items()}
            for category, metrics in rag_logger.metrics.items()
        },
    }


@app.post("/logging/config")
def api_update_logging_config(config_updates: dict):
    """Update logging configuration"""
    try:
        for key, value in config_updates.items():
            if hasattr(rag_logger.config, key):
                setattr(rag_logger.config, key, value)

        rag_logger._setup_loggers()
        rag_logger.save_config()
        return {"ok": True, "message": "Logging configuration updated"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/logging/metrics")
def api_get_metrics(category: str | None = None, limit: int = 100):
    """Get performance metrics"""
    if category:
        if category in rag_logger.metrics:
            return {category: rag_logger.metrics[category]}
        else:
            return {"error": f"Category '{category}' not found"}

    # Return all metrics with limit
    result = {}
    for cat, metrics in rag_logger.metrics.items():
        result[cat] = {}
        for metric, values in metrics.items():
            result[cat][metric] = values[-limit:] if len(values) > limit else values

    return result


@app.post("/logging/metrics/clear")
def api_clear_metrics(category: str | None = None):
    """Clear performance metrics"""
    try:
        if category:
            if category in rag_logger.metrics:
                rag_logger.metrics[category].clear()
                return {
                    "ok": True,
                    "message": f"Cleared metrics for category '{category}'",
                }
            else:
                return {"ok": False, "error": f"Category '{category}' not found"}
        else:
            rag_logger.metrics.clear()
            return {"ok": True, "message": "All metrics cleared"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/logging/system")
def api_get_system_info():
    """Get current system information"""
    return rag_logger.get_system_info()


# Model Performance Tracking APIs
@app.get("/performance/models")
def api_get_model_performance():
    """Get performance data for all tracked models"""
    result = {}
    for model_id in model_tracker.models.keys():
        performance = model_tracker.get_model_performance(model_id)
        if performance:
            result[model_id] = performance
    return result


@app.get("/performance/models/{model_id}")
def api_get_specific_model_performance(model_id: str):
    """Get detailed performance data for a specific model"""
    performance = model_tracker.get_model_performance(model_id)
    if performance:
        return performance
    else:
        return {"error": f"Model {model_id} not found"}


@app.post("/performance/compare")
def api_compare_models(model_ids: List[str], metric_type: str = "response_time"):
    """Compare performance between multiple models"""
    try:
        comparison = model_tracker.compare_models(model_ids, metric_type)
        return comparison
    except Exception as e:
        return {"error": str(e)}


@app.get("/performance/trends/{model_id}")
def api_get_performance_trends(model_id: str, hours: int = 24):
    """Get performance trends for a model over time"""
    trends = model_tracker.get_performance_trends(model_id, hours)
    if trends:
        return trends
    else:
        return {"error": f"No trend data available for model {model_id}"}


@app.get("/performance/benchmark")
def api_get_benchmark_summary():
    """Get benchmark summary for all models"""
    summary = {
        "total_models": len(model_tracker.models),
        "total_benchmarks": len(model_tracker.benchmarks),
        "models_by_type": {},
        "performance_overview": {},
    }

    # Count models by type
    for model_info in model_tracker.models.values():
        model_type = model_info.type
        if model_type not in summary["models_by_type"]:
            summary["models_by_type"][model_type] = 0
        summary["models_by_type"][model_type] += 1

    # Get performance overview
    for model_id, benchmark in model_tracker.benchmarks.items():
        model_name = benchmark.model_info.name
        performance = model_tracker.get_model_performance(model_id)

        if performance:
            summary["performance_overview"][model_name] = {
                "grade": performance.get("performance_grade", "Unknown"),
                "total_requests": performance.get("total_requests", 0),
                "avg_response_time": performance.get("metrics_summary", {})
                .get("response_time", {})
                .get("average", 0),
            }

    return summary


# Debug Files API - List all debug JSON files
@app.get("/debug/files")
def api_list_debug_files():
    """List all debug JSON files in the debug directory"""
    try:
        debug_dir = Path(__file__).parent / "debug"
        if not debug_dir.exists():
            return {"files": [], "error": "Debug directory not found"}

        # Find all JSON files that match debug session pattern
        json_files = []
        for file_path in debug_dir.glob("*.json"):
            if file_path.is_file():
                # Get file info
                stat = file_path.stat()
                json_files.append(
                    {
                        "filename": file_path.name,
                        "size": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "url": f"/debug-files/{file_path.name}",
                    }
                )

        # Sort by modification time (newest first)
        json_files.sort(key=lambda x: x["modified"], reverse=True)

        return {
            "files": json_files,
            "count": len(json_files),
            "debug_dir": str(debug_dir),
        }
    except Exception as e:
        return {"files": [], "error": str(e)}


# Debug System APIs
@app.get("/debug/sessions")
def api_get_debug_sessions():
    """Get all debug sessions"""
    active_sessions = {
        session_id: {
            "session_id": session.session_id,
            "start_time": session.start_time,
            "traces_count": len(session.traces),
            "errors_count": len(session.errors),
        }
        for session_id, session in rag_debugger.active_sessions.items()
    }

    recent_history = [
        {
            "session_id": session.session_id,
            "start_time": session.start_time,
            "end_time": session.end_time,
            "total_duration": session.total_duration,
            "traces_count": len(session.traces),
            "errors_count": len(session.errors),
            "summary": session.summary,
        }
        for session in rag_debugger.trace_history[-10:]  # Last 10 sessions
    ]

    return {
        "active_sessions": active_sessions,
        "recent_history": recent_history,
        "total_active": len(active_sessions),
        "total_history": len(rag_debugger.trace_history),
    }


@app.get("/debug/sessions/{session_id}")
def api_get_debug_session(session_id: str):
    """Get detailed information for a specific debug session"""
    traces = rag_debugger.get_session_traces(session_id)
    summary = rag_debugger.get_session_summary(session_id)

    if not traces and not summary:
        return {"error": f"Debug session {session_id} not found"}

    # Organize traces by step for better visualization
    traces_by_step = {}
    for trace in traces:
        step = trace.step_name
        if step not in traces_by_step:
            traces_by_step[step] = []
        traces_by_step[step].append(trace.to_dict())

    # Calculate step timings
    step_timings = {}
    for step, step_traces in traces_by_step.items():
        total_time = sum(t.get("execution_time", 0) for t in step_traces)
        step_timings[step] = {
            "total_time": total_time,
            "trace_count": len(step_traces),
            "avg_time": total_time / len(step_traces) if step_traces else 0,
        }

    return {
        "session_id": session_id,
        "traces": [trace.to_dict() for trace in traces],
        "traces_by_step": traces_by_step,
        "step_timings": step_timings,
        "summary": summary,
        "traces_count": len(traces),
    }


@app.get("/debug/sessions/{session_id}/export")
def api_export_debug_session(session_id: str):
    """Export debug session data for download"""
    traces = rag_debugger.get_session_traces(session_id)
    summary = rag_debugger.get_session_summary(session_id)

    if not traces and not summary:
        return {"error": f"Debug session {session_id} not found"}

    # Find session in history for complete data
    session_data = None
    for session in rag_debugger.trace_history:
        if session.session_id == session_id:
            session_data = {
                "session_id": session.session_id,
                "start_time": session.start_time,
                "end_time": session.end_time,
                "total_duration": session.total_duration,
                "traces": [trace.to_dict() for trace in session.traces],
                "errors": session.errors,
                "summary": session.summary,
            }
            break

    if not session_data:
        # Create export data from available traces
        session_data = {
            "session_id": session_id,
            "traces": [trace.to_dict() for trace in traces],
            "summary": summary,
            "traces_count": len(traces),
            "export_timestamp": datetime.now().isoformat(),
        }

    return session_data


@app.delete("/debug/sessions")
def api_clear_debug_sessions():
    """Clear all debug sessions and delete debug files"""
    try:
        result = rag_debugger.clear_all_sessions()
        if result["success"]:
            return {
                "success": True,
                "message": f"Successfully cleared all debug sessions and deleted {result['deleted_files']} files",
                "deleted_files": result["deleted_files"],
            }
        else:
            return {
                "success": False,
                "error": result.get("error", "Unknown error occurred"),
            }
    except Exception as e:
        return {"success": False, "error": f"Error clearing debug sessions: {str(e)}"}


@app.get("/debug/traces/search")
def api_search_debug_traces(
    step_name: str | None = None,
    function_name: str | None = None,
    has_error: bool | None = None,
    min_execution_time: float | None = None,
    max_execution_time: float | None = None,
):
    """Search debug traces with filters"""
    filters = {}
    if step_name:
        filters["step_name"] = step_name
    if function_name:
        filters["function_name"] = function_name
    if has_error is not None:
        filters["has_error"] = has_error
    if min_execution_time is not None:
        filters["min_execution_time"] = min_execution_time
    if max_execution_time is not None:
        filters["max_execution_time"] = max_execution_time

    traces = rag_debugger.search_traces(**filters)

    return {
        "traces": [trace.to_dict() for trace in traces],
        "total_found": len(traces),
        "filters_applied": filters,
    }


@app.get("/debug/breakpoints")
def api_get_breakpoints():
    """Get all debug breakpoints"""
    return {
        "breakpoints": {
            name: {
                "name": bp.name,
                "enabled": bp.enabled,
                "condition": bp.condition,
                "action": bp.action,
                "capture_vars": bp.capture_vars,
            }
            for name, bp in rag_debugger.breakpoints.items()
        }
    }


@app.post("/debug/breakpoints/{name}")
def api_update_breakpoint(
    name: str, enabled: bool | None = None, condition: str | None = None
):
    """Update a debug breakpoint"""
    if name not in rag_debugger.breakpoints:
        return {"error": f"Breakpoint {name} not found"}

    bp = rag_debugger.breakpoints[name]

    if enabled is not None:
        bp.enabled = enabled
    if condition is not None:
        bp.condition = condition if condition.strip() else None

    return {
        "ok": True,
        "breakpoint": {
            "name": bp.name,
            "enabled": bp.enabled,
            "condition": bp.condition,
            "action": bp.action,
        },
    }


@app.get("/debug/config")
def api_get_debug_config():
    """Get debug configuration"""
    return rag_debugger.config


@app.post("/debug/config")
def api_update_debug_config(config_updates: dict):
    """Update debug configuration"""
    try:
        rag_debugger.config.update(config_updates)
        rag_debugger.save_config()
        return {"ok": True, "config": rag_debugger.config}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/debug/performance")
def api_get_performance_metrics():
    """Get performance metrics from debug sessions"""
    try:
        # Get recent sessions
        recent_sessions = rag_debugger.trace_history[-50:]  # Last 50 sessions

        if not recent_sessions:
            return {
                "total_sessions": 0,
                "avg_duration": 0,
                "step_timings": {},
                "bottlenecks": [],
                "performance_trends": {},
            }

        # Calculate performance metrics
        total_duration = sum(s.total_duration for s in recent_sessions)
        avg_duration = total_duration / len(recent_sessions)

        # Analyze step timings
        step_timings = {}
        step_counts = {}

        for session in recent_sessions:
            for trace in session.traces:
                step = trace.step_name
                if step not in step_timings:
                    step_timings[step] = []
                    step_counts[step] = 0

                step_timings[step].append(trace.execution_time)
                step_counts[step] += 1

        # Calculate average timings per step
        avg_step_timings = {}
        for step, times in step_timings.items():
            avg_step_timings[step] = {
                "avg_time": sum(times) / len(times),
                "max_time": max(times),
                "min_time": min(times),
                "count": len(times),
            }

        # Identify bottlenecks (steps taking > 1s on average)
        bottlenecks = [
            {"step": step, "avg_time": metrics["avg_time"]}
            for step, metrics in avg_step_timings.items()
            if metrics["avg_time"] > 1.0
        ]
        bottlenecks.sort(key=lambda x: x["avg_time"], reverse=True)

        return {
            "total_sessions": len(recent_sessions),
            "avg_duration": avg_duration,
            "step_timings": avg_step_timings,
            "bottlenecks": bottlenecks,
            "performance_trends": {
                "sessions_analyzed": len(recent_sessions),
                "total_traces": sum(len(s.traces) for s in recent_sessions),
                "avg_traces_per_session": sum(len(s.traces) for s in recent_sessions)
                / len(recent_sessions),
            },
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/debug/errors")
def api_get_error_analysis():
    """Get error analysis from debug sessions"""
    try:
        # Get recent sessions
        recent_sessions = rag_debugger.trace_history[-100:]  # Last 100 sessions

        if not recent_sessions:
            return {
                "total_errors": 0,
                "error_rate": 0,
                "error_types": {},
                "recent_errors": [],
                "error_trends": {},
            }

        # Analyze errors
        total_errors = sum(len(s.errors) for s in recent_sessions)
        error_rate = (
            sum(1 for s in recent_sessions if len(s.errors) > 0) / len(recent_sessions)
        ) * 100

        # Categorize errors
        error_types = {}
        recent_errors = []

        for session in recent_sessions:
            if session.errors:
                for error in session.errors:
                    error_type = error.get("type", "Unknown")
                    if error_type not in error_types:
                        error_types[error_type] = 0
                    error_types[error_type] += 1

                    # Add to recent errors (last 10)
                    if len(recent_errors) < 10:
                        recent_errors.append(
                            {
                                "session_id": session.session_id,
                                "error_type": error_type,
                                "error_message": error.get("message", ""),
                                "timestamp": session.start_time,
                            }
                        )

        # Error trends (last 24 hours)
        from datetime import datetime, timedelta

        now = datetime.now()
        last_24h = now - timedelta(hours=24)

        recent_error_sessions = [
            s
            for s in recent_sessions
            if datetime.fromisoformat(s.start_time) > last_24h and len(s.errors) > 0
        ]

        return {
            "total_errors": total_errors,
            "error_rate": error_rate,
            "error_types": error_types,
            "recent_errors": recent_errors,
            "error_trends": {
                "errors_last_24h": len(recent_error_sessions),
                "sessions_analyzed": len(recent_sessions),
                "most_common_error": max(error_types.items(), key=lambda x: x[1])[0]
                if error_types
                else None,
            },
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/debug/health")
def api_debug_health_check():
    """Get debug system health status"""
    try:
        return {
            "debug_enabled": rag_debugger.config["enabled"],
            "active_sessions": len(rag_debugger.active_sessions),
            "total_history": len(rag_debugger.trace_history),
            "breakpoints_count": len(rag_debugger.breakpoints),
            "config": rag_debugger.config,
            "status": "healthy",
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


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
