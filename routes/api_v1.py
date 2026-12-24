"""
API v1 Router

Provides versioned API endpoints under /api/v1/ prefix.
This allows for future API versioning while maintaining backward compatibility.
"""

import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Query

from core.auth import require_admin
from core.health import HealthChecker, get_metrics, get_system_info
from core.responses import (
    ErrorCode,
    error_response,
    paginate,
    success_response,
)

router = APIRouter(prefix="/api/v1", tags=["API v1"])

# Only lightweight probe endpoints (/health/live, /health/ready) stay public.
# Full health exposes local paths and is admin-gated with the rest of API v1.
ADMIN_DEP = [Depends(require_admin)]

logger = logging.getLogger(__name__)

# Health checker instance
_health_checker = HealthChecker(version="2.0")

# Dependencies (set from main app)
_app_state_getter = None
_kb_manager = None
_data_dir = None
_index_dir = None


def init_api_v1_dependencies(
    app_state_getter=None,
    data_dir: Path = None,
    index_dir: Path = None,
):
    """Initialize API v1 dependencies"""
    global _app_state_getter, _data_dir, _index_dir
    _app_state_getter = app_state_getter
    _data_dir = data_dir
    _index_dir = index_dir


def get_state():
    """Get app state safely"""
    if _app_state_getter:
        return _app_state_getter()
    return None


# =============================================================================
#                           HEALTH & STATUS ENDPOINTS
# =============================================================================


def _check_llm_server_ready() -> bool:
    """Return True when cached llama-server client is healthy (or LLM loaded)."""
    from core.model_initializer import get_cached_llm, is_llm_loaded

    cached = get_cached_llm()
    if cached is not None:
        health_fn = getattr(cached, "health_check", None)
        if callable(health_fn):
            try:
                return bool(health_fn())
            except Exception:
                return False
        return True
    return is_llm_loaded()


@router.get("/health", dependencies=ADMIN_DEP)
async def health_check():
    """
    Comprehensive health check endpoint.

    Returns detailed status of all system components.
    """
    from core.llama_server_client import is_server_url

    state = get_state()

    def check_llm():
        if state and state.current_llm_path:
            if is_server_url(state.current_llm_path):
                if _check_llm_server_ready():
                    return {
                        "status": "healthy",
                        "details": {"backend": "llama_server", "url": state.current_llm_path},
                    }
                return {"status": "unhealthy", "message": "llama-server not healthy"}
            path = Path(state.current_llm_path)
            if path.exists():
                return {"status": "healthy", "details": {"path": str(path)}}
        return {"status": "unhealthy", "message": "LLM not loaded"}

    def check_embedding():
        if state and state.current_emb_path:
            path = Path(state.current_emb_path)
            if path.exists():
                return {"status": "healthy", "details": {"path": str(path)}}
        return {"status": "unhealthy", "message": "Embedding model not loaded"}

    def check_kb_manager():
        if state and state.kb_manager:
            try:
                kbs = state.kb_manager.list_kbs()
                return {
                    "status": "healthy",
                    "details": {"kb_count": len(kbs)},
                }
            except Exception as e:
                return {"status": "degraded", "message": str(e)}
        return {"status": "unhealthy", "message": "KB Manager not available"}

    def check_storage():
        if _data_dir and _data_dir.exists():
            if _index_dir and _index_dir.exists():
                return {"status": "healthy"}
        return {"status": "unhealthy", "message": "Storage directories not found"}

    component_checks = {
        "llm": check_llm,
        "embedding": check_embedding,
        "kb_manager": check_kb_manager,
        "storage": check_storage,
    }

    health_result = _health_checker.full_health_check(component_checks)

    return success_response(health_result.model_dump())


