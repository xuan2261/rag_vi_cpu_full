"""
=============================================================================
                    HỆ THỐNG RAG TIẾNG VIỆT - KHOA KỸ THUẬT CƠ SỞ
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================

Entry point: CLI parsing, startup orchestration, index building.

Tác giả: Khoa Kỹ thuật Cơ sở - Học viện Hải quân
Phiên bản: 2.0 - Advanced RAG System
"""

import argparse
import glob
import json
import os


def assert_supported_worker_count(workers: int) -> None:
    """Refuse to run with more than one worker.

    SSE slot counter, conversation memory, KB router and embedding cache are
    per-process and desynchronise across workers. Reading the count through a
    function lets the app-creation path enforce this regardless of how the
    worker count was supplied (WEB_CONCURRENCY env, uvicorn --workers, etc.).
    """
    if workers > 1:
        raise SystemExit(
            f"FATAL: Sprint 1 fixes assume single-worker uvicorn. "
            f"WEB_CONCURRENCY={workers} detected. "
            f"SSE slot counter, conversation memory, KB router, embedding cache "
            f"are per-process and will desynchronise across workers. "
            f"Run with WEB_CONCURRENCY=1 or wait for Sprint 2 multi-worker rework."
        )


assert_supported_worker_count(int(os.environ.get("WEB_CONCURRENCY", "1")))
import pickle
import shutil
import threading
import time
from pathlib import Path

import faiss
import numpy as np
import uvicorn
from core.app_config import get_app_config
from core.app_factory import create_app, register_routers
from core.bm25_index import BM25SIndex, bm25s_dir_for, is_bm25s_available
from core.chunking import (
    apply_contextual_index_texts,
    get_chunk_search_text,
    legal_chunk_article_based,
)
from core.config_values import get_config
from core.kb_utils import (
    calculate_chunk_statistics,
    calculate_quality_metrics,
    update_kb_metadata_enhanced,
)
from core.llama_server_client import is_server_url
from core.model_initializer import (
    get_current_emb_path,
    get_current_llm_path,
    init_model_paths,
    is_emb_loaded,
    is_llm_loaded,
    load_emb,
    load_llm,
    load_reranker,
    normalize_embedding_model_path,
    normalize_llm_model_path,
)
from core.pipeline_executor import (
    decompose_query,
    format_context_with_token_limit,
    hybrid_search,
    reorder_context,
    rerank_passages,
    retrieval_with_fusion,
    try_canonical_answer,
)
from core.text_processing import normalize_text, clean_response_text, nice_title, tokenize_vi
from core.context import filter_context_by_query_intent
from core.contextual_flag_coherence import check_contextual_flag_coherence
from core.conversation_memory import get_conversation_manager
from core.kb_manager import get_kb_manager
from core.model_performance_tracker import ModelInfo, model_tracker
from core.rag_debugger import rag_debugger
from core.rag_logger import rag_logger
from core.shared_store import init_schema

try:
    from rank_bm25 import BM25Okapi
except Exception:
    BM25Okapi = None

# =============================================================================
#                           CẤU HÌNH HỆ THỐNG
# =============================================================================

ROOT = Path(__file__).parent
_cfg = get_config(ROOT)

DATA_DIR = _cfg.DATA_DIR
INDEX_DIR = _cfg.INDEX_DIR
STATIC_DIR = _cfg.STATIC_DIR
MODELS_DIR = _cfg.MODELS_DIR
LLM_MODELS_DIR = _cfg.LLM_MODELS_DIR
EMBEDDING_MODELS_DIR = _cfg.EMBEDDING_MODELS_DIR
RERANKER_MODELS_DIR = _cfg.RERANKER_MODELS_DIR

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
GGUF_PATH = _cfg.GGUF_PATH
EMB_MODEL_NAME = _cfg.EMB_MODEL_NAME
RERANKER_PATH = _cfg.RERANKER_PATH
rag_logger.info("STARTUP", "Model configurations loaded")

