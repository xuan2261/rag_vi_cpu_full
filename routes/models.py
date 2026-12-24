"""
Model management endpoints - LLM and Embedding model operations
"""

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from core.auth import require_admin
from core import model_initializer as _model_initializer
from core.responses import error_response, ErrorCode
from .state import get_app_state

logger = logging.getLogger(__name__)

_ADMIN = [Depends(require_admin)]
# Router-level admin removed: GET /models is a public read (the chat UI calls
# it with no token) but its body is redacted of all absolute paths. Every other
# route re-applies dependencies=_ADMIN per-route.
router = APIRouter(tags=["Models"])


# Phase 01 Cycle 13 — model_path must resolve under the configured
# LLM_MODELS_DIR or EMBEDDING_MODELS_DIR. Combined with /upload's arbitrary
# write, an unrestricted load_llm() / load_emb() is a clean RCE chain.
def _validate_model_path(raw: str, base_dir: Path, kind: str) -> Path:
    if not isinstance(raw, str) or not raw.strip():
        raise HTTPException(status_code=400, detail=f"{kind} model_path is empty")
    if "\x00" in raw:
        raise HTTPException(status_code=400, detail="Null byte in model_path")
    if "://" in raw:
        raise HTTPException(
            status_code=400,
            detail="URL schemes are not allowed in filesystem model_path",
        )
    # Block obvious traversal hints early — even though resolve()+is_relative_to()
    # catches actual escape, refusing them up-front gives a clean 400 instead
    # of a confusing 404 from a missing absolute path.
    if ".." in re.split(r"[\\/]+", raw):
        raise HTTPException(status_code=400, detail="model_path may not contain '..'")
    if base_dir is None:
        # Fail closed — without a configured base, every path is unsafe.
        raise HTTPException(status_code=400, detail=f"{kind}_MODELS_DIR not configured")
    base = Path(base_dir).resolve()
    candidate = Path(raw)
    # Accept absolute-but-inside-base, or relative-to-base
    resolved = (candidate if candidate.is_absolute() else (base / candidate)).resolve()
    try:
        if not resolved.is_relative_to(base):
            raise HTTPException(
                status_code=400,
                detail=f"model_path must be inside {base}",
            )
    except AttributeError:  # pragma: no cover — Python <3.9
        if base not in resolved.parents and resolved != base:
            raise HTTPException(status_code=400, detail=f"model_path must be inside {base}")
    return resolved


from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

def _strict_mode() -> str:
    from core.config_values import get_config
    mode = get_config().STRICT_CONFIG_SCHEMA
    if mode == "warn":
        return "ignore"
    return "forbid"


def _warn_on_unknown_keys(model_instance: BaseModel, raw_body: dict):
    defined_keys = set(model_instance.__class__.model_fields.keys())
    unknown_keys = set(raw_body.keys()) - defined_keys
    if unknown_keys:
        logger.warning(f"Detected unknown keys: {unknown_keys}")
        from core.health import get_metrics
        get_metrics().inc_counter("config_unknown_keys_total", len(unknown_keys))


class ModelChangeReq(BaseModel):
    model_type: Literal["llm", "embedding", "reranker"]
    model_path: str = Field(..., max_length=4096)

    model_config = ConfigDict(extra=_strict_mode(), protected_namespaces=())


# Directory constants - will be set from main app
LLM_MODELS_DIR = None
EMBEDDING_MODELS_DIR = None
RERANKER_MODELS_DIR = None
MODELS_DIR = None
ROOT = None

# Current model paths - accessed via app state
_current_llm_path = None
_current_emb_path = None


def init_model_dirs(root: Path, models_dir: Path, llm_dir: Path, emb_dir: Path, reranker_dir: Path = None):
    """Initialize model directory paths"""
    global ROOT, MODELS_DIR, LLM_MODELS_DIR, EMBEDDING_MODELS_DIR, RERANKER_MODELS_DIR
    ROOT = root
    MODELS_DIR = models_dir
    LLM_MODELS_DIR = llm_dir
    EMBEDDING_MODELS_DIR = emb_dir
    RERANKER_MODELS_DIR = reranker_dir


def get_current_paths():
    """Get current model paths from app state"""
    state = get_app_state()
    return state.current_llm_path, state.current_emb_path


def _is_valid_model_dir(model_dir: Path) -> bool:
    if (
        (model_dir / "config.json").exists()
        or (model_dir / "pytorch_model.bin").exists()
        or (model_dir / "model.safetensors").exists()
    ):
        return True
    try:
        from core.onnx_embedding import has_onnx_model

        return has_onnx_model(model_dir)
    except Exception:
        return False


def _validate_server_url_for_route(url: str) -> str:
    try:
        from core.llama_server_client import validate_llama_server_url

        return validate_llama_server_url(url)
    except ImportError:
        return _model_initializer._validate_llama_server_url(url)


