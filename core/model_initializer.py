"""
Model initialization: LLM, Embedding, Reranker loading with caching and performance tracking.
"""

import os
import threading
import time
from pathlib import Path

from core.config_values import get_config
from core.llama_server_client import LlamaServerClient, is_server_url
from core.model_loader import normalize_embedding_model_path as core_normalize_emb_path
from core.model_performance_tracker import ModelInfo, model_tracker
from core.rag_logger import rag_logger

try:
    from FlagEmbedding import FlagReranker
except Exception:
    FlagReranker = None

# Global model cache
_llm_cache = None
_emb_cache = None
_reranker_cache = None
_cache_lock = threading.Lock()
# Dedicated lock for the reranker cache — load_reranker is called per-request
# (pipeline_executor) and on runtime swap (models.py); without it a concurrent
# load double-constructs a multi-GB model (OOM) or a reader sees None.
_reranker_cache_lock = threading.Lock()
# Shared lock serializing llama-cpp-python inference calls across threads.
_llm_inference_lock = threading.Lock()

# Current model paths
_current_llm_path = ""
_current_emb_path = ""
_current_reranker_path = ""
_active_llm_model_hint: str = ""

# n_ctx precedence (decision 2026-05-30, option A): env CTX_LEN wins.
# RAGConfig.CTX_LEN (env) is authoritative; app_config.json 'context_length' is
# only a fallback consulted when CTX_LEN is still at its default (treated as
# unset). DEFAULT_CTX_LEN is single-sourced from config_values (the sentinel
# that means "env unset").
from core.config_values import DEFAULT_CTX_LEN


def resolve_context_length(config, app_config) -> int:
    """Resolve n_ctx with env-wins precedence.

    env (config.CTX_LEN) is authoritative. app_config.json 'context_length' is
    consulted ONLY when env is still at its default (DEFAULT_CTX_LEN, i.e. unset).
    A missing/failing app_config never raises — it falls back to the env value.
    """
    env_ctx = getattr(config, "CTX_LEN", DEFAULT_CTX_LEN)
    if env_ctx != DEFAULT_CTX_LEN:
        return env_ctx
    try:
        app_value = app_config.get_setting("context_length")
    except Exception as e:
        rag_logger.warning("MODEL", f"Failed to get context_length from app config: {e}")
        return env_ctx
    return app_value or env_ctx


def init_model_paths(llm_path: str, emb_path: str, reranker_path: str = ""):
    """Set initial model paths from config."""
    global _current_llm_path, _current_emb_path, _current_reranker_path
    _current_llm_path = llm_path
    _current_emb_path = emb_path
    _current_reranker_path = reranker_path


def get_llm_inference_lock() -> threading.Lock:
    """Return the process-wide lock serializing LLM inference calls."""
    return _llm_inference_lock


def call_llm_locked(llm, **kwargs):
    """Call ``llm.create_chat_completion(**kwargs)`` under ``_llm_inference_lock``."""
    with _llm_inference_lock:
        return llm.create_chat_completion(**kwargs)


def get_cached_llm():
    """Return currently cached LLM instance without triggering a load."""
    return _llm_cache


def get_active_llm_model_hint() -> str:
    """Return active LLM model profile hint (env or llama-server /v1/models)."""
    return _active_llm_model_hint


def _validate_llama_server_url(url: str) -> str:
    """Validate llama-server URL against allowlist (lazy import with loopback fallback)."""
    try:
        from core.llama_server_client import validate_llama_server_url

        return validate_llama_server_url(url)
    except ImportError:
        import ipaddress
        from urllib.parse import urlparse

        clean = (url or "").strip().rstrip("/")
        parsed = urlparse(clean)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise ValueError(f"Invalid llama-server URL: {url}")
        host = parsed.hostname.lower()
        allowed_env = os.environ.get("LLAMA_SERVER_ALLOWED_HOSTS", "")
        allowed = {h.strip().lower() for h in allowed_env.split(",") if h.strip()}
        if host == "localhost" or host in allowed:
            return clean
        try:
            if ipaddress.ip_address(host).is_loopback:
                return clean
        except ValueError:
            pass
        raise ValueError(f"Disallowed llama-server host: {host}")


