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
import logging
import os
import pickle
import re
import threading
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import List

import faiss
import numpy as np
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, File, Query, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from llama_cpp import Llama
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

from model_performance_tracker import ModelInfo, model_tracker
from rag_debugger import rag_debugger
# Import advanced logging, performance tracking, and debugging systems
from rag_logger import rag_logger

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
DATA_DIR = ROOT / "data"                    # Thư mục chứa dữ liệu documents
INDEX_DIR = ROOT / "index"                  # Thư mục chứa FAISS index và BM25
STATIC_DIR = ROOT / "static"                # Thư mục chứa giao diện web
MODELS_DIR = ROOT / "models"                # Thư mục gốc chứa models

# ---------- Cấu hình đường dẫn Models ----------
# Thư mục chứa LLM models (GGUF format)
LLM_MODELS_DIR = MODELS_DIR / "model"
# Thư mục chứa Embedding models (SentenceTransformer format)
EMBEDDING_MODELS_DIR = MODELS_DIR / "embedding"

# Tạo thư mục models nếu chưa tồn tại
LLM_MODELS_DIR.mkdir(parents=True, exist_ok=True)
EMBEDDING_MODELS_DIR.mkdir(parents=True, exist_ok=True)

# ---------- Cấu hình Models mặc định ----------
# Đường dẫn LLM model mặc định
GGUF_PATH = os.environ.get("GGUF_PATH", str(LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf"))
# Hỗ trợ nhiều embedding models - sử dụng thư mục mới
EMB_MODEL_NAME = os.environ.get("EMB_MODEL", str(EMBEDDING_MODELS_DIR / "emb_e5_small"))
RERANKER_PATH = os.environ.get("RERANKER_PATH", str(MODELS_DIR / "bge-reranker-v2-m3"))
# ---------- Cấu hình LLM ----------
CTX_LEN = int(os.environ.get("CTX_LEN", "8192"))           # Độ dài context tối đa cho LLM
N_GPU_LAYERS = int(os.environ.get("N_GPU_LAYERS", "0"))    # Số layers chạy trên GPU (0 = CPU only)
N_THREADS = int(os.environ.get("N_THREADS", str(os.cpu_count() or 4)))  # Số threads cho CPU inference

# ---------- Cấu hình Server ----------
HOST = os.environ.get("HOST", "0.0.0.0")                  # Host address cho FastAPI server
PORT = int(os.environ.get("PORT", "8008"))                # Port cho FastAPI server

# ---------- Cấu hình Hybrid Search ----------
HYBRID_ALPHA = float(os.environ.get("HYBRID_ALPHA", "0.85"))    # Trọng số FAISS vs BM25 (0.85 = 85% FAISS, 15% BM25)
BM25_BOOST = float(os.environ.get("BM25_BOOST", "0.8"))        # Hệ số tăng cường cho BM25 scores
HYBRID_POOL = int(os.environ.get("HYBRID_POOL", "80"))         # Số lượng candidates từ mỗi search method

# ---------- Cấu hình Processing ----------
STRICT_MODE = os.environ.get("STRICT_MODE", "0") == "1"        # Chế độ nghiêm ngặt cho validation
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "1200"))         # Kích thước chunk khi chia documents

# ---------- Cấu hình Prompts và QA ----------
SYSTEM_PROMPT = (ROOT / "system_prompt_vi.txt").read_text(encoding="utf-8") \
    if (ROOT / "system_prompt_vi.txt").exists() else "Luôn trả lời tiếng Việt."
CANON_QA = ROOT / "canon_qa.csv"  # File chứa các câu hỏi-đáp án chuẩn

# =============================================================================
#                           CÁC HÀM TIỆN ÍCH
# =============================================================================