@router.get("/models")
def api_get_models():
    """
    Lấy danh sách tất cả models có sẵn

    Returns:
        dict: Dictionary chứa danh sách LLM models, embedding models và reranker models
    """
    state = get_app_state()
    current_llm, current_emb = state.current_llm_path, state.current_emb_path
    current_reranker = getattr(state, "current_reranker_path", "")

    llm_models = []
    emb_models = []
    reranker_models = []

    # Quét LLM models (file GGUF) trong thư mục models/model/
    if LLM_MODELS_DIR and LLM_MODELS_DIR.exists():
        for gguf_file in LLM_MODELS_DIR.glob("*.gguf"):
            llm_models.append(
                {
                    "name": gguf_file.stem,
                    "size": gguf_file.stat().st_size,
                    "size_mb": round(gguf_file.stat().st_size / (1024 * 1024), 1),
                    "active": str(gguf_file) == current_llm,
                    "quantization": "Q4_K_M"
                    if "Q4_K_M" in gguf_file.name
                    else "unknown",
                }
            )

    # Quét embedding models (thư mục) trong models/embedding/
    if EMBEDDING_MODELS_DIR and EMBEDDING_MODELS_DIR.exists():
        for model_dir in EMBEDDING_MODELS_DIR.iterdir():
            if model_dir.is_dir() and _is_valid_model_dir(model_dir):
                total_size = sum(
                    f.stat().st_size for f in model_dir.rglob("*") if f.is_file()
                )
                emb_models.append(
                    {
                        "name": model_dir.name,
                        "size": total_size,
                        "size_mb": round(total_size / (1024 * 1024), 1),
                        "active": str(model_dir) == current_emb,
                    }
                )

    # Quét reranker models (thư mục) trong models/reranker/
    if RERANKER_MODELS_DIR and RERANKER_MODELS_DIR.exists():
        for model_dir in RERANKER_MODELS_DIR.iterdir():
            if model_dir.is_dir() and _is_valid_model_dir(model_dir):
                total_size = sum(
                    f.stat().st_size for f in model_dir.rglob("*") if f.is_file()
                )
                reranker_models.append(
                    {
                        "name": model_dir.name,
                        "size": total_size,
                        "size_mb": round(total_size / (1024 * 1024), 1),
                        "active": str(model_dir) == current_reranker,
                    }
                )

    # Redacted body — no absolute filesystem paths. The public chat UI only
    # needs name/active/size/quantization; current_llm/current_embedding and
    # the *_models_dir paths are admin-only details (leaked drive letters,
    # usernames, GGUF filenames → quantization/CVE fingerprinting otherwise).
    return {
        "llm_models": sorted(llm_models, key=lambda x: x["name"]),
        "embedding_models": sorted(emb_models, key=lambda x: x["name"]),
        "reranker_models": sorted(reranker_models, key=lambda x: x["name"]),
    }


@router.post("/models/change", dependencies=_ADMIN)
def api_change_model(req: ModelChangeReq):
    """Change active model and save to configuration"""
    state = get_app_state()
    rag_logger = state.rag_logger
    load_llm = state.llm_loader
    load_emb = state.emb_loader
    app_config = state.app_config

    from core.llama_server_client import is_server_url

    if req.model_type == "llm" and is_server_url(req.model_path):
        try:
            clean_url = _validate_server_url_for_route(req.model_path)
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err))
        if rag_logger is not None:
            rag_logger.info("API", f"Model change request: llm -> {clean_url}")
        try:
            load_llm(clean_url)
            state.set_current_llm_path(clean_url)
            return {"ok": True, "message": "LLM model changed", "path": clean_url}
        except HTTPException:
            raise
        except Exception:
            logger.exception("Unexpected error in /models/change (llama_server)")
            return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)

    # Validate first — never log raw user-supplied model_path until it's
    # been resolved against the allowed base directory. Untrusted strings
    # in logs is a known log-injection sink.
    try:
        if req.model_type == "llm":
            resolved = _validate_model_path(req.model_path, LLM_MODELS_DIR, "LLM")
        elif req.model_type == "embedding":
            resolved = _validate_model_path(req.model_path, EMBEDDING_MODELS_DIR, "EMBEDDING")
        elif req.model_type == "reranker":
            resolved = _validate_model_path(req.model_path, RERANKER_MODELS_DIR, "RERANKER")
        else:
            return error_response(
                ErrorCode.VALIDATION_ERROR,
                "Invalid model_type. Use 'llm', 'embedding' or 'reranker'",
                status_code=400,
            )
    except HTTPException:
        raise

    if rag_logger is not None:
        rag_logger.info("API", f"Model change request: {req.model_type} -> {resolved}")
    try:
        if req.model_type == "llm":
            if not resolved.exists():
                return error_response(ErrorCode.NOT_FOUND, "Model file not found", status_code=404)
            load_llm(str(resolved))
            state.set_current_llm_path(str(resolved))
            if app_config is not None:
                app_config.set_setting("llm_model_path", str(resolved))
            return {"ok": True, "message": "LLM model changed", "path": str(resolved)}

        elif req.model_type == "embedding":
            if not resolved.exists():
                return error_response(ErrorCode.NOT_FOUND, "Embedding model not found", status_code=404)
            load_emb(str(resolved))
            state.set_current_emb_path(str(resolved))
            from core.cache import get_cache

            get_cache().invalidate_all()
            if app_config is not None:
                app_config.set_setting("embedding_model_path", str(resolved))

            # Rebuild KB Router and ChitchatGate centroid after embedding swap
            from routes.state import rebuild_kb_routing_components
            rebuild_kb_routing_components(state, str(resolved))

            return {"ok": True, "message": "Embedding model changed", "path": str(resolved)}

        elif req.model_type == "reranker":
            if not resolved.exists():
                return error_response(ErrorCode.NOT_FOUND, "Reranker model not found", status_code=404)
            load_reranker = state._reranker_loader or _model_initializer.load_reranker
            try:
                loaded = load_reranker(str(resolved), raise_on_error=True)
            except TypeError:
                loaded = load_reranker(str(resolved))
            if loaded is None:
                raise RuntimeError(f"Failed to load reranker model: {resolved}")
            state.set_current_reranker_path(str(resolved))
            if app_config is not None:
                app_config.set_setting("reranker_model_path", str(resolved))
            return {"ok": True, "message": "Reranker model changed", "path": str(resolved)}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error in /models/change")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/config/models", dependencies=_ADMIN)