def is_llm_loaded() -> bool:
    """Return True if an LLM instance is currently cached in memory."""
    return _llm_cache is not None


def is_emb_loaded() -> bool:
    """Return True if an embedding model instance is currently cached in memory."""
    return _emb_cache is not None


def get_current_llm_path() -> str:
    return _current_llm_path


def get_current_emb_path() -> str:
    return _current_emb_path


def get_current_reranker_path() -> str:
    return _current_reranker_path


def normalize_llm_model_path(model_path: str) -> str:
    """Normalize LLM model path to ensure consistent comparison."""
    cfg = get_config()
    LLM_MODELS_DIR = cfg.LLM_MODELS_DIR

    if not model_path:
        return str(LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf")

    if is_server_url(model_path):
        return model_path.strip()

    model_path_obj = Path(model_path)
    if model_path_obj.is_absolute():
        return str(model_path_obj.resolve())

    full_path = LLM_MODELS_DIR / model_path
    if full_path.exists():
        return str(full_path.resolve())

    return str(model_path_obj.resolve())


def normalize_embedding_model_path(model_path: str) -> str:
    """Wrapper for core normalize function with local EMBEDDING_MODELS_DIR."""
    cfg = get_config()
    return core_normalize_emb_path(model_path, cfg.EMBEDDING_MODELS_DIR)


def _load_llama_server_client(target_url: str):
    """Instantiate and cache a ``LlamaServerClient`` inside ``_cache_lock``."""
    global _llm_cache, _current_llm_path, _active_llm_model_hint

    target_url = _validate_llama_server_url(target_url).strip().rstrip("/")
    cached_url = (_current_llm_path or "").strip().rstrip("/")
    if _llm_cache is None or target_url != cached_url:
        with _cache_lock:
            cached_url_inner = (_current_llm_path or "").strip().rstrip("/")
            if _llm_cache is None or target_url != cached_url_inner:
                model_info = ModelInfo(
                    name=f"llama-server:{target_url}",
                    path=target_url,
                    type="llm",
                    size_bytes=0,
                    quantization="llama-server",
                )
                model_id = model_tracker.register_model(model_info)
                session_id = model_tracker.start_session(
                    model_id,
                    "model_loading",
                    {"backend": "llama_server", "base_url": target_url},
                )
                previous_llm = _llm_cache
                previous_path = _current_llm_path
                try:
                    rag_logger.model_loading(f"Connecting to llama-server: {target_url}")
                    _llm_cache = LlamaServerClient(base_url=target_url)
                    _current_llm_path = target_url
                except Exception as err:
                    _llm_cache = previous_llm
                    _current_llm_path = previous_path
                    model_tracker.end_session(session_id)
                    raise err

                hint = (
                    os.environ.get("LLM_MODEL_PROFILE", "").strip()
                    or os.environ.get("LLM_MODEL_NAME", "").strip()
                )
                if not hint:
                    try:
                        http_client = getattr(_llm_cache, "_client", None)
                        if http_client is not None:
                            resp = http_client.get("/v1/models", timeout=0.5)
                            if resp.status_code == 200:
                                data = resp.json().get("data") or []
                                if data and isinstance(data[0], dict):
                                    hint = str(data[0].get("id") or "").strip()
                    except Exception:
                        hint = ""
                _active_llm_model_hint = hint

                if previous_llm is not None and previous_llm is not _llm_cache:
                    close_fn = getattr(previous_llm, "close", None)
                    if callable(close_fn):
                        try:
                            close_fn()
                        except Exception:
                            pass
                    del previous_llm

                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(
                    f"llama-server client ready - url={target_url}, thời gian={load_metrics.get('response_time', 0):.3f}s"
                )
    return _llm_cache


def load_llm(model_path=None):
    """Load LLM model with caching and performance tracking.

    Optimizations: configurable n_batch, use_mmap, use_mlock, offload_kqv, warmup.
    Supports external ``llama-server`` mode without importing ``llama_cpp``.
    """
    global _llm_cache, _current_llm_path, _active_llm_model_hint

    cfg = get_config()
    raw_path = _current_llm_path if model_path is None else model_path
    llm_backend = getattr(cfg, "LLM_BACKEND", "auto").lower()
    server_url_cfg = getattr(cfg, "LLAMA_SERVER_URL", "").strip()
    use_llama_server = llm_backend == "llama_server" or (
        llm_backend == "auto" and (bool(server_url_cfg) or is_server_url(raw_path or ""))
    )
    if use_llama_server:
        target_url = (
            raw_path.strip()
            if is_server_url(raw_path or "")
            else (server_url_cfg or "http://127.0.0.1:8081")
        )
        return _load_llama_server_client(target_url)

    model_path = normalize_llm_model_path(raw_path)
    cached_path = normalize_llm_model_path(_current_llm_path) if _current_llm_path else None

    if _llm_cache is None or model_path != cached_path:
        with _cache_lock:
            cached_path_inner = normalize_llm_model_path(_current_llm_path) if _current_llm_path else None
            if _llm_cache is None or model_path != cached_path_inner:
                from llama_cpp import Llama

                model_file = Path(model_path)
                cfg = get_config()
                LLM_MODELS_DIR = cfg.LLM_MODELS_DIR

                if not model_file.exists():
                    if not model_file.is_absolute():
                        model_file = LLM_MODELS_DIR / model_path
                        model_path = str(model_file)
                    if not model_file.exists():
                        raise RuntimeError(f"Không tìm thấy GGUF model: {model_path}")

                config = get_config()
                n_batch = config.LLM_N_BATCH
                use_mmap = config.LLM_USE_MMAP
                use_mlock = config.LLM_USE_MLOCK
                offload_kqv = config.LLM_OFFLOAD_KVCACHE and config.N_GPU_LAYERS > 0

                model_info = ModelInfo(
                    name=model_file.stem,
                    path=str(model_path),
                    type="llm",
                    size_bytes=model_file.stat().st_size if model_file.exists() else 0,
                    quantization="Q4_K_M" if "Q4_K_M" in model_file.name else "unknown",
                )
                model_id = model_tracker.register_model(model_info)
                session_id = model_tracker.start_session(
                    model_id, "model_loading",
                    {
                        "model_path": model_path,
                        "context_length": config.CTX_LEN,
                        "gpu_layers": config.N_GPU_LAYERS,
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

                # Save previous cache to restore on failure
                previous_llm = _llm_cache
                previous_path = _current_llm_path
                _llm_cache = None

                # Get context length — env CTX_LEN wins, app_config is fallback.
                from core.app_config import get_app_config
                try:
                    context_length = resolve_context_length(config, get_app_config())
                except Exception as e:
                    rag_logger.warning("MODEL", f"Failed to resolve context_length: {e}")
                    context_length = config.CTX_LEN
                rag_logger.model_loading(f"Using context_length: {context_length}")

                # KV cache quantization — map string config to GGML integer type
                # GGML type enum: f32=0, f16=1, q4_0=2, q5_0=6, q5_1=7, q8_0=8
                _KV_TYPE_MAP = {
                    "f32": 0, "f16": 1, "q4_0": 2, "q4_1": 3,
                    "q5_0": 6, "q5_1": 7, "q8_0": 8,
                }
                kv_type_str = config.LLM_KV_CACHE_TYPE
                kv_type_int = _KV_TYPE_MAP.get(kv_type_str)

                llama_kwargs = {
                    "model_path": model_path,
                    "n_ctx": context_length,
                    "n_gpu_layers": config.N_GPU_LAYERS,
                    "n_threads": config.N_THREADS,
                    "n_batch": n_batch,
                    "use_mmap": use_mmap,
                    "use_mlock": use_mlock,
                    "verbose": False,
                }
                # Only add type_k/type_v if valid mapping exists (skip for unknown types)
                if kv_type_int is not None:
                    llama_kwargs["type_k"] = kv_type_int
                    llama_kwargs["type_v"] = kv_type_int
                else:
                    rag_logger.warning(
                        "MODEL",
                        f"Unknown KV cache type '{kv_type_str}', using default f16",
                    )
                if config.N_GPU_LAYERS > 0 and offload_kqv:
                    llama_kwargs["offload_kqv"] = True

                try:
                    _llm_cache = Llama(**llama_kwargs)
                    _current_llm_path = model_path
                except (TypeError, ValueError) as e:
                    # TypeError: param not recognized by this llama-cpp-python version
                    # ValueError: "Failed to create llama_context" — q8_0 not supported by backend
                    if "type_k" in llama_kwargs or "type_v" in llama_kwargs:
                        rag_logger.warning(
                            "MODEL",
                            f"KV cache quantization failed ({e}), falling back to f16",
                        )
                        llama_kwargs.pop("type_k", None)
                        llama_kwargs.pop("type_v", None)
                        try:
                            _llm_cache = Llama(**llama_kwargs)
                            _current_llm_path = model_path
                        except Exception as retry_err:
                            rag_logger.error(
                                "MODEL",
                                f"Failed to load model even without KV quant: {retry_err}",
                            )
                            _llm_cache = previous_llm
                            _current_llm_path = previous_path
                            if previous_llm is not None:
                                rag_logger.info("MODEL", "Restored previous LLM model")
                            model_tracker.end_session(session_id)
                            raise
                    else:
                        raise
                except Exception as load_err:
                    # Restore previous model on failure
                    rag_logger.error(
                        "MODEL",
                        f"Failed to load model: {model_path} - {load_err}",
                    )
                    _llm_cache = previous_llm
                    _current_llm_path = previous_path
                    if previous_llm is not None:
                        rag_logger.info("MODEL", "Restored previous LLM model")
                    model_tracker.end_session(session_id)
                    raise

                # Clean up previous model after successful load
                _active_llm_model_hint = ""
                if previous_llm is not None:
                    del previous_llm

                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(
                    f"LLM model đã tải thành công - thời gian={load_metrics.get('response_time', 0):.3f}s"
                )

                # Warmup
                try:
                    rag_logger.model_loading("Running LLM warmup...")
                    warmup_context = ("Điều 1. Tiêu chuẩn chức danh nghề nghiệp giảng viên. " * 8).strip()
                    warmup_sys = (
                        "Bạn là chuyên gia tra cứu tài liệu. "
                        "Chỉ trả lời dựa trên thông tin được cung cấp. "
                        "Nếu không tìm thấy, nói rõ."
                    )
                    warmup_user = (
                        f"Thông tin:\n{warmup_context}\n\n"
                        f"Hỏi: Giảng viên chính cần những điều kiện gì?\n\n"
                        f"Trả lời:"
                    )
                    _llm_cache.create_chat_completion(
                        messages=[
                            {"role": "system", "content": warmup_sys},
                            {"role": "user", "content": warmup_user},
                        ],
                        max_tokens=4, temperature=0.0,
                    )
                    rag_logger.model_loading("LLM warmup completed")
                except Exception as e:
                    rag_logger.warning("MODEL", f"LLM warmup failed (non-critical): {e}")

    return _llm_cache


def load_emb(model_path=None):
    """Load Embedding model with caching and performance tracking."""
    global _emb_cache, _current_emb_path

    if model_path is None:
        model_path = _current_emb_path

    model_path = normalize_embedding_model_path(model_path)

    if _emb_cache is None or model_path != _current_emb_path:
        with _cache_lock:
            if _emb_cache is None or model_path != _current_emb_path:
                model_path_obj = Path(model_path)
                if not model_path_obj.exists():
                    raise RuntimeError(f"Không tìm thấy embedding model: {model_path}")

                model_size = 0
                if model_path_obj.exists() and model_path_obj.is_dir():
                    model_size = sum(
                        f.stat().st_size for f in model_path_obj.rglob("*") if f.is_file()
                    )

                model_info = ModelInfo(
                    name=model_path_obj.name, path=str(model_path),
                    type="embedding", size_bytes=model_size,
                )
                model_id = model_tracker.register_model(model_info)
                session_id = model_tracker.start_session(
                    model_id, "model_loading", {"model_path": model_path}
                )

                rag_logger.model_loading(f"Đang tải embedding model: {model_path}")

                previous_cache = _emb_cache
                previous_path = _current_emb_path

                cfg = get_config()
                emb_backend = getattr(cfg, "EMBEDDING_BACKEND", "auto").lower()
                quant_pref = getattr(cfg, "ONNX_QUANT_PREFERENCE", "int8").lower()
                try:
                    onnx_cls = None
                    onnx_available = False
                    if emb_backend in ("onnx", "auto"):
                        from core.onnx_embedding import OnnxInt8Embedding, has_onnx_model
                        onnx_cls = OnnxInt8Embedding
                        onnx_available = has_onnx_model(model_path)

                    if emb_backend == "onnx" and not onnx_available:
                        raise RuntimeError(
                            f"EMBEDDING_BACKEND=onnx nhưng không tìm thấy ONNX model: {model_path}"
                        )

                    if emb_backend == "onnx" or (emb_backend == "auto" and onnx_available):
                        new_cache = onnx_cls(
                            model_path,
                            num_threads=cfg.N_THREADS,
                            quant_preference=quant_pref,
                        )
                        rag_logger.model_loading(
                            f"Embedding loaded (ONNX): {model_path} (quant={quant_pref}, threads={cfg.N_THREADS})"
                        )
                    else:
                        from sentence_transformers import SentenceTransformer
                        new_cache = SentenceTransformer(model_path)

                    _emb_cache = new_cache
                    _current_emb_path = model_path
                    if previous_cache is not None:
                        del previous_cache
                except Exception as e:
                    _emb_cache = previous_cache
                    _current_emb_path = previous_path
                    rag_logger.error("MODEL_INIT", f"Embedding reload failed: {e}")
                    model_tracker.end_session(session_id)
                    raise

                load_metrics = model_tracker.end_session(session_id)
                rag_logger.model_loading(
                    f"Embedding model đã tải thành công - thời gian={load_metrics.get('response_time', 0):.3f}s"
                )

    return _emb_cache


def load_reranker(model_path=None, raise_on_error: bool = False):
    """Load reranker with singleton caching, GPU support, and FP16 optimization.

    Thread-safe via a dedicated double-checked lock so concurrent per-request
    calls + a runtime swap don't double-load a multi-GB model. On a failed swap
    the PREVIOUS working reranker is restored — a bad path must not silently
    disable reranking until process restart. When raise_on_error=True (used by
    admin swap routes), re-raises after restoring the previous cache.
    """
    global _reranker_cache, _current_reranker_path

    cfg = get_config()
    if model_path is None:
        model_path = _current_reranker_path or cfg.RERANKER_PATH

    # Fast path: already cached for this path (cheap read, no lock).
    if _reranker_cache is not None and model_path == _current_reranker_path:
        return _reranker_cache

    reranker_backend = getattr(cfg, "RERANKER_BACKEND", "auto").lower()
    quant_pref = getattr(cfg, "ONNX_QUANT_PREFERENCE", "int8").lower()
    use_onnx = False
    if reranker_backend == "onnx":
        use_onnx = True
    elif reranker_backend == "auto":
        try:
            from core.onnx_embedding import has_onnx_model
            use_onnx = has_onnx_model(model_path)
        except Exception as e:
            rag_logger.warning("RERANK", f"ONNX availability check failed: {e}")

    if use_onnx:
        with _reranker_cache_lock:
            if _reranker_cache is not None and model_path == _current_reranker_path:
                return _reranker_cache
            previous_cache = _reranker_cache
            previous_path = _current_reranker_path
            _reranker_cache = None
            try:
                from core.onnx_reranker import OnnxInt8Reranker
                _reranker_cache = OnnxInt8Reranker(
                    model_path,
                    num_threads=cfg.N_THREADS,
                    quant_preference=quant_pref,
                )
                _current_reranker_path = model_path
                rag_logger.model_loading(
                    f"Reranker loaded (ONNX): {model_path} (quant={quant_pref}, threads={cfg.N_THREADS})"
                )
                if previous_cache is not None and previous_cache is not _reranker_cache:
                    del previous_cache
                return _reranker_cache
            except Exception as e:
                _reranker_cache = previous_cache
                _current_reranker_path = previous_path
                rag_logger.error("RERANK", f"Failed to load ONNX reranker: {e}; kept previous reranker")
                if raise_on_error:
                    raise
                return _reranker_cache

    if FlagReranker is None:
        rag_logger.warning("RERANK", "FlagEmbedding not installed; reranker OFF")
        if raise_on_error:
            raise RuntimeError("FlagEmbedding is not installed; reranker cannot be loaded")
        return None

    with _reranker_cache_lock:
        # Double-check inside the lock — another thread may have just loaded it.
        if _reranker_cache is not None and model_path == _current_reranker_path:
            return _reranker_cache

        use_gpu = cfg.RERANKER_USE_GPU
        use_fp16 = cfg.RERANKER_USE_FP16

        device = "cpu"
        if use_gpu:
            try:
                import torch
                if torch.cuda.is_available():
                    device = "cuda"
                    rag_logger.info("RERANK", "GPU detected, using CUDA for reranker")
                else:
                    rag_logger.info("RERANK", "GPU requested but not available, falling back to CPU")
                    use_fp16 = False
            except ImportError:
                rag_logger.info("RERANK", "PyTorch not available, using CPU")
                use_fp16 = False

        if device == "cpu":
            use_fp16 = False

        # Save previous working reranker so a failed swap can restore it.
        previous_cache = _reranker_cache
        previous_path = _current_reranker_path
        _reranker_cache = None

        try:
            try:
                _reranker_cache = FlagReranker(model_path, use_fp16=use_fp16, device=device)
                rag_logger.model_loading(f"Reranker loaded: {model_path} (device={device}, fp16={use_fp16})")
            except TypeError:
                _reranker_cache = FlagReranker(model_path, use_fp16=use_fp16)
                rag_logger.model_loading(f"Reranker loaded: {model_path} (fp16={use_fp16}, device param not supported)")

            _current_reranker_path = model_path
            if previous_cache is not None and previous_cache is not _reranker_cache:
                del previous_cache
            return _reranker_cache
        except Exception as e:
            if use_gpu or use_fp16:
                rag_logger.warning("RERANK", f"GPU/FP16 loading failed: {e}, trying CPU fallback")
                try:
                    _reranker_cache = FlagReranker(model_path, use_fp16=False)
                    rag_logger.model_loading(f"Reranker loaded (CPU fallback): {model_path}")
                    _current_reranker_path = model_path
                    if previous_cache is not None and previous_cache is not _reranker_cache:
                        del previous_cache
                    return _reranker_cache
                except Exception as e2:
                    # Total failure — restore the previous working reranker.
                    _reranker_cache = previous_cache
                    _current_reranker_path = previous_path
                    rag_logger.error("RERANK", f"CPU fallback also failed: {e2}; kept previous reranker")
                    if raise_on_error:
                        raise
                    return _reranker_cache
            # Non-GPU path total failure — restore previous (do NOT leave None).
            _reranker_cache = previous_cache
            _current_reranker_path = previous_path
            rag_logger.error("RERANK", f"Failed to load: {e}; kept previous reranker")
            if raise_on_error:
                raise
            return _reranker_cache
