"""
Embedding consistency check, fix, compare, validate and migration status endpoints.
"""

import logging
from pathlib import Path
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, Query

from core.auth import require_admin
from core.responses import error_response, ErrorCode
from .state import get_app_state

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Embedding & Migration"])
_ADMIN = [Depends(require_admin)]

# Dependencies set from main app
load_emb: Callable = None
build_index_for_kb: Callable = None


def init_embedding_dependencies(
    load_emb_func: Callable,
    build_index_func: Callable,
):
    """Initialize embedding route dependencies from main app"""
    global load_emb, build_index_for_kb
    load_emb = load_emb_func
    build_index_for_kb = build_index_func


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
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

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
        logger.exception("Unexpected error in /embedding/consistency/check-all")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.post("/embedding/consistency/fix-all", dependencies=_ADMIN)
def api_fix_all_embedding_consistency():
    """Rebuild index for all Knowledge Bases with embedding inconsistencies"""
    state = get_app_state()
    kb_manager = state.kb_manager
    current_model = state.current_emb_path

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

    try:
        kbs = kb_manager.list_kbs()

        inconsistent_kbs = []
        rebuild_results = {}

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

        for kb_name in inconsistent_kbs:
            try:
                chunks_count = build_index_for_kb(kb_name)
                rebuild_results[kb_name] = {
                    "success": True,
                    "chunks": chunks_count,
                    "message": f"Successfully rebuilt with {chunks_count} chunks",
                }
            except Exception as rebuild_err:
                logger.warning("Failed to rebuild KB '%s': %s", kb_name, rebuild_err)
                rebuild_results[kb_name] = {
                    "success": False,
                    "error": str(rebuild_err),
                    "message": f"Failed to rebuild: {str(rebuild_err)}",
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
        logger.exception("Unexpected error in /embedding/consistency/fix-all")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/embedding/models/compare")
def api_compare_embedding_models():
    """Compare embedding models used across Knowledge Bases"""
    state = get_app_state()
    kb_manager = state.kb_manager
    current_emb_path = state.current_emb_path

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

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
        logger.exception("Unexpected error in /embedding/models/compare")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.post("/embedding/models/validate", dependencies=_ADMIN)
def api_validate_embedding_model(model_path: str = Query(...)):
    """Validate an embedding model before switching"""
    try:
        # Phase 01 Cycle 13 — restrict model_path under EMBEDDING_MODELS_DIR.
        from routes.models import _validate_model_path, EMBEDDING_MODELS_DIR
        try:
            resolved = _validate_model_path(model_path, EMBEDDING_MODELS_DIR, "EMBEDDING")
        except HTTPException:
            raise
        if not resolved.exists():
            return error_response(
                ErrorCode.NOT_FOUND,
                "Model file not found",
                status_code=404,
            )
        model_path = str(resolved)

        try:
            test_model = load_emb(model_path)

            test_texts = ["Test sentence for validation", "Câu thử nghiệm tiếng Việt"]
            embeddings = test_model.encode(test_texts, normalize_embeddings=True)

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
            logger.warning("Model validation failed: %s", e)
            return error_response(
                ErrorCode.VALIDATION_ERROR,
                f"Failed to load or test model: {str(e)}",
                status_code=400,
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error in /embedding/models/validate")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


# =============================================================================
#                           MIGRATION APIs
# =============================================================================


@router.get("/migration/status")
def api_migration_status():
    """Check migration status for all Knowledge Bases"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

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
        logger.exception("Unexpected error in /migration/status")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)