def api_get_model_config():
    """Get current model configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    model_settings = app_config.get_model_settings()
    return {"ok": True, "model_settings": model_settings.__dict__}


class ModelConfigUpdateReq(BaseModel):
    llm_model_path: Optional[str] = Field(None, max_length=4096)
    embedding_model_path: Optional[str] = Field(None, max_length=4096)
    reranker_model_path: Optional[str] = Field(None, max_length=4096)
    normalize_embeddings: Optional[bool] = None

    model_config = ConfigDict(extra=_strict_mode(), protected_namespaces=())


class CompareReq(BaseModel):
    model_ids: List[str] = Field(..., min_length=2, max_length=10)
    metric_type: Literal["response_time", "tokens_per_sec", "tokens_per_second", "throughput"] = "response_time"

    model_config = ConfigDict(extra=_strict_mode())


@router.post("/config/models", dependencies=_ADMIN)
async def api_update_model_config(req: ModelConfigUpdateReq, request: Request):
    """Update model configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    if _strict_mode() == "ignore":
        try:
            raw_body = await request.json()
            _warn_on_unknown_keys(req, raw_body)
        except Exception:
            pass

    try:
        model_updates = req.model_dump(exclude_none=True)
        success = app_config.update_model_settings(**model_updates)
        if success:
            return {
                "ok": True,
                "message": "Model settings updated successfully",
                "model_settings": app_config.get_model_settings().__dict__,
            }
        else:
            return error_response(ErrorCode.INTERNAL_ERROR, "Failed to update model settings", status_code=500)
    except (ValueError, TypeError) as e:
        logger.warning("Model config update error: %s", e)
        return error_response(ErrorCode.VALIDATION_ERROR, str(e), status_code=400)
    except Exception as e:
        logger.exception("Unexpected error in /config/models POST")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


# =============================================================================
#                     MODEL PERFORMANCE TRACKING APIs
# =============================================================================


@router.get("/performance/models", dependencies=_ADMIN)
def api_get_model_performance():
    """Get performance data for all tracked models"""
    model_tracker = get_app_state().model_tracker

    result = {}
    for model_id in model_tracker.models.keys():
        performance = model_tracker.get_model_performance(model_id)
        if performance:
            result[model_id] = performance
    return result


@router.get("/performance/models/{model_id}", dependencies=_ADMIN)
def api_get_specific_model_performance(model_id: str):
    """Get detailed performance data for a specific model"""
    model_tracker = get_app_state().model_tracker

    performance = model_tracker.get_model_performance(model_id)
    if performance:
        return performance
    else:
        return error_response(ErrorCode.NOT_FOUND, f"Model {model_id} not found", status_code=404)


@router.post("/performance/compare", dependencies=_ADMIN)
async def api_compare_models(req: CompareReq, request: Request):
    """Compare performance between multiple models"""
    model_tracker = get_app_state().model_tracker

    if _strict_mode() == "ignore":
        try:
            raw_body = await request.json()
            _warn_on_unknown_keys(req, raw_body)
        except Exception:
            pass

    try:
        comparison = model_tracker.compare_models(req.model_ids, req.metric_type)
        return comparison
    except Exception as e:
        logger.exception("Unexpected error in /performance/compare")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/performance/trends/{model_id}", dependencies=_ADMIN)
def api_get_performance_trends(model_id: str, hours: int = 24):
    """Get performance trends for a model over time"""
    model_tracker = get_app_state().model_tracker

    trends = model_tracker.get_performance_trends(model_id, hours)
    if trends:
        return trends
    else:
        return error_response(ErrorCode.NOT_FOUND, f"No trend data available for model {model_id}", status_code=404)


@router.get("/performance/benchmark", dependencies=_ADMIN)
def api_get_benchmark_summary():
    """Get benchmark summary for all models"""
    model_tracker = get_app_state().model_tracker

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