def normalize_text(t: str) -> str:
    """
    Chuẩn hóa văn bản: loại bỏ khoảng trắng thừa, ký tự đặc biệt

    Args:
        t (str): Văn bản cần chuẩn hóa

    Returns:
        str: Văn bản đã được chuẩn hóa
    """
    t = t.replace("\u00A0", " ").strip()  # Thay thế non-breaking space
    t = re.sub(r"\s+", " ", t)            # Gộp nhiều khoảng trắng thành 1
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

    Args:
        kb (str): Tên knowledge base

    Returns:
        tuple: (faiss_path, metadata_path, bm25_path)
    """
    fi = INDEX_DIR / f"regulations_{kb}.faiss"  # FAISS vector index
    mj = INDEX_DIR / f"meta_{kb}.json"          # Metadata của chunks
    bm = INDEX_DIR / f"bm25_{kb}.pkl"           # BM25 index
    return fi, mj, bm

def list_kbs():
    """
    Liệt kê tất cả knowledge bases có sẵn

    Returns:
        list: Danh sách tên knowledge bases
    """
    kbs = set(["default"])
    if DATA_DIR.exists():
        for p in DATA_DIR.iterdir():
            if p.is_dir(): kbs.add(p.name)
    for p in INDEX_DIR.glob("regulations_*.faiss"):
        kbs.add(p.stem.replace("regulations_",""))
    return sorted(kbs)

# Global model cache
_llm_cache = None
_emb_cache = None
_index_cache = {}
_cache_lock = threading.Lock()

# Current model paths
_current_llm_path = GGUF_PATH
_current_emb_path = EMB_MODEL_NAME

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
            if _llm_cache is None or model_path != _current_llm_path:  # Double-check locking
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
                    quantization="Q4_K_M" if "Q4_K_M" in model_file.name else "unknown"
                )
                model_id = model_tracker.register_model(model_info)

                # Bắt đầu tracking session
                session_id = model_tracker.start_session(model_id, "model_loading", {
                    "model_path": model_path,
                    "context_length": CTX_LEN,
                    "gpu_layers": N_GPU_LAYERS
                })

                rag_logger.model_loading(f"Đang tải LLM model: {model_path}")
                # Xóa model cũ để giải phóng memory
                if _llm_cache is not None:
                    del _llm_cache

                # Tải model mới
                _llm_cache = Llama(
                    model_path=model_path,
                    n_ctx=CTX_LEN,
                    n_gpu_layers=N_GPU_LAYERS,
                    n_threads=N_THREADS,
                    verbose=False
                )
                _current_llm_path = model_path

                # Kết thúc performance tracking
                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(f"LLM model đã tải thành công - thời gian={load_metrics.get('response_time', 0):.3f}s")

    return _llm_cache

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

    # Kiểm tra xem có cần reload model không
    if _emb_cache is None or model_path != _current_emb_path:
        with _cache_lock:
            if _emb_cache is None or model_path != _current_emb_path:  # Double-check locking

                # Xử lý đường dẫn model
                model_path_obj = Path(model_path)
                if not model_path_obj.exists():
                    # Thử tìm trong thư mục embedding models nếu chỉ có tên
                    if not model_path_obj.is_absolute():
                        model_path_obj = EMBEDDING_MODELS_DIR / model_path
                        model_path = str(model_path_obj)

                    if not model_path_obj.exists():
                        raise RuntimeError(f"Không tìm thấy embedding model: {model_path}")

                # Tính kích thước model (thư mục)
                model_size = 0
                if model_path_obj.exists() and model_path_obj.is_dir():
                    # Tính tổng kích thước các file trong thư mục
                    model_size = sum(f.stat().st_size for f in model_path_obj.rglob('*') if f.is_file())

                # Đăng ký model cho performance tracking
                model_info = ModelInfo(
                    name=model_path_obj.name,
                    path=str(model_path),
                    type="embedding",
                    size_bytes=model_size
                )
                model_id = model_tracker.register_model(model_info)

                # Bắt đầu tracking session
                session_id = model_tracker.start_session(model_id, "model_loading", {
                    "model_path": model_path
                })

                rag_logger.model_loading(f"Đang tải embedding model: {model_path}")
                # Xóa model cũ để giải phóng memory
                if _emb_cache is not None:
                    del _emb_cache

                # Tải model mới
                _emb_cache = SentenceTransformer(model_path)
                _current_emb_path = model_path

                # Kết thúc performance tracking
                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(f"Embedding model đã tải thành công - thời gian={load_metrics.get('response_time', 0):.3f}s")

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
            raise RuntimeError(f"KB '{kb}' chưa có chỉ mục. Hãy build: python index_and_run.py --build-index --kb {kb}")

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

def legal_chunk(text: str, path: str, max_chars=CHUNK_SIZE):
    blocks = re.split(r"(?=(Chương|Mục|Điều|Khoản|Điểm)\s+\d+)", text)
    if len(blocks) <= 1:
        blocks = [text]
    merged, cur = [], ""
    for b in blocks:
        if len(cur) + len(b) < max_chars:
            cur += (" " + b)
        else:
            if cur.strip(): merged.append(cur.strip())
            cur = b
    if cur.strip(): merged.append(cur.strip())
    chunks = []
    for i, ck in enumerate(merged):
        meta = {"source": path, "order": i}
        m = re.search(r"(Điều\s+\d+[^.,;]*)", ck)
        if m: meta["article"] = m.group(1)
        chunks.append({"text": ck, "meta": meta})
    return chunks

def load_docs_for_kb(kb: str):
    docs = []
    base = DATA_DIR if kb == "default" else DATA_DIR / kb
    if not base.exists(): return []
    for p in glob.glob(str(base / "**/*"), recursive=True):
        if os.path.isdir(p): continue
        ext = p.lower().split(".")[-1]
        text = ""
        if ext in ["txt", "md"]:
            text = Path(p).read_text(encoding="utf-8", errors="ignore")
        elif ext == "docx":
            try:
                from docx import Document
                d = Document(p); text = "\n".join([para.text for para in d.paragraphs])
            except Exception: continue
        elif ext == "pdf":
            try:
                import pypdf
                pdf = pypdf.PdfReader(p)
                text = "\n".join([page.extract_text() or "" for page in pdf.pages])
            except Exception: continue
        else: continue
        docs.append({"path": p, "text": normalize_text(text)})
    return docs

def clear_index_cache(kb: str = None):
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
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    docs = load_docs_for_kb(kb)
    chunks = []
    for d in docs: chunks.extend(legal_chunk(d["text"], d["path"]))
    if not chunks:
        raise RuntimeError(f"KB '{kb}': không tìm thấy tài liệu trong data/{'' if kb=='default' else kb + '/'}")
    emb_model = load_emb()
    texts = [c["text"] for c in chunks]
    embs = emb_model.encode(texts, batch_size=64, show_progress_bar=True, normalize_embeddings=True)
    embs = np.asarray(embs, dtype="float32")
    index = faiss.IndexFlatIP(embs.shape[1]); index.add(embs)
    fi, mj, bm = kb_paths(kb)
    faiss.write_index(index, str(fi))
    mj.write_text(json.dumps({"chunks": chunks}, ensure_ascii=False), encoding="utf-8")
    if BM25Okapi is not None:
        corpus = [tokenize_vi(c["text"]) for c in chunks]
        bm25 = BM25Okapi(corpus)
        with open(bm, "wb") as f: pickle.dump({"bm25": bm25}, f)

    # Clear cache for this KB to force reload
    clear_index_cache(kb)
    return len(chunks)

EDU_EXPANSIONS = [
    ("không đạt", "học lại thi lại cải thiện điểm đăng ký học lại điểm F điểm D đánh giá lại phúc khảo"),
    ("học phần", "môn học mô-đun tín chỉ chương trình đào tạo"),
    ("điểm", "điểm chữ điểm số thang điểm quy định đánh giá kết quả"),
]

@lru_cache(maxsize=1000)
def expand_query(q: str) -> str:
    """Expand query with caching"""
    q_norm = normalize_text(q)
    q2 = q_norm
    low = q_norm.lower()
    for key, extra in EDU_EXPANSIONS:
        if key in low:
            q2 += " " + extra
    rag_logger.step_debugging(f"Query expansion: '{q_norm}' → '{q2}'")
    return q2

def nice_title(path: str) -> str:
    name = Path(path).name
    return re.sub(r"\.[A-Za-z0-9]+$", "", name)

def format_context(items):
    lines = []
    for i, it in enumerate(items, 1):
        art = it["meta"].get("article","")
        src = it["meta"]["source"]
        title = nice_title(src)
        lines.append(f"[{i}] {art} {title}\n{it['text']}\n")
    return "\n".join(lines)

# =============================================================================
#                           RAG PIPELINE - TÌM KIẾM HYBRID
# =============================================================================

@rag_debugger.trace_function()
def hybrid_search(query, index, bm25, chunks, emb_model, top_k=5, pool=None, alpha=None, bm25_boost=None, session_id=None):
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
    if pool is None: pool = HYBRID_POOL
    if alpha is None: alpha = HYBRID_ALPHA
    if bm25_boost is None: bm25_boost = BM25_BOOST

    # Use smaller pool for better performance
    effective_pool = min(pool, len(chunks))

    q_aug = expand_query(query)

    # Debug: Query preprocessing
    rag_debugger.breakpoint("query_preprocessing",
                           session_id=session_id,
                           query=query,
                           normalized_query=normalize_text(query),
                           augmented_query=q_aug,
                           effective_pool=effective_pool,
                           total_chunks=len(chunks))

    rag_logger.retrieval_performance(f"query_norm='{normalize_text(query)}' | query_expanded='{q_aug}' | chunks={len(chunks)} | pool={effective_pool}")

    # Debug: Embedding encoding
    rag_logger.start_timer("embedding_encode")
    t1 = time.perf_counter()
    q_emb = emb_model.encode([q_aug], normalize_embeddings=True).astype("float32")
    D, I = index.search(q_emb, effective_pool)
    faiss_ids = I[0].tolist(); faiss_s = D[0].tolist()
    fa_map = {cid: sc for cid, sc in zip(faiss_ids, faiss_s) if cid >= 0}  # Filter invalid IDs
    embed_time = rag_logger.end_timer("embedding_encode", log_result=False)

    rag_debugger.breakpoint("embedding_encode",
                           session_id=session_id,
                           query=q_aug,
                           embedding_time=embed_time,
                           embedding_shape=q_emb.shape,
                           faiss_results_count=len([x for x in faiss_ids if x >= 0]),
                           top_faiss_scores=faiss_s[:5])

    top_f = sorted(zip(faiss_ids, faiss_s), key=lambda x: x[1], reverse=True)[:min(5, len(faiss_ids))]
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
            top_b = sorted([(int(i), float(scores[i])) for i in top_indices], key=lambda x: x[1], reverse=True)[:min(5, len(top_indices))]
            rag_logger.step_debugging(f"BM25 top results: {top_b}")
    bm25_time = rag_logger.end_timer("bm25_search", log_result=False)

    rag_debugger.breakpoint("bm25_search",
                           session_id=session_id,
                           query=q_aug,
                           tokenized_query=tokenize_vi(q_aug) if bm25 else None,
                           bm25_scores=dict(list(bm_map.items())[:10]),
                           bm25_time=bm25_time,
                           bm25_enabled=bm25 is not None)

    def norm(d):
        if not d: return {}
        vals = list(d.values())
        if not vals: return {}
        mn, mx = min(vals), max(vals)
        if mx - mn < 1e-9: return {k: 1.0 for k in d}
        return {k: (v - mn)/(mx - mn) for k,v in d.items()}

    fa = norm(fa_map); bm = norm(bm_map)
    ids = set(list(fa.keys()) + list(bm.keys()))
    scores = {cid: alpha*fa.get(cid,0.0) + (1-alpha)*bm25_boost*bm.get(cid,0.0) for cid in ids}
    top = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    items = [chunks[i] for i,_ in top if i < len(chunks)]

    t3 = time.perf_counter()

    # Debug: Hybrid fusion
    rag_debugger.breakpoint("hybrid_fusion",
                           session_id=session_id,
                           faiss_results=dict(list(fa_map.items())[:5]),
                           bm25_results=dict(list(bm_map.items())[:5]),
                           final_scores=dict(top),
                           fusion_alpha=alpha,
                           bm25_boost=bm25_boost,
                           total_candidates=len(ids))

    titles = [(i, nice_title(chunks[i]["meta"]["source"])) for i,_ in top if i < len(chunks)]
    rag_logger.retrieval_performance(f"hybrid_selected={[(i, round(scores[i],3)) for i,_ in top]} | titles={titles}")
    rag_logger.timing_benchmark(f"Retrieval timing - embed={embed_time:.3f}s bm25={bm25_time:.3f}s total={t3-t0:.3f}s")

    # Track performance metrics
    rag_logger.track_metric("retrieval_time", t3-t0, "performance")
    rag_logger.track_metric("embedding_time", embed_time, "performance")
    rag_logger.track_metric("bm25_time", bm25_time, "performance")
    rag_logger.track_metric("chunks_retrieved", len(items), "retrieval")

    return items

def load_reranker_singleton():
    if not hasattr(load_reranker_singleton, "_obj"):
        load_reranker_singleton._obj = load_reranker()
    return load_reranker_singleton._obj

def rerank_passages(query, passages, top_k=5, session_id=None):
    """
    Rerank các passages sử dụng FlagEmbedding reranker để cải thiện độ chính xác

    Reranking là bước tinh chỉnh cuối cùng để sắp xếp lại các passages
    theo mức độ liên quan thực sự với câu hỏi, sử dụng model chuyên dụng.

    Args:
        query (str): Câu hỏi của người dùng
        passages (list): Danh sách passages từ hybrid search
        top_k (int): Số lượng passages cuối cùng cần trả về

    Returns:
        list: Danh sách passages đã được rerank theo relevance score
    """
    rag_logger.start_timer("reranking")
    rr = load_reranker_singleton()
    if rr is None or not passages:
        rag_logger.info("RERANK", f"Bỏ qua reranking: reranker_exists={rr is not None}, passages_count={len(passages) if passages else 0}")
        return passages[:top_k]

    pairs = [[query, p["text"]] for p in passages]
    scores = rr.compute_score(pairs, normalize=True)
    ranked = sorted(zip(passages, scores), key=lambda x: x[1], reverse=True)
    out = [p for p,_ in ranked[:top_k]]

    rerank_time = rag_logger.end_timer("reranking", log_result=False)
    preview = [(nice_title(p["meta"]["source"]), round(s,3)) for p,s in ranked[:min(5, len(ranked))]]
    rag_logger.retrieval_performance(f"Rerank preview: {preview}")
    rag_logger.timing_benchmark(f"Reranking time: {rerank_time:.3f}s")

    # Debug: Reranking results
    rag_debugger.breakpoint("reranking",
                           session_id=session_id,
                           query=query,
                           input_passages_count=len(passages),
                           output_passages_count=len(out),
                           reranking_time=rerank_time,
                           reranker_model="FlagEmbedding",
                           top_scores=scores[:5] if len(scores) >= 5 else scores,
                           score_improvement=max(scores) - min(scores) if scores else 0,
                           rerank_preview=preview[:3])

    # Track metrics
    rag_logger.track_metric("rerank_time", rerank_time, "performance")
    rag_logger.track_metric("passages_reranked", len(passages), "retrieval")

    return out

def try_canonical_answer(q_text: str, emb_model, threshold=0.85):
    if not CANON_QA.exists(): return None
    import csv
    qs, ans = [], []
    with open(CANON_QA, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            qs.append(normalize_text(r["question"])); ans.append(r["answer"])
    if not qs: return None
    emb_q = emb_model.encode([q_text], normalize_embeddings=True)
    emb_c = emb_model.encode(qs, normalize_embeddings=True)
    sims = (emb_q @ emb_c.T)[0]
    j = int(np.argmax(sims))
    if sims[j] >= threshold: return ans[j] + " [Q&A chuẩn]"
    return None

def decompose_query(llm, q):
    prompt = f"""Bạn là trợ lý phân tích câu hỏi tiếng Việt.