# Current model paths
_current_llm_path = GGUF_PATH
_current_emb_path = EMB_MODEL_NAME
_current_reranker_path = RERANKER_PATH


def _legacy_bm25_pickle_allowed() -> bool:
    """Gate legacy BM25 pickle load/dump behind explicit opt-in env flag."""
    return os.environ.get("ALLOW_LEGACY_BM25_PICKLE", "0").strip() == "1"


def _is_llama_server_mode(cfg, path: str = "") -> bool:
    """Return True when LLM backend resolves to external llama-server."""
    backend = str(getattr(cfg, "LLM_BACKEND", "auto") or "auto").strip().lower()
    server_url = str(getattr(cfg, "LLAMA_SERVER_URL", "") or "").strip()
    return backend == "llama_server" or (
        backend == "auto" and (bool(server_url) or is_server_url(path or ""))
    )


def validate_and_heal_saved_paths(config_manager, config_values):
    """
    Xác thực các đường dẫn model được lưu trong cấu hình và tự động sửa chữa (heal) về giá trị mặc định nếu không an toàn.
    """
    from routes.models import _validate_model_path
    
    # 1. LLM Model Path (skip local file validation in llama_server mode)
    if not _is_llama_server_mode(config_values):
        saved_llm = config_manager.get_setting("llm_model_path")
        if saved_llm:
            try:
                _validate_model_path(saved_llm, config_values.LLM_MODELS_DIR, "LLM")
            except Exception as e:
                rag_logger.warning("STARTUP", f"LLM model path không an toàn: {e}. Phục hồi về default.")
                config_manager.set_setting("llm_model_path", config_values.GGUF_PATH)
            
    # 2. Embedding Model Path
    saved_emb = config_manager.get_setting("embedding_model_path")
    if saved_emb:
        try:
            _validate_model_path(saved_emb, config_values.EMBEDDING_MODELS_DIR, "EMBEDDING")
        except Exception as e:
            rag_logger.warning("STARTUP", f"Embedding model path không an toàn: {e}. Phục hồi về default.")
            config_manager.set_setting("embedding_model_path", config_values.EMB_MODEL_NAME)
            
    # 3. Reranker Model Path
    saved_reranker = config_manager.get_setting("reranker_model_path")
    if saved_reranker:
        try:
            _validate_model_path(saved_reranker, config_values.RERANKER_MODELS_DIR, "RERANKER")
        except Exception as e:
            rag_logger.warning("STARTUP", f"Reranker model path không an toàn: {e}. Phục hồi về default.")
            config_manager.set_setting("reranker_model_path", config_values.RERANKER_PATH)


# Load saved model paths from config
rag_logger.info("STARTUP", "Loading saved model paths from config...")
if _is_llama_server_mode(_cfg):
    _current_llm_path = _cfg.LLAMA_SERVER_URL.strip() or "http://127.0.0.1:8081"
    rag_logger.info("INIT", f"Using llama-server URL: {_current_llm_path}")

if app_config is not None:
    # 1. Tự động xác thực và phục hồi (self-heal) các đường dẫn model bị nhiễm độc trước khi load
    try:
        validate_and_heal_saved_paths(app_config, _cfg)
    except Exception as e:
        rag_logger.warning("STARTUP", f"Lỗi trong quá trình xác thực/sửa chữa model paths tại startup: {e}")

    # 2. Tải các giá trị đã được sửa chữa/xác thực an toàn
    saved_llm_path = app_config.get_setting("llm_model_path")
    saved_emb_path = app_config.get_setting("embedding_model_path")
    saved_reranker_path = app_config.get_setting("reranker_model_path")

    if not _is_llama_server_mode(_cfg):
        if saved_llm_path and Path(saved_llm_path).exists():
            _current_llm_path = saved_llm_path
            rag_logger.info("INIT", f"Loaded saved LLM model path: {saved_llm_path}")
        else:
            _current_llm_path = GGUF_PATH
            app_config.set_setting("llm_model_path", _current_llm_path)

    if saved_emb_path and Path(saved_emb_path).exists():
        _current_emb_path = saved_emb_path
        rag_logger.info("INIT", f"Loaded saved embedding model path: {saved_emb_path}")
    else:
        _current_emb_path = EMB_MODEL_NAME
        app_config.set_setting("embedding_model_path", _current_emb_path)

    if saved_reranker_path and Path(saved_reranker_path).exists():
        _current_reranker_path = saved_reranker_path
        rag_logger.info("INIT", f"Loaded saved reranker model path: {saved_reranker_path}")
    else:
        _current_reranker_path = RERANKER_PATH
        app_config.set_setting("reranker_model_path", _current_reranker_path)

    rag_logger.info("STARTUP", "Model paths configuration completed")

