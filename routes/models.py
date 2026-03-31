"""
Model management endpoints - LLM and Embedding model operations
"""

import logging
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter
from pydantic import BaseModel

from core.responses import error_response, ErrorCode
from .state import get_app_state

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Models"])


class ModelChangeReq(BaseModel):
    model_config = {"protected_namespaces": ()}
    model_type: str  # "llm" or "embedding"
    model_path: str


# Directory constants - will be set from main app
LLM_MODELS_DIR = None
EMBEDDING_MODELS_DIR = None
MODELS_DIR = None
ROOT = None

# Current model paths - accessed via app state
_current_llm_path = None
_current_emb_path = None


def init_model_dirs(root: Path, models_dir: Path, llm_dir: Path, emb_dir: Path):
    """Initialize model directory paths"""
    global ROOT, MODELS_DIR, LLM_MODELS_DIR, EMBEDDING_MODELS_DIR
    ROOT = root
    MODELS_DIR = models_dir
    LLM_MODELS_DIR = llm_dir
    EMBEDDING_MODELS_DIR = emb_dir


def get_current_paths():
    """Get current model paths from app state"""
    state = get_app_state()
    return state.current_llm_path, state.current_emb_path


@router.get("/models")
def api_get_models():
    """
    Lấy danh sách tất cả models có sẵn

    Returns:
        dict: Dictionary chứa danh sách LLM models và embedding models
    """
    current_llm, current_emb = get_current_paths()

    llm_models = []
    emb_models = []

    # Quét LLM models (file GGUF) trong thư mục models/model/
    if LLM_MODELS_DIR and LLM_MODELS_DIR.exists():
        for gguf_file in LLM_MODELS_DIR.glob("*.gguf"):
            llm_models.append(
                {
                    "name": gguf_file.stem,
                    "path": str(gguf_file),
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
                            "active": str(model_dir) == current_emb,
                        }
                    )

    # Backward compatibility: kiểm tra thư mục models/ cũ
    if ROOT:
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
                            f.stat().st_size
                            for f in model_dir.rglob("*")
                            if f.is_file()
                        )
                        emb_models.append(
                            {
                                "name": model_dir.name,
                                "path": rel_path,
                                "size": total_size,
                                "size_mb": round(total_size / (1024 * 1024), 1),
                                "active": rel_path == current_emb,
                                "legacy": True,  # Đánh dấu là model từ thư mục cũ
                            }
                        )

    return {
        "llm_models": sorted(llm_models, key=lambda x: x["name"]),
        "embedding_models": sorted(emb_models, key=lambda x: x["name"]),
        "current_llm": current_llm,
        "current_embedding": current_emb,
        "llm_models_dir": str(LLM_MODELS_DIR) if LLM_MODELS_DIR else None,
        "embedding_models_dir": str(EMBEDDING_MODELS_DIR)
        if EMBEDDING_MODELS_DIR
        else None,
    }


@router.post("/models/change")
def api_change_model(req: ModelChangeReq):
    """Change active model and save to configuration"""
    state = get_app_state()
    rag_logger = state.rag_logger
    load_llm = state.llm_loader
    load_emb = state.emb_loader
    app_config = state.app_config

    rag_logger.info(
        "API", f"Model change request: {req.model_type} -> {req.model_path}"
    )
    try:
        if req.model_type == "llm":
            if not Path(req.model_path).exists():
                rag_logger.error("API", f"LLM model file not found: {req.model_path}")
                return error_response(ErrorCode.NOT_FOUND, f"Model file not found: {req.model_path}", status_code=404)

            rag_logger.info("API", f"Loading LLM model: {req.model_path}")
            # Test load the model
            load_llm(req.model_path)
            rag_logger.info("API", f"LLM model loaded successfully: {req.model_path}")

            # Save to configuration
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

            # Save to configuration
            if app_config is not None:
                app_config.set_setting("embedding_model_path", req.model_path)

            return {
                "ok": True,
                "message": f"Embedding model changed to: {req.model_path}",
            }

        else:
            return error_response(
                ErrorCode.VALIDATION_ERROR,
                "Invalid model_type. Use 'llm' or 'embedding'",
                status_code=400,
            )

    except Exception as e:
        rag_logger.error("API", f"Model change failed: {str(e)}")
        logger.exception("Unexpected error in /models/change")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/config/models")
def api_get_model_config():
    """Get current model configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    model_settings = app_config.get_model_settings()
    return {"ok": True, "model_settings": model_settings.__dict__}


@router.post("/config/models")
def api_update_model_config(model_updates: Dict[str, Any]):
    """Update model configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    try:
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


@router.get("/performance/models")
def api_get_model_performance():
    """Get performance data for all tracked models"""
    model_tracker = get_app_state().model_tracker

    result = {}
    for model_id in model_tracker.models.keys():
        performance = model_tracker.get_model_performance(model_id)
        if performance:
            result[model_id] = performance
    return result


@router.get("/performance/models/{model_id}")
def api_get_specific_model_performance(model_id: str):
    """Get detailed performance data for a specific model"""
    model_tracker = get_app_state().model_tracker

    performance = model_tracker.get_model_performance(model_id)
    if performance:
        return performance
    else:
        return error_response(ErrorCode.NOT_FOUND, f"Model {model_id} not found", status_code=404)


@router.post("/performance/compare")
def api_compare_models(model_ids: List[str], metric_type: str = "response_time"):
    """Compare performance between multiple models"""
    model_tracker = get_app_state().model_tracker

    try:
        comparison = model_tracker.compare_models(model_ids, metric_type)
        return comparison
    except Exception as e:
        logger.exception("Unexpected error in /performance/compare")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/performance/trends/{model_id}")
def api_get_performance_trends(model_id: str, hours: int = 24):
    """Get performance trends for a model over time"""
    model_tracker = get_app_state().model_tracker

    trends = model_tracker.get_performance_trends(model_id, hours)
    if trends:
        return trends
    else:
        return error_response(ErrorCode.NOT_FOUND, f"No trend data available for model {model_id}", status_code=404)


@router.get("/performance/benchmark")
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