Hãy tách câu hỏi phức tạp thành 1–3 tiểu câu hỏi ngắn gọn, mỗi dòng một mục, không thêm ký tự trang trí.
Câu hỏi: {q}
"""
    out = llm.create_chat_completion(
        messages=[{"role":"system","content":"Luôn trả lời tiếng Việt."},
                  {"role":"user","content":prompt}],
        temperature=0.1, max_tokens=128,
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
        cands = hybrid_search(s, index, bm25, chunks, emb_model, top_k=top_k, pool=HYBRID_POOL, session_id=session_id)
        cands = rerank_passages(s, cands, top_k=min(3, top_k), session_id=session_id)
        for c in cands:
            uid = (c["meta"].get("source"), c["meta"].get("order"))
            if uid not in seen: bag.append(c); seen.add(uid)
    out = bag[:max(6, top_k)]

    mhop_time = rag_logger.end_timer("multi_hop", log_result=False)
    rag_logger.retrieval_performance(f"Multi-hop merged context items: {len(out)}")
    rag_logger.timing_benchmark(f"Multi-hop total time: {mhop_time:.3f}s")

    # Track metrics
    rag_logger.track_metric("multihop_time", mhop_time, "performance")
    rag_logger.track_metric("subqueries_count", len(subs), "retrieval")
    rag_logger.track_metric("merged_contexts", len(out), "retrieval")

    return out

app = FastAPI(title="RAG VI CPU v6.3", version="1.3")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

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
    llm_model: str = None
    emb_model: str = None

class ModelChangeReq(BaseModel):
    model_type: str  # "llm" or "embedding"
    model_path: str

@app.get("/kbs")
def api_kbs():
    return {"kbs": list_kbs()}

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
            llm_models.append({
                "name": gguf_file.stem,
                "path": str(gguf_file),
                "size": gguf_file.stat().st_size,
                "size_mb": round(gguf_file.stat().st_size / (1024*1024), 1),
                "active": str(gguf_file) == _current_llm_path,
                "quantization": "Q4_K_M" if "Q4_K_M" in gguf_file.name else "unknown"
            })

    # Quét embedding models (thư mục) trong models/embedding/
    if EMBEDDING_MODELS_DIR.exists():
        for model_dir in EMBEDDING_MODELS_DIR.iterdir():
            if model_dir.is_dir():
                # Kiểm tra các file đặc trưng của SentenceTransformer
                if (model_dir / "config.json").exists() or \
                   (model_dir / "pytorch_model.bin").exists() or \
                   (model_dir / "model.safetensors").exists():

                    # Tính kích thước thư mục
                    total_size = sum(f.stat().st_size for f in model_dir.rglob('*') if f.is_file())

                    emb_models.append({
                        "name": model_dir.name,
                        "path": str(model_dir),
                        "size": total_size,
                        "size_mb": round(total_size / (1024*1024), 1),
                        "active": str(model_dir) == _current_emb_path
                    })

    # Backward compatibility: kiểm tra thư mục models/ cũ
    old_models_dir = ROOT / "models"
    if old_models_dir.exists() and old_models_dir != MODELS_DIR:
        for model_dir in old_models_dir.iterdir():
            if model_dir.is_dir():
                rel_path = f"models/{model_dir.name}"
                if (model_dir / "config.json").exists() or (model_dir / "pytorch_model.bin").exists():
                    # Tính kích thước cho backward compatibility
                    total_size = sum(f.stat().st_size for f in model_dir.rglob('*') if f.is_file())
                    emb_models.append({
                        "name": model_dir.name,
                        "path": rel_path,
                        "size": total_size,
                        "size_mb": round(total_size / (1024*1024), 1),
                        "active": rel_path == _current_emb_path,
                        "legacy": True  # Đánh dấu là model từ thư mục cũ
                    })

    return {
        "llm_models": sorted(llm_models, key=lambda x: x["name"]),
        "embedding_models": sorted(emb_models, key=lambda x: x["name"]),
        "current_llm": _current_llm_path,
        "current_embedding": _current_emb_path,
        "llm_models_dir": str(LLM_MODELS_DIR),
        "embedding_models_dir": str(EMBEDDING_MODELS_DIR)
    }

@app.post("/models/change")
def api_change_model(req: ModelChangeReq):
    """Change active model"""
    try:
        if req.model_type == "llm":
            if not Path(req.model_path).exists():
                return {"ok": False, "error": f"Model file not found: {req.model_path}"}

            # Test load the model
            load_llm(req.model_path)
            return {"ok": True, "message": f"LLM model changed to: {req.model_path}"}

        elif req.model_type == "embedding":
            # Test load the embedding model
            load_emb(req.model_path)
            return {"ok": True, "message": f"Embedding model changed to: {req.model_path}"}

        else:
            return {"ok": False, "error": "Invalid model_type. Use 'llm' or 'embedding'"}

    except Exception as e:
        return {"ok": False, "error": str(e)}

@app.post("/build-index")
def api_build_index(kb: str = Query("default")):
    n = build_index_for_kb(kb)
    return {"ok": True, "kb": kb, "chunks": n}

# =============================================================================
#                           API ENDPOINT CHÍNH - RAG QUERY
# =============================================================================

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
    rag_logger.info("ASK", f"Request - kb={req.kb} top_k={req.top_k} hybrid={req.use_hybrid} reranker={req.use_reranker} multi_hop={req.multi_hop}")
    rag_logger.info("ASK", f"Models - llm={req.llm_model or _current_llm_path} emb={req.emb_model or _current_emb_path}")
    rag_logger.step_debugging(f"Raw question: '{req.question}' | debug_session={debug_session_id}")

    # Debug: Ghi lại thông tin khởi tạo request với comprehensive metadata
    rag_debugger.breakpoint("request_start",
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
                           force_vietnamese=getattr(req, 'force_vietnamese', False),
                           include_debug=getattr(req, 'include_debug', False))

    # Load models with optional custom paths
    rag_logger.start_timer("model_loading")
    emb_model = load_emb(req.emb_model) if req.emb_model else load_emb()
    model_load_time = rag_logger.end_timer("model_loading", log_result=False)

    # Get model IDs for performance tracking
    emb_model_info = ModelInfo(
        name=Path(_current_emb_path).name,
        path=_current_emb_path,
        type="embedding",
        size_bytes=0
    )
    emb_model_id = model_tracker.register_model(emb_model_info)

    # Start embedding performance session
    emb_session_id = model_tracker.start_session(emb_model_id, "inference", {
        "question_length": len(req.question),
        "kb": req.kb,
        "top_k": req.top_k
    })

    q_norm = normalize_text(req.question)
    canon = try_canonical_answer(q_norm, emb_model)
    if canon:
        model_tracker.end_session(emb_session_id)
        total_time = rag_logger.end_timer("total_request", log_result=False)
        rag_logger.info("ASK", f"Served from canonical QA - total_time={total_time:.3f}s")
        rag_logger.track_metric("canonical_answers", 1, "usage")

        # Debug: Canonical answer served
        rag_debugger.breakpoint("canonical_answer",
                               session_id=debug_session_id,
                               answer=canon,
                               total_time=total_time)

        rag_debugger.end_session(debug_session_id)
        return {"answer": canon, "citations": [], "mode": "canonical"}

    llm = load_llm(req.llm_model) if req.llm_model else load_llm()
    index, chunks, bm25 = load_index(req.kb)

    # Get LLM model ID for performance tracking
    llm_model_info = ModelInfo(
        name=Path(_current_llm_path).stem,
        path=_current_llm_path,
        type="llm",
        size_bytes=Path(_current_llm_path).stat().st_size if Path(_current_llm_path).exists() else 0
    )
    llm_model_id = model_tracker.register_model(llm_model_info)

    q = q_norm

    # Retrieval phase
    rag_logger.start_timer("retrieval_phase")
    if req.multi_hop:
        ctx_items = multi_hop_context(q, req.kb, emb_model, llm, top_k=req.top_k, session_id=debug_session_id)
        rag_logger.retrieval_performance(f"Multi-hop retrieval completed - items={len(ctx_items)}")
    else:
        ctx_items = hybrid_search(q, index, bm25, chunks, emb_model, top_k=req.top_k, pool=HYBRID_POOL, session_id=debug_session_id)
        if req.use_reranker:
            ctx_items = rerank_passages(q, ctx_items, top_k=req.top_k, session_id=debug_session_id)
        rag_logger.retrieval_performance(f"Standard retrieval completed - items={len(ctx_items)}")

    retrieval_time = rag_logger.end_timer("retrieval_phase", log_result=False)

    # Context formatting
    rag_logger.start_timer("context_formatting")
    context = format_context(ctx_items)
    format_time = rag_logger.end_timer("context_formatting", log_result=False)

    # Debug: Context formatting
    rag_debugger.breakpoint("context_formatting",
                           session_id=debug_session_id,
                           raw_passages_count=len(ctx_items),
                           formatted_context_length=len(context),
                           formatting_time=format_time,
                           context_preview=context[:500] + "..." if len(context) > 500 else context,
                           passages_sources=[item["meta"].get("source", "unknown") for item in ctx_items[:5]])

    rag_logger.info("ASK", f"Context prepared - length={len(context)} chars, format_time={format_time:.3f}s")
    rag_logger.step_debugging(f"Formatted context:\n{context}")

    # End embedding session with retrieval metrics
    model_tracker.end_session(emb_session_id, {
        "retrieval_time": retrieval_time,
        "context_length": len(context),
        "chunks_retrieved": len(ctx_items)
    })

    sys = SYSTEM_PROMPT
    if req.force_vietnamese and "TIẾNG VIỆT" not in sys.upper():
        sys = "Luôn trả lời bằng TIẾNG VIỆT.\n" + sys

    tail = "- Nếu thông tin còn thiếu: nêu rõ phần cần kiểm chứng thêm và đưa ra hướng dẫn dựa trên văn bản dẫn chiếu." \
           if not STRICT_MODE else "- Nếu thiếu ngữ cảnh: nêu rõ “không đủ căn cứ”."

    user_prompt = f"""[NGỮ CẢNH]
{context}