# Initialize model paths in model_initializer module
init_model_paths(_current_llm_path, _current_emb_path, _current_reranker_path)


# =============================================================================
#                           INDEX & KB FUNCTIONS
# =============================================================================

# Index cache (kept here because tightly coupled with kb_manager)
_index_cache = {}
_cache_lock = threading.Lock()


def kb_paths(kb: str):
    """Get index file paths for knowledge base (faiss, metadata, bm25)."""
    if kb_manager is None:
        fi = INDEX_DIR / f"regulations_{kb}.faiss"
        mj = INDEX_DIR / f"meta_{kb}.json"
        bm = INDEX_DIR / f"bm25_{kb}.pkl"
        return fi, mj, bm

    if kb_manager.is_legacy_structure(kb):
        rag_logger.info("KB_PATHS", f"Attempting auto-migration for legacy KB: {kb}")
        if kb_manager.migrate_legacy_kb(kb):
            rag_logger.info("KB_PATHS", f"Successfully migrated KB {kb} to new structure")
        else:
            rag_logger.warning("KB_PATHS", f"Failed to migrate KB {kb}, using legacy paths")
            return kb_manager.get_kb_paths_legacy(kb)

    faiss_path, metadata_path, bm25_path, _, _ = kb_manager.get_kb_paths_new(kb)
    return faiss_path, metadata_path, bm25_path


def list_kbs():
    """List all available knowledge bases."""
    if kb_manager is not None:
        return kb_manager.list_kbs()
    kbs = set(["default"])
    if DATA_DIR.exists():
        for p in DATA_DIR.iterdir():
            if p.is_dir():
                kbs.add(p.name)
    for p in INDEX_DIR.glob("regulations_*.faiss"):
        kbs.add(p.stem.replace("regulations_", ""))
    return sorted(kbs)


def load_index(kb: str):
    """Load index with caching."""
    global _index_cache
    if kb in _index_cache:
        return _index_cache[kb]

    with _cache_lock:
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
        bm25s_dir = bm25s_dir_for(bm)
        if bm25s_dir.exists() and is_bm25s_available():
            bm25 = BM25SIndex.load(bm25s_dir, mmap=True)
        elif bm.exists() and BM25Okapi is not None:
            if _legacy_bm25_pickle_allowed():
                # SECURITY NOTE: Only load pickle files generated by this system.
                # Never load pickle from untrusted sources - arbitrary code execution risk.
                with open(bm, "rb") as f:
                    bm25 = pickle.load(f).get("bm25")
            else:
                rag_logger.warning(
                    "INDEX",
                    f"Refusing to load legacy BM25 pickle '{bm.name}' for KB '{kb}'. "
                    "Rebuild index into .bm25s format or set ALLOW_LEGACY_BM25_PICKLE=1.",
                )
                bm25 = None

        _index_cache[kb] = (index, chunks, bm25)
        rag_logger.info("INDEX", f"Index cached for KB: {kb}")

    return _index_cache[kb]


