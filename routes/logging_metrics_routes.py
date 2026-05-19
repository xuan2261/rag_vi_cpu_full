"""
Logging configuration and metrics API endpoints.
"""

import logging

from fastapi import APIRouter, Depends

from core.auth import require_admin
from core.responses import error_response, ErrorCode
from .state import get_app_state

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Logging"], dependencies=[Depends(require_admin)])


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
def api_update_logging_config(config_updates: dict):
    """Update logging configuration"""
    rag_logger = get_app_state().rag_logger

    try:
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