[CÂU HỎI]
{q}

[YÊU CẦU]
- Tuân thủ ĐỊNH DẠNG ĐẦU RA (3 phần): Tóm tắt ngắn → Nội dung chi tiết → Xem thêm
- Mỗi gạch đầu dòng PHẢI có trích dẫn [n] chính xác
- Tóm đúng quy định “học lại/thi lại/cải thiện/điểm F-D” nếu xuất hiện
{tail}"""

    # Log prompts for debugging
    rag_logger.step_debugging(f"System prompt:\n{sys}")
    rag_logger.step_debugging(f"User prompt:\n{user_prompt}")

    # Start LLM performance tracking session
    llm_session_id = model_tracker.start_session(llm_model_id, "generation", {
        "question_length": len(q),
        "context_length": len(context),
        "max_tokens": 1000,
        "temperature": 0.05
    })

    # LLM generation phase
    rag_logger.start_timer("llm_generation")
    out = llm.create_chat_completion(
        messages=[{"role":"system","content":sys},
                  {"role":"user","content":user_prompt}],
        temperature=0.05,  # Very low for consistency
        max_tokens=1000,   # Increased for detailed answers
        top_p=0.9,         # Focus on high probability tokens
        repeat_penalty=1.1, # Reduce repetition
    )
    generation_time = rag_logger.end_timer("llm_generation", log_result=False)

    ans = out["choices"][0]["message"]["content"]
    total_time = rag_logger.end_timer("total_request", log_result=False)

    # Calculate tokens per second if available
    tokens_used = out.get('usage',{}).get('total_tokens', 0)
    tokens_per_second = tokens_used / generation_time if generation_time > 0 and isinstance(tokens_used, (int, float)) else 0

    # End LLM performance tracking with detailed metrics
    llm_metrics = model_tracker.end_session(llm_session_id, {
        "tokens_generated": tokens_used,
        "tokens_per_second": tokens_per_second,
        "answer_length": len(ans),
        "context_utilization": len(context) / 8000  # Rough estimate of context utilization
    })

    # Debug: LLM generation
    rag_debugger.breakpoint("llm_generation",
                           session_id=debug_session_id,
                           prompt_length=len(user_prompt),
                           context_length=len(context),
                           generation_time=generation_time,
                           tokens_used=tokens_used,
                           tokens_per_second=tokens_per_second,
                           answer_length=len(ans) if ans else 0,
                           llm_model=req.llm_model or _current_llm_path,
                           temperature=0.05,
                           max_tokens=1000,
                           answer_preview=ans[:200] + "..." if ans and len(ans) > 200 else ans)

    # Log generation results
    rag_logger.llm_generation(f"Generation completed - tokens={tokens_used}, gen_time={generation_time:.3f}s, total_time={total_time:.3f}s, tps={tokens_per_second:.1f}")
    rag_logger.step_debugging(f"Generated answer:\n{ans}")

    # Track comprehensive metrics
    rag_logger.track_metric("generation_time", generation_time, "performance")
    rag_logger.track_metric("total_request_time", total_time, "performance")
    rag_logger.track_metric("tokens_used", tokens_used if isinstance(tokens_used, (int, float)) else 0, "usage")
    rag_logger.track_metric("context_length", len(context), "usage")
    rag_logger.track_metric("citations_count", len(ctx_items), "usage")
    rag_logger.track_metric("tokens_per_second", tokens_per_second, "performance")

    # System resource tracking
    system_info = rag_logger.get_system_info()
    rag_logger.track_metric("cpu_usage", system_info.get('cpu_percent', 0), "system")
    rag_logger.track_metric("memory_usage", system_info.get('memory_percent', 0), "system")

    cites = [{
        "source": s["meta"]["source"],
        "title": nice_title(s["meta"]["source"]),
        "article": s["meta"].get("article","")
    } for s in ctx_items]

    # Debug: Final response với comprehensive metrics
    rag_debugger.breakpoint("response_complete",
                           session_id=debug_session_id,
                           answer=ans,
                           answer_length=len(ans) if ans else 0,
                           citations_count=len(cites),
                           citations_data=[{
                               "source": cite.get("source", ""),
                               "title": cite.get("title", ""),
                               "article": cite.get("article", "")
                           } for cite in cites[:5]],  # First 5 citations for debug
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
                           response_mode="rag")

    # End debug session
    debug_summary = rag_debugger.end_session(debug_session_id)

    response = {"answer": ans, "citations": cites, "mode": "rag", "kb": req.kb}

    # Add debug info if requested
    if hasattr(req, 'include_debug') and req.include_debug:
        response["debug"] = {
            "session_id": debug_session_id,
            "summary": debug_summary.summary if debug_summary else None
        }

    return response

@app.post("/upload")
def api_upload(file: UploadFile = File(...)):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dest = DATA_DIR / file.filename
    with open(dest, "wb") as f: f.write(file.file.read())
    return {"ok": True, "saved": str(dest)}

# Advanced Logging Management APIs
@app.get("/logging/config")
def api_get_logging_config():
    """Get current logging configuration"""
    return {
        "config": rag_logger.config.__dict__,
        "metrics_summary": {
            category: {
                metric: len(values) for metric, values in metrics.items()
            } for category, metrics in rag_logger.metrics.items()
        }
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
def api_get_metrics(category: str = None, limit: int = 100):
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
def api_clear_metrics(category: str = None):
    """Clear performance metrics"""
    try:
        if category:
            if category in rag_logger.metrics:
                rag_logger.metrics[category].clear()
                return {"ok": True, "message": f"Cleared metrics for category '{category}'"}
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
        "performance_overview": {}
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
                "avg_response_time": performance.get("metrics_summary", {}).get("response_time", {}).get("average", 0)
            }

    return summary

# Debug System APIs
@app.get("/debug/sessions")
def api_get_debug_sessions():
    """Get all debug sessions"""
    active_sessions = {
        session_id: {
            "session_id": session.session_id,
            "start_time": session.start_time,
            "traces_count": len(session.traces),
            "errors_count": len(session.errors)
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
            "summary": session.summary
        }
        for session in rag_debugger.trace_history[-10:]  # Last 10 sessions
    ]

    return {
        "active_sessions": active_sessions,
        "recent_history": recent_history,
        "total_active": len(active_sessions),
        "total_history": len(rag_debugger.trace_history)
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
        total_time = sum(t.get('execution_time', 0) for t in step_traces)
        step_timings[step] = {
            "total_time": total_time,
            "trace_count": len(step_traces),
            "avg_time": total_time / len(step_traces) if step_traces else 0
        }

    return {
        "session_id": session_id,
        "traces": [trace.to_dict() for trace in traces],
        "traces_by_step": traces_by_step,
        "step_timings": step_timings,
        "summary": summary,
        "traces_count": len(traces)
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
                "summary": session.summary
            }
            break

    if not session_data:
        # Create export data from available traces
        session_data = {
            "session_id": session_id,
            "traces": [trace.to_dict() for trace in traces],
            "summary": summary,
            "traces_count": len(traces),
            "export_timestamp": datetime.now().isoformat()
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
                "deleted_files": result["deleted_files"]
            }
        else:
            return {
                "success": False,
                "error": result.get("error", "Unknown error occurred")
            }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error clearing debug sessions: {str(e)}"
        }

@app.get("/debug/traces/search")
def api_search_debug_traces(
    step_name: str = None,
    function_name: str = None,
    has_error: bool = None,
    min_execution_time: float = None,
    max_execution_time: float = None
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
        "filters_applied": filters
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
                "capture_vars": bp.capture_vars
            }
            for name, bp in rag_debugger.breakpoints.items()
        }
    }

@app.post("/debug/breakpoints/{name}")
def api_update_breakpoint(name: str, enabled: bool = None, condition: str = None):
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
            "action": bp.action
        }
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
                "performance_trends": {}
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
                "count": len(times)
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
                "avg_traces_per_session": sum(len(s.traces) for s in recent_sessions) / len(recent_sessions)
            }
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
                "error_trends": {}
            }

        # Analyze errors
        total_errors = sum(len(s.errors) for s in recent_sessions)
        error_rate = (sum(1 for s in recent_sessions if len(s.errors) > 0) / len(recent_sessions)) * 100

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
                        recent_errors.append({
                            "session_id": session.session_id,
                            "error_type": error_type,
                            "error_message": error.get("message", ""),
                            "timestamp": session.start_time
                        })

        # Error trends (last 24 hours)
        from datetime import datetime, timedelta
        now = datetime.now()
        last_24h = now - timedelta(hours=24)

        recent_error_sessions = [
            s for s in recent_sessions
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
                "most_common_error": max(error_types.items(), key=lambda x: x[1])[0] if error_types else None
            }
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
            "status": "healthy"
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-index", action="store_true")
    parser.add_argument("--kb", default="default")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    if args.build_index:
        total = build_index_for_kb(args.kb)
        rag_logger.info("BUILD", f"Built KB '{args.kb}' with {total} chunks.")
    uvicorn.run("index_and_run:app", host=args.host, port=args.port, reload=False)