def load_docs_for_kb(kb: str):
    """Load documents for a knowledge base."""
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
                from docx.oxml.table import CT_Tbl
                from docx.oxml.text.paragraph import CT_P
                from docx.table import Table
                from docx.text.paragraph import Paragraph

                d = Document(p)
                parts = []
                for child in d.element.body.iterchildren():
                    if isinstance(child, CT_P):
                        para_text = Paragraph(child, d).text
                        if para_text and para_text.strip():
                            parts.append(para_text)
                    elif isinstance(child, CT_Tbl):
                        table = Table(child, d)
                        for row in table.rows:
                            seen_tc = set()
                            cell_texts = []
                            for cell in row.cells:
                                if id(cell._tc) in seen_tc:
                                    continue
                                seen_tc.add(id(cell._tc))
                                cleaned = " ".join(cell.text.split())
                                if cleaned:
                                    cell_texts.append(cleaned)
                            if cell_texts:
                                parts.append(" | ".join(cell_texts))
                text = "\n".join(parts)
            except Exception as e:
                rag_logger.warning("LOAD_DOCS", f"Failed to read DOCX {p}: {e}")
                continue
        elif ext == "pdf":
            try:
                import pypdf
                pdf = pypdf.PdfReader(p)
                text = "\n".join([page.extract_text() or "" for page in pdf.pages])
            except Exception as e:
                rag_logger.warning("LOAD_DOCS", f"Failed to read PDF {p}: {e}")
                continue
        else:
            continue
        docs.append({"path": p, "text": text})
    return docs


def clear_index_cache(kb: str | None = None):
    """Clear index cache for specific KB or all KBs."""
    global _index_cache
    with _cache_lock:
        if kb is None:
            _index_cache.clear()
            rag_logger.info("CACHE", "Cleared all index cache")
        elif kb in _index_cache:
            del _index_cache[kb]
            rag_logger.info("CACHE", f"Cleared index cache for KB: {kb}")


