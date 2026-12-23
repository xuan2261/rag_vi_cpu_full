"""
Logging configuration and metrics API endpoints.
"""

import logging

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Literal

from core.auth import require_admin
from core.responses import error_response, ErrorCode
from .state import get_app_state

logger = logging.getLogger(__name__)

_ADMIN = [Depends(require_admin)]
router = APIRouter(tags=["Logging"], dependencies=_ADMIN)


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
        logger.warning(f"Detected unknown logging config keys: {unknown_keys}")
        from core.health import get_metrics
        get_metrics().inc_counter("config_unknown_keys_total", len(unknown_keys))


class LoggingConfigUpdateReq(BaseModel):
    enabled: Optional[bool] = None
    level: Optional[Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]] = None
    to_file: Optional[bool] = None
    file_path: Optional[str] = Field(None, max_length=4096)
    
    # Granular controls
    model_loading: Optional[bool] = None
    retrieval_performance: Optional[bool] = None
    llm_generation: Optional[bool] = None
    timing_benchmark: Optional[bool] = None
    model_evaluation: Optional[bool] = None
    step_debugging: Optional[bool] = None
    quality_analysis: Optional[bool] = None
    
    # Advanced settings
    trace_level: Optional[bool] = None
    performance_level: Optional[bool] = None
    model_eval_level: Optional[bool] = None
    
    # Hot reload
    config_file: Optional[str] = Field(None, max_length=4096)
    auto_reload: Optional[bool] = None
    reload_interval: Optional[float] = Field(None, ge=0.1, le=3600.0)
 
    model_config = ConfigDict(extra=_strict_mode())


@router.get("/logging/config")
def api_get_logging_config():
    """Get current logging configuration"""
    rag_logger = get_app_state().rag_logger

    return {
        "config": rag_logger.config.__dict__,
        "metrics_summary": {
            category: {metric: len(values) for metric, values in metrics.items()}
            for category, metrics in rag_logger.metrics.items()
        },
    }


@router.post("/logging/config")
async def api_update_logging_config(req: LoggingConfigUpdateReq, request: Request):
    """Update logging configuration"""
    rag_logger = get_app_state().rag_logger
 
    if _strict_mode() == "ignore":
        try:
            raw_body = await request.json()
            _warn_on_unknown_keys(req, raw_body)
        except Exception:
            pass
 
    try:
        from core.config_values import get_config
        from core.path_safety import safe_join

        config_updates = req.model_dump(exclude_none=True)
        logs_dir = get_config().ROOT / "logs"
        for path_key in ("file_path", "config_file"):
            if path_key in config_updates:
                resolved = safe_join(logs_dir, config_updates[path_key])
                config_updates[path_key] = str(resolved)
        for key, value in config_updates.items():
            if hasattr(rag_logger.config, key):
                setattr(rag_logger.config, key, value)
 
        rag_logger._setup_loggers()
        rag_logger.save_config()
        return {"ok": True, "message": "Logging configuration updated"}
    except (ValueError, TypeError) as e:
        logger.warning("Logging config update error: %s", e)
        return error_response(ErrorCode.VALIDATION_ERROR, str(e), status_code=400)
    except Exception as e:
        logger.exception("Unexpected error in /logging/config POST")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/logging/metrics")
def api_get_metrics(category: str | None = None, limit: int = 100):
    """Get performance metrics"""
    rag_logger = get_app_state().rag_logger

    if category:
        if category in rag_logger.metrics:
            return {category: rag_logger.metrics[category]}
        else:
            return error_response(ErrorCode.NOT_FOUND, f"Category '{category}' not found", status_code=404)

    # Return all metrics with limit
    result = {}
    for cat, metrics in rag_logger.metrics.items():
        result[cat] = {}
        for metric, values in metrics.items():
            result[cat][metric] = values[-limit:] if len(values) > limit else values

    return result


@router.post("/logging/metrics/clear")
def api_clear_metrics(category: str | None = None):
    """Clear performance metrics"""
    rag_logger = get_app_state().rag_logger

    try:
        if category:
            if category in rag_logger.metrics:
                rag_logger.metrics[category].clear()
                return {
                    "ok": True,
                    "message": f"Cleared metrics for category '{category}'",
                }
            else:
                return error_response(ErrorCode.NOT_FOUND, f"Category '{category}' not found", status_code=404)
        else:
            rag_logger.metrics.clear()
            return {"ok": True, "message": "All metrics cleared"}
    except Exception as e:
        logger.exception("Unexpected error in /logging/metrics/clear")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/logging/system")
def api_get_system_info():
    """Get current system information"""
    rag_logger = get_app_state().rag_logger
    return rag_logger.get_system_info()