@router.get("/health/live")
async def liveness_probe():
    """
    Kubernetes liveness probe.

    Simple check that the service is running.
    """
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@router.get("/health/ready")
async def readiness_probe():
    """
    Kubernetes readiness probe.

    Checks if the service is ready to accept requests.
    """
    from core.llama_server_client import is_server_url

    state = get_state()

    ready = True
    reasons = []

    if not state:
        ready = False
        reasons.append("App state not initialized")
    else:
        llm_path = state.current_llm_path
        if not llm_path:
            ready = False
            reasons.append("LLM not loaded")
        elif is_server_url(llm_path):
            if not _check_llm_server_ready():
                ready = False
                reasons.append("llama-server not healthy")
        elif not Path(llm_path).exists():
            ready = False
            reasons.append("LLM model file not found")

        emb_path = state.current_emb_path
        if not emb_path:
            ready = False
            reasons.append("Embedding model not loaded")
        elif not Path(emb_path).exists():
            ready = False
            reasons.append("Embedding model path not found")

    if ready:
        return {"status": "ready", "timestamp": datetime.now().isoformat()}
    else:
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "reasons": reasons,
                "timestamp": datetime.now().isoformat(),
            },
        )


@router.get("/status", dependencies=ADMIN_DEP)
async def system_status():
    """Get comprehensive system status"""
    state = get_state()

    status_data = {
        "timestamp": datetime.now().isoformat(),
        "version": "2.0",
        "system": get_system_info(),
        "models": {
            "llm": state.current_llm_path if state else None,
            "embedding": state.current_emb_path if state else None,
        },
    }

    if state and state.kb_manager:
        try:
            status_data["knowledge_bases"] = state.kb_manager.get_statistics()
        except Exception:
            logger.debug("Non-critical: failed to get KB statistics for status", exc_info=True)

    return success_response(status_data)


# =============================================================================
#                           METRICS ENDPOINT
# =============================================================================


@router.get("/metrics", dependencies=ADMIN_DEP)
async def prometheus_metrics():
    """
    Prometheus-compatible metrics endpoint.

    Returns metrics in Prometheus text format.
    """
    from fastapi.responses import PlainTextResponse

    metrics = get_metrics()

    # Add system metrics
    system_info = get_system_info()
    if "cpu" in system_info:
        metrics.set_gauge("rag_cpu_percent", system_info["cpu"]["percent"])
    if "memory" in system_info:
        metrics.set_gauge("rag_memory_percent", system_info["memory"]["used_percent"])
    if "process" in system_info:
        metrics.set_gauge("rag_process_memory_mb", system_info["process"]["memory_mb"])

    return PlainTextResponse(
        content=metrics.get_metrics_text(),
        media_type="text/plain",
    )


@router.get("/metrics/json", dependencies=ADMIN_DEP)
async def metrics_json():
    """Get metrics in JSON format"""
    metrics = get_metrics()
    return success_response(metrics.get_metrics_dict())


# =============================================================================
#                           KNOWLEDGE BASES (with pagination)
# =============================================================================


@router.get("/knowledge-bases", dependencies=ADMIN_DEP)
async def list_knowledge_bases(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search filter"),
):
    """
    List all knowledge bases with pagination.
    """
    state = get_state()

    if not state or not state.kb_manager:
        return error_response(
            ErrorCode.SERVICE_UNAVAILABLE,
            "KB Manager not available",
            status_code=503,
        )

    try:
        kbs = state.kb_manager.list_kbs()

        # Apply search filter
        if search:
            search_lower = search.lower()
            kbs = [kb for kb in kbs if search_lower in kb.lower()]

        # Get detailed info for each KB
        kb_list = []
        for kb_name in kbs:
            kb_info = state.kb_manager.get_kb_info(kb_name)
            if kb_info:
                kb_list.append(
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
                    }
                )
            else:
                kb_list.append(
                    {
                        "name": kb_name,
                        "display_name": kb_name,
                        "description": "",
                        "has_index": False,
                        "document_count": 0,
                        "total_chunks": 0,
                    }
                )

        return paginate(kb_list, page=page, page_size=page_size)

    except Exception:
        logger.exception("Error listing knowledge bases")
        return error_response(ErrorCode.INTERNAL_ERROR, "Failed to list knowledge bases", status_code=500)