def build_index_for_kb(kb: str):
    """Build index for Knowledge Base with metadata tracking."""
    start_time = time.perf_counter()
    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    if kb_manager is not None:
        current_model_path = get_current_emb_path()
        consistency_check = kb_manager.check_embedding_consistency(kb, current_model_path)
        if not consistency_check["consistent"]:
            rag_logger.warning("BUILD_INDEX", f"Embedding model inconsistency for KB '{kb}': {consistency_check['message']}")

    docs = load_docs_for_kb(kb)
    chunks = []
    total_size_bytes = 0

    for d in docs:
        chunks.extend(legal_chunk_article_based(d["text"], d["path"]))
        total_size_bytes += len(d["text"].encode("utf-8"))

    if not chunks:
        raise RuntimeError(
            f"KB '{kb}': không tìm thấy tài liệu trong data/{'' if kb == 'default' else kb + '/'}"
        )

    emb_model = load_emb()
    texts = apply_contextual_index_texts(chunks, kb, _cfg.CONTEXTUAL_INDEXING_ENABLED)
    embs = emb_model.encode(texts, batch_size=32, show_progress_bar=True, normalize_embeddings=True)
    embs = np.asarray(embs, dtype="float32")

    index = faiss.IndexFlatIP(embs.shape[1])
    index.add(embs)

    fi, mj, bm = kb_paths(kb)
    fi.parent.mkdir(parents=True, exist_ok=True)
    mj.parent.mkdir(parents=True, exist_ok=True)

    bm25s_dir = bm25s_dir_for(bm)
    bm25s_index = None
    bm25_payload = None
    if is_bm25s_available():
        bm25s_index = BM25SIndex.build([get_chunk_search_text(c) for c in chunks])
        bm25s_dir.parent.mkdir(parents=True, exist_ok=True)
    elif BM25Okapi is not None:
        if _legacy_bm25_pickle_allowed():
            corpus = [tokenize_vi(get_chunk_search_text(c)) for c in chunks]
            bm25 = BM25Okapi(corpus)
            bm.parent.mkdir(parents=True, exist_ok=True)
            bm25_payload = {"bm25": bm25}
        else:
            rag_logger.warning(
                "BUILD_INDEX",
                f"bm25s unavailable and ALLOW_LEGACY_BM25_PICKLE!=1; "
                f"skipping legacy BM25 pickle dump for KB '{kb}'.",
            )

    # Atomic rebuild: write all artifacts to unique temp files/dirs, then swap
    # them in together. A failure mid-write must leave the PREVIOUS index fully
    # intact (no partial state) — otherwise FAISS would be updated while
    # BM25/metadata stay stale (vector-count mismatch). clear_index_cache runs
    # in `finally` so the in-memory cache never serves a stale/partial index.
    fi_tmp = fi.with_name(fi.name + f".{os.getpid()}.tmp")
    mj_tmp = mj.with_name(mj.name + f".{os.getpid()}.tmp")
    bm_tmp = bm.with_name(bm.name + f".{os.getpid()}.tmp") if bm25_payload is not None else None
    bm25s_tmp = (
        bm25s_dir.with_name(bm25s_dir.name + f".{os.getpid()}.tmp")
        if bm25s_index is not None
        else None
    )
    bm25s_old = None
    written_tmps = []
    try:
        faiss.write_index(index, str(fi_tmp))
        written_tmps.append((fi_tmp, fi))
        mj_tmp.write_text(json.dumps({"chunks": chunks}, ensure_ascii=False), encoding="utf-8")
        written_tmps.append((mj_tmp, mj))
        if bm25s_index is not None and bm25s_tmp is not None:
            bm25s_index.save(bm25s_tmp)
        elif bm25_payload is not None and _legacy_bm25_pickle_allowed():
            with open(bm_tmp, "wb") as f:
                pickle.dump(bm25_payload, f)
            written_tmps.append((bm_tmp, bm))

        # All temp artifacts built — swap them in together.
        for tmp_path, final_path in written_tmps:
            os.replace(str(tmp_path), str(final_path))
        if bm25s_index is not None and bm25s_tmp is not None:
            # Release Windows mmap handles before replacing the live .bm25s directory.
            clear_index_cache(kb)
            if bm25s_dir.exists():
                bm25s_old = bm25s_dir.with_name(bm25s_dir.name + f".{os.getpid()}.old")
                if bm25s_old.exists():
                    shutil.rmtree(bm25s_old, ignore_errors=True)
                os.replace(str(bm25s_dir), str(bm25s_old))
            os.replace(str(bm25s_tmp), str(bm25s_dir))
            if bm25s_old is not None and bm25s_old.exists():
                shutil.rmtree(bm25s_old, ignore_errors=True)
    except Exception:
        # Clean up any temp files/dirs; leave the previous live artifacts untouched.
        for tmp_path in (fi_tmp, mj_tmp, bm_tmp):
            if tmp_path is not None and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
        if bm25s_tmp is not None and bm25s_tmp.exists():
            shutil.rmtree(bm25s_tmp, ignore_errors=True)
        if bm25s_old is not None and bm25s_old.exists() and not bm25s_dir.exists():
            try:
                os.replace(str(bm25s_old), str(bm25s_dir))
            except OSError:
                pass
        raise
    finally:
        clear_index_cache(kb)

    build_duration = time.perf_counter() - start_time
    quality_metrics = calculate_quality_metrics(chunks, embs)
    statistics = calculate_chunk_statistics(chunks)

    if kb_manager is not None:
        current_emb = get_current_emb_path()
        model_name = Path(current_emb).name
        success = update_kb_metadata_enhanced(
            kb_manager=kb_manager, kb_name=kb,
            embedding_model_name=model_name, embedding_model_path=current_emb,
            embedding_dimension=embs.shape[1], total_documents=len(docs),
            total_chunks=len(chunks), total_size_bytes=total_size_bytes,
            build_duration=build_duration, docs=docs, chunks=chunks,
            quality_metrics=quality_metrics, statistics=statistics,
        )
        if success:
            rag_logger.info("BUILD_INDEX", f"Updated metadata for KB '{kb}'")
        else:
            rag_logger.warning("BUILD_INDEX", f"Failed to update metadata for KB '{kb}'")

    rag_logger.info("BUILD_INDEX", f"Successfully built index for KB '{kb}' with {len(chunks)} chunks")
    return len(chunks)


