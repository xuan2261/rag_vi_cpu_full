"""
System status and dependency initialization endpoints.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Callable

from fastapi import APIRouter, Depends

from core.auth import require_admin
from core.responses import error_response, ErrorCode
from .state import get_app_state

logger = logging.getLogger(__name__)

_ADMIN = [Depends(require_admin)]
router = APIRouter(tags=["System"], dependencies=_ADMIN)

# Dependencies set from main app
DATA_DIR = None
INDEX_DIR = None

# Cache references
_llm_cache = None
_emb_cache = None


def init_system_dependencies(
    data_dir: Path,
    index_dir: Path,
    build_index_func: Callable,
    load_emb_func: Callable,
    llm_cache_ref=None,
    emb_cache_ref=None,
):
    """Initialize system dependencies from main app"""
    global DATA_DIR, INDEX_DIR, _llm_cache, _emb_cache
    DATA_DIR = data_dir
    INDEX_DIR = index_dir
    _llm_cache = llm_cache_ref
    _emb_cache = emb_cache_ref

    # Forward to embedding routes
    from .embedding_migration_routes import init_embedding_dependencies
    init_embedding_dependencies(
        load_emb_func=load_emb_func,
        build_index_func=build_index_func,
    )


@router.get("/system/status")
def api_system_status():
    """Get comprehensive system status"""
    state = get_app_state()
    app_config = state.app_config
    kb_manager = state.kb_manager
    current_llm = state.current_llm_path
    current_emb = state.current_emb_path

    try:
        from core.llama_server_client import is_server_url

        if current_llm and is_server_url(current_llm):
            from core.model_initializer import get_cached_llm, is_llm_loaded

            cached_llm = get_cached_llm()
            if cached_llm is not None:
                health_fn = getattr(cached_llm, "health_check", None)
                if callable(health_fn):
                    try:
                        llm_exists = bool(health_fn())
                    except Exception:
                        llm_exists = False
                else:
                    llm_exists = True
            else:
                llm_exists = is_llm_loaded()
        else:
            llm_exists = Path(current_llm).exists() if current_llm else False

        status = {
            "timestamp": datetime.now().isoformat(),
            "app_version": "2.0",
            "components": {
                "app_config": app_config is not None,
                "kb_manager": kb_manager is not None,
                "llm_loaded": bool(_llm_cache()) if callable(_llm_cache) else (_llm_cache is not None),
                "embedding_loaded": bool(_emb_cache()) if callable(_emb_cache) else (_emb_cache is not None),
            },
            "models": {
                "llm_path": current_llm,
                "embedding_path": current_emb,
                "llm_exists": llm_exists,
                "embedding_exists": Path(current_emb).exists()
                if current_emb
                else False,
            },
            "storage": {
                "data_dir": str(DATA_DIR) if DATA_DIR else None,
                "index_dir": str(INDEX_DIR) if INDEX_DIR else None,
                "data_dir_exists": DATA_DIR.exists() if DATA_DIR else False,
                "index_dir_exists": INDEX_DIR.exists() if INDEX_DIR else False,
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
        logger.exception("Unexpected error in /system/status")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)
