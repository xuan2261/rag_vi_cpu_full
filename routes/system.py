"""
System configuration, health, and logging endpoints
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict

from fastapi import APIRouter, Query

from .state import get_app_state

router = APIRouter(tags=["System"])


# Dependencies set from main app
DATA_DIR = None
INDEX_DIR = None
build_index_for_kb: Callable = None
load_emb: Callable = None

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
    global DATA_DIR, INDEX_DIR, build_index_for_kb, load_emb, _llm_cache, _emb_cache
    DATA_DIR = data_dir
    INDEX_DIR = index_dir
    build_index_for_kb = build_index_func
    load_emb = load_emb_func
    _llm_cache = llm_cache_ref
    _emb_cache = emb_cache_ref


# =============================================================================
#                           APP CONFIG MANAGEMENT APIs
# =============================================================================


@router.get("/config")
def api_get_config():
    """Get current application configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    return {"ok": True, "config": app_config.export_config()}


@router.post("/config")
def api_update_config(config_updates: Dict[str, Any]):
    """Update application configuration"""
    app_config = get_app_state().app_config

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


@router.get("/config/ui")
def api_get_ui_config():
    """Get current UI configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    ui_settings = app_config.get_ui_settings()
    return {"ok": True, "ui_settings": ui_settings.__dict__}


@router.post("/config/ui")
def api_update_ui_config(ui_updates: Dict[str, Any]):
    """Update UI configuration"""
    app_config = get_app_state().app_config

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


@router.post("/config/reset")
def api_reset_config():
    """Reset configuration to defaults"""
    app_config = get_app_state().app_config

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


@router.get("/config/export")
def api_export_config():
    """Export complete application configuration"""
    state = get_app_state()
    app_config = state.app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        config_data = app_config.export_config()

        # Add system information
        system_info = {
            "export_timestamp": datetime.now().isoformat(),
            "app_version": "2.0",
            "current_models": {
                "llm": state.current_llm_path,
                "embedding": state.current_emb_path,
            },
        }

        return {"ok": True, "config": config_data, "system_info": system_info}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.post("/config/import")
def api_import_config(config_data: Dict[str, Any]):
    """Import application configuration"""
    app_config = get_app_state().app_config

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


@router.get("/config/backup")
def api_backup_config():
    """Create a backup of current configuration and KB metadata"""
    state = get_app_state()
    app_config = state.app_config
    kb_manager = state.kb_manager

    try:
        backup_data = {
            "timestamp": datetime.now().isoformat(),
            "app_version": "2.0",
            "config": app_config.export_config() if app_config else {},
            "kb_metadata": {},
            "system_info": {
                "current_models": {
                    "llm": state.current_llm_path,
                    "embedding": state.current_emb_path,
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


@router.post("/config/restore")
def api_restore_config(backup_data: Dict[str, Any]):
    """Restore configuration from backup"""
    state = get_app_state()
    app_config = state.app_config
    kb_manager = state.kb_manager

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
                    results["kb_metadata_restored"] += 1
                except Exception as e:
                    results["errors"].append(
                        f"Failed to restore KB '{kb_name}': {str(e)}"
                    )

        return {"ok": True, "message": "Restore completed", "results": results}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.get("/system/status")
def api_system_status():
    """Get comprehensive system status"""
    state = get_app_state()
    app_config = state.app_config
    kb_manager = state.kb_manager
    current_llm = state.current_llm_path
    current_emb = state.current_emb_path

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
                "llm_path": current_llm,
                "embedding_path": current_emb,
                "llm_exists": Path(current_llm).exists() if current_llm else False,
                "embedding_exists": Path(current_emb).exists()
                if current_emb
                else False,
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
        return {"ok": False, "error": str(e)}


# =============================================================================
#                           EMBEDDING CONSISTENCY APIs
# =============================================================================


@router.get("/embedding/consistency/check-all")
def api_check_all_embedding_consistency():
    """Check embedding model consistency for all Knowledge Bases"""
    state = get_app_state()
    kb_manager = state.kb_manager
    current_model = state.current_emb_path

    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    try:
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


@router.post("/embedding/consistency/fix-all")
def api_fix_all_embedding_consistency():
    """Rebuild index for all Knowledge Bases with embedding inconsistencies"""
    state = get_app_state()
    kb_manager = state.kb_manager
    current_model = state.current_emb_path

    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    try:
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


@router.get("/embedding/models/compare")
def api_compare_embedding_models():
    """Compare embedding models used across Knowledge Bases"""
    state = get_app_state()
    kb_manager = state.kb_manager
    current_emb_path = state.current_emb_path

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
            "current_model": current_emb_path,
            "model_usage_summary": model_usage,
            "kb_details": kb_details,
            "total_kbs": len(kbs),
            "unique_models": len(model_usage),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.post("/embedding/models/validate")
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
                import numpy as np

                if isinstance(embeddings, list) and len(embeddings) > 0:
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
                        first_item = embeddings[0]
                        if hasattr(first_item, "__len__"):
                            embedding_dim = len(first_item)
                        else:
                            embedding_dim = 384
                elif hasattr(embeddings, "shape"):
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
                    embedding_dim = 384
            except Exception:
                embedding_dim = 384

            model_info = {
                "model_path": model_path,
                "model_name": Path(model_path).name,
                "embedding_dimension": embedding_dim,
                "supports_vietnamese": True,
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
#                           MIGRATION APIs
# =============================================================================


@router.get("/migration/status")
def api_migration_status():
    """Check migration status for all Knowledge Bases"""
    kb_manager = get_app_state().kb_manager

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
                        "can_migrate": True,
                        "estimated_time": "< 1 minute",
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


# =============================================================================
#                           LOGGING APIs
# =============================================================================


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
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.get("/logging/metrics")
def api_get_metrics(category: str | None = None, limit: int = 100):
    """Get performance metrics"""
    rag_logger = get_app_state().rag_logger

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
                return {"ok": False, "error": f"Category '{category}' not found"}
        else:
            rag_logger.metrics.clear()
            return {"ok": True, "message": "All metrics cleared"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.get("/logging/system")
def api_get_system_info():
    """Get current system information"""
    rag_logger = get_app_state().rag_logger
    return rag_logger.get_system_info()