# Wrapper for multi_hop_context that uses load_index
def _multi_hop_context_with_index(q, kb, emb_model, llm, top_k=5, session_id=None):
    """Multi-hop context wrapper with load_index reference."""
    from core.search import multi_hop_context as core_multi_hop_context
    return core_multi_hop_context(
        q=q, kb=kb, emb_model=emb_model, llm=llm,
        load_index_fn=load_index,
        decompose_query_fn=decompose_query,
        hybrid_search_fn=hybrid_search,
        rerank_passages_fn=rerank_passages,
        hybrid_pool=_cfg.HYBRID_POOL,
        top_k=top_k, session_id=session_id, logger=rag_logger,
    )


# =============================================================================
#                    APP CREATION & STATE INIT
# =============================================================================

DEBUG_DIR = ROOT / "debug"
app = create_app(STATIC_DIR, DEBUG_DIR)

# Initialize app state for dependency injection
from routes import init_kb_dependencies, init_model_dirs, init_system_dependencies
from routes.state import get_app_state, init_app_state

shared_state_db_path = DATA_DIR / "shared_state.db"
init_schema(shared_state_db_path)
rag_logger.info("STARTUP", "shared_state.db schema initialized")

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
    hybrid_search=retrieval_with_fusion,
    rerank_passages=rerank_passages,
    multi_hop_context=_multi_hop_context_with_index,
    try_canonical_answer=try_canonical_answer,
    format_context=format_context_with_token_limit,
    reorder_context=reorder_context,
    system_prompt=_cfg.SYSTEM_PROMPT,
    filter_context_by_query_intent=filter_context_by_query_intent,
    normalize_text=normalize_text,
    clean_response_text=clean_response_text,
    nice_title=nice_title,
    strict_mode=_cfg.STRICT_MODE,
    hybrid_pool=_cfg.HYBRID_POOL,
    conversation_manager=get_conversation_manager(db_path=str(shared_state_db_path)),
    INDEX_DIR=INDEX_DIR,
)

init_model_dirs(ROOT, MODELS_DIR, LLM_MODELS_DIR, EMBEDDING_MODELS_DIR, RERANKER_MODELS_DIR)
init_kb_dependencies(DATA_DIR, list_kbs, load_docs_for_kb, build_index_for_kb)
init_system_dependencies(DATA_DIR, INDEX_DIR, build_index_for_kb, load_emb, is_llm_loaded, is_emb_loaded)

rag_logger.info("STARTUP", "App state initialized successfully")

# Warn (not fail) when contextual index/rerank flags disagree — a mismatch means
# the reranker scores text shaped differently from what was embedded at index time.
check_contextual_flag_coherence(_cfg, logger=rag_logger)

# Register all routers
register_routers(app, DATA_DIR)


# =============================================================================
#                           PRELOAD & STARTUP
# =============================================================================