@router.get("/knowledge-bases/{kb_name}", dependencies=ADMIN_DEP)
async def get_knowledge_base(kb_name: str):
    """Get detailed information about a specific knowledge base"""
    state = get_state()

    if not state or not state.kb_manager:
        return error_response(
            ErrorCode.SERVICE_UNAVAILABLE,
            "KB Manager not available",
            status_code=503,
        )

    kb_info = state.kb_manager.get_kb_info(kb_name)
    if not kb_info:
        return error_response(
            ErrorCode.KB_NOT_FOUND,
            f"Knowledge base '{kb_name}' not found",
            status_code=404,
        )

    return success_response(kb_info)


@router.get("/knowledge-bases/{kb_name}/documents", dependencies=ADMIN_DEP)
async def list_kb_documents(
    kb_name: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List documents in a knowledge base with pagination"""
    state = get_state()

    if not state or not state.kb_manager:
        return error_response(
            ErrorCode.SERVICE_UNAVAILABLE,
            "KB Manager not available",
            status_code=503,
        )

    # Check KB exists
    if not state.kb_manager.kb_exists(kb_name):
        return error_response(
            ErrorCode.KB_NOT_FOUND,
            f"Knowledge base '{kb_name}' not found",
            status_code=404,
        )

    try:
        # Get documents (this function should be available from main app)
        from routes.knowledge_base import load_docs_for_kb

        docs = load_docs_for_kb(kb_name)

        doc_list = []
        for doc in docs:
            file_path = Path(doc["path"])
            doc_list.append(
                {
                    "path": doc["path"],
                    "filename": file_path.name,
                    "size_bytes": file_path.stat().st_size if file_path.exists() else 0,
                    "text_length": len(doc["text"]),
                }
            )

        return paginate(doc_list, page=page, page_size=page_size)

    except Exception:
        logger.exception("Error listing documents")
        return error_response(ErrorCode.INTERNAL_ERROR, "Failed to list documents", status_code=500)


# =============================================================================
#                           INFO ENDPOINT
# =============================================================================


@router.get("/dashboard/summary", dependencies=ADMIN_DEP)
async def dashboard_summary():
    """
    Get dashboard summary data.

    Returns aggregated statistics for frontend dashboard:
    - System health status
    - Knowledge base statistics
    - Model status
    - Recent activity metrics
    """
    state = get_state()
    system_info = get_system_info()

    summary = {
        "timestamp": datetime.now().isoformat(),
        "system": {
            "status": "healthy",
            "cpu_percent": system_info.get("cpu", {}).get("percent", 0),
            "memory_percent": system_info.get("memory", {}).get("used_percent", 0),
            "memory_available_mb": (
                system_info.get("memory", {}).get("available_mb")
                if system_info.get("memory", {}).get("available_mb") is not None
                else round(system_info.get("memory", {}).get("available_gb", 0) * 1024, 1)
            ),
        },
        "models": {
            "llm_loaded": bool(state and state.current_llm_path),
            "llm_name": Path(state.current_llm_path).name
            if state and state.current_llm_path
            else None,
            "embedding_loaded": bool(state and state.current_emb_path),
            "embedding_name": Path(state.current_emb_path).name
            if state and state.current_emb_path
            else None,
        },
        "knowledge_bases": {
            "total_count": 0,
            "indexed_count": 0,
            "total_documents": 0,
            "total_chunks": 0,
        },
        "activity": {
            "queries_today": 0,
            "avg_response_time": 0,
        },
    }

    # Get KB statistics
    if state and state.kb_manager:
        try:
            kbs = state.kb_manager.list_kbs()
            summary["knowledge_bases"]["total_count"] = len(kbs)

            indexed_count = 0
            total_docs = 0
            total_chunks = 0

            for kb_name in kbs:
                kb_info = state.kb_manager.get_kb_info(kb_name)
                if kb_info:
                    if kb_info.get("has_index", False):
                        indexed_count += 1
                    total_docs += kb_info.get("document_count", 0)
                    total_chunks += kb_info.get("metadata", {}).get("total_chunks", 0)

            summary["knowledge_bases"]["indexed_count"] = indexed_count
            summary["knowledge_bases"]["total_documents"] = total_docs
            summary["knowledge_bases"]["total_chunks"] = total_chunks
        except Exception:
            logger.debug("Non-critical: failed to get KB statistics for dashboard", exc_info=True)

    # Get activity statistics from analytics store
    try:
        from routes.analytics import get_analytics_store

        analytics_store = get_analytics_store()
        today = datetime.now().strftime("%Y-%m-%d")
        queries_today = [
            q for q in analytics_store if q.get("timestamp", "").startswith(today)
        ]
        summary["activity"]["queries_today"] = len(queries_today)

        if queries_today:
            total_time = sum(q.get("response_time", 0) for q in queries_today)
            summary["activity"]["avg_response_time"] = round(
                total_time / len(queries_today), 2
            )
    except Exception:
        logger.debug("Non-critical: failed to get analytics for dashboard", exc_info=True)

    # Determine overall system status
    if not summary["models"]["llm_loaded"] or not summary["models"]["embedding_loaded"]:
        summary["system"]["status"] = "degraded"
    elif (
        summary["system"]["cpu_percent"] > 90
        or summary["system"]["memory_percent"] > 90
    ):
        summary["system"]["status"] = "warning"

    return success_response(summary)


@router.get("/info", dependencies=ADMIN_DEP)
async def api_info():
    """Get API version and capabilities information"""
    return success_response(
        {
            "api_version": "v1",
            "app_version": "2.0",
            "capabilities": [
                "rag_query",
                "streaming",
                "multi_kb",
                "hybrid_search",
                "reranking",
                "caching",
            ],
            "endpoints": {
                "health": "/api/v1/health",
                "metrics": "/api/v1/metrics",
                "knowledge_bases": "/api/v1/knowledge-bases",
                "status": "/api/v1/status",
                "dashboard": "/api/v1/dashboard/summary",
                "cache": "/api/v1/cache/stats",
            },
        }
    )


# =============================================================================
#                           ANALYTICS STATS (Step 6.5)
# =============================================================================


@router.get("/analytics/stats", dependencies=ADMIN_DEP)
async def get_analytics_stats():
    """Get internal analytics buffer statistics. Admin only."""
    try:
        from routes.analytics import get_analytics_buffer
        buf = get_analytics_buffer()
        return success_response(buf.get_stats())
    except Exception:
        logger.exception("Error getting analytics stats")
        return error_response(ErrorCode.INTERNAL_ERROR, "Failed to get analytics stats", status_code=500)


# =============================================================================
#                           CACHE MANAGEMENT
# =============================================================================

# Rate limiting for cache clear (simple in-memory tracking)
_cache_clear_last_call = 0
_cache_clear_lock = threading.Lock()  # Thread-safe rate limiting
_CACHE_CLEAR_COOLDOWN = 60  # seconds between cache clears


@router.get("/cache/stats", dependencies=ADMIN_DEP)
async def get_cache_stats():
    """Get cache statistics including hit rate, entry counts, and invalidations for all cache layers."""
    try:
        from core.cache import get_all_cache_stats
        stats = get_all_cache_stats()
        return success_response(stats)
    except Exception:
        logger.exception("Error getting cache stats")
        return error_response(ErrorCode.INTERNAL_ERROR, "Failed to get cache stats", status_code=500)


@router.post("/cache/clear", dependencies=ADMIN_DEP)
async def clear_cache():
    """Clear all cached responses. Rate limited to prevent DoS."""
    import time
    global _cache_clear_last_call

    # Thread-safe rate limiting check
    with _cache_clear_lock:
        now = time.time()
        if now - _cache_clear_last_call < _CACHE_CLEAR_COOLDOWN:
            remaining = int(_CACHE_CLEAR_COOLDOWN - (now - _cache_clear_last_call))
            return error_response(
                ErrorCode.RATE_LIMITED,
                f"Cache clear rate limited. Try again in {remaining}s",
                status_code=429,
            )

        try:
            from core.cache import get_cache
            cache = get_cache()
            cache.invalidate_all()
            _cache_clear_last_call = now
            return success_response({"message": "Cache cleared successfully"})
        except Exception:
            logger.exception("Failed to clear cache")
            return error_response(ErrorCode.INTERNAL_ERROR, "Failed to clear cache", status_code=500)