def preload_models():
    """Pre-load LLM and embedding models during startup."""
    rag_logger.info("PRELOAD", "Starting model pre-loading...")

    # Pre-load embedding model
    try:
        rag_logger.info("PRELOAD", f"Pre-loading embedding model: {_current_emb_path}")
        start = time.perf_counter()
        emb_model = load_emb()
        rag_logger.info("PRELOAD", f"Embedding model pre-loaded - time={time.perf_counter() - start:.3f}s")

        emb_model.encode(["Test embedding"], normalize_embeddings=True)
        rag_logger.info("PRELOAD", "Embedding model test successful")
    except Exception as e:
        rag_logger.warning("PRELOAD", f"Failed to pre-load embedding model: {e}")

    # Pre-load LLM model (load_llm() already runs a short warmup completion)
    try:
        if _is_llama_server_mode(_cfg, _current_llm_path):
            rag_logger.info("PRELOAD", f"Connecting to llama-server: {_current_llm_path}")
            start = time.perf_counter()
            llm_client = load_llm()
            health_fn = getattr(llm_client, "health_check", None)
            healthy = health_fn() if callable(health_fn) else None
            rag_logger.info(
                "PRELOAD",
                f"llama-server client pre-loaded - healthy={healthy}, time={time.perf_counter() - start:.3f}s",
            )
        elif not Path(_current_llm_path).exists():
            rag_logger.warning("PRELOAD", f"LLM model file not found: {_current_llm_path}")
        else:
            rag_logger.info("PRELOAD", f"Pre-loading LLM model: {_current_llm_path}")
            start = time.perf_counter()
            load_llm()
            rag_logger.info("PRELOAD", f"LLM model pre-loaded - time={time.perf_counter() - start:.3f}s")
    except Exception as e:
        rag_logger.warning("PRELOAD", f"Failed to pre-load LLM model: {e}")

    # Pre-load reranker only when enabled via PRELOAD_RERANKER env or UI settings
    preload_reranker_env = os.environ.get("PRELOAD_RERANKER")
    if preload_reranker_env is not None:
        should_preload_reranker = preload_reranker_env.strip().lower() in ("1", "true", "yes", "on")
    else:
        should_preload_reranker = True
        if app_config is not None:
            try:
                should_preload_reranker = bool(
                    getattr(app_config.get_ui_settings(), "use_reranker", True)
                )
            except Exception as e:
                rag_logger.warning("PRELOAD", f"Failed to read ui_settings.use_reranker: {e}")

    if not should_preload_reranker:
        rag_logger.info("PRELOAD", "Skipping reranker preload (disabled)")
    else:
        try:
            rag_logger.info("PRELOAD", "Pre-loading reranker model...")
            start = time.perf_counter()
            reranker = load_reranker()
            if reranker is not None:
                rag_logger.info("PRELOAD", f"Reranker pre-loaded - time={time.perf_counter() - start:.3f}s")
            else:
                rag_logger.warning("PRELOAD", "Reranker model not available")
        except Exception as e:
            rag_logger.warning("PRELOAD", f"Failed to pre-load reranker model: {e}")

    rag_logger.info("PRELOAD", "Model pre-loading completed")


def _ensure_port_available(host: str, port: int) -> None:
    """Fail fast with a clear Vietnamese message if host:port is already bound."""
    import socket

    bind_host = host or "127.0.0.1"
    family = socket.AF_INET6 if ":" in bind_host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        if os.name != "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((bind_host, port))
        except OSError as exc:
            msg = (
                f"Cổng {port} trên {bind_host} đang được sử dụng ({exc}). "
                f"Vui lòng dừng tiến trình đang chiếm cổng hoặc khởi động lại với --port <cổng_khác>."
            )
            rag_logger.error("STARTUP", msg)
            raise SystemExit(msg) from exc


if __name__ == "__main__":
    rag_logger.info("STARTUP", "Starting RAG application...")

    parser = argparse.ArgumentParser()
    parser.add_argument("--build-index", action="store_true")
    parser.add_argument("--kb", default="default")
    parser.add_argument("--host", default=_cfg.HOST)
    parser.add_argument("--port", type=int, default=_cfg.PORT)
    parser.add_argument("--no-preload", action="store_true", help="Skip model pre-loading")
    args = parser.parse_args()

    rag_logger.info(
        "STARTUP",
        f"Parsed arguments: build_index={args.build_index}, kb={args.kb}, host={args.host}, port={args.port}",
    )

    if args.build_index:
        rag_logger.info("STARTUP", f"Building index for KB: {args.kb}")
        total = build_index_for_kb(args.kb)
        rag_logger.info("BUILD", f"Built KB '{args.kb}' with {total} chunks.")

    if not args.no_preload:
        try:
            preload_models()
        except Exception as e:
            rag_logger.error("PRELOAD", f"Model pre-loading failed: {e}")
            rag_logger.warning("PRELOAD", "Continuing with server startup...")

    _ensure_port_available(args.host, args.port)

    rag_logger.info("STARTUP", f"Starting Uvicorn server on {args.host}:{args.port}")
    try:
        uvicorn.run(app, host=args.host, port=args.port, reload=False)
    except Exception as e:
        rag_logger.error("STARTUP", f"Failed to start server: {e}")
        raise
