"""
Knowledge Base management endpoints
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Callable, List

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field, ConfigDict

from core.auth import require_admin
from core.kb_pkg.models import GO_LIVE_MIN_SAMPLE_QUERIES
from core.kb_sample_generator import generate_sample_queries
from core.responses import error_response, ErrorCode
from core.upload_safety import save_upload_safely
from .state import get_app_state

logger = logging.getLogger(__name__)

_ADMIN = [Depends(require_admin)]
# Router-level admin removed: GET /kbs is a public list-read (the chat UI calls
# it with no token). Every other route re-applies dependencies=_ADMIN per-route,
# including sensitive GETs — see tests/test_auth_route_enumeration.py.
router = APIRouter(tags=["Knowledge Base"])

from .background_rebuild import submit_rebuild, rebuild_status


def _strict_mode() -> str:
    from core.config_values import get_config
    mode = get_config().STRICT_CONFIG_SCHEMA
    if mode == "warn":
        return "ignore"
    return "forbid"


# These will be set from main app
DATA_DIR = None
list_kbs: Callable = None
load_docs_for_kb: Callable = None
build_index_for_kb: Callable = None


def init_kb_dependencies(
    data_dir: Path,
    list_kbs_func: Callable,
    load_docs_func: Callable,
    build_index_func: Callable,
):
    """Initialize KB dependencies from main app"""
    global DATA_DIR, list_kbs, load_docs_for_kb, build_index_for_kb
    DATA_DIR = data_dir
    list_kbs = list_kbs_func
    load_docs_for_kb = load_docs_func
    build_index_for_kb = build_index_func


class CreateKBRequest(BaseModel):
    name: str = Field(..., max_length=128)
    display_name: str = Field("", max_length=256)
    description: str = Field("", max_length=2000)

    model_config = ConfigDict(extra=_strict_mode())


class SampleQueriesRequest(BaseModel):
    sample_queries: List[str] = Field(default_factory=list, max_length=50)

    model_config = ConfigDict(extra=_strict_mode())


@router.get("/kbs")
def api_kbs():
    """Get list of all Knowledge Bases with basic info"""
    kb_manager = get_app_state().kb_manager
    kbs_list = list_kbs()
    kbs_info = []

    for kb_name in kbs_list:
        if kb_manager is not None:
            kb_info = kb_manager.get_kb_info(kb_name)
            if kb_info:
                kbs_info.append(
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
                        "structure_version": kb_info.get("structure_version", "1.0"),
                        "last_updated": kb_info.get("metadata", {}).get(
                            "updated_at", ""
                        ),
                    }
                )
            else:
                kbs_info.append(
                    {
                        "name": kb_name,
                        "display_name": kb_name,
                        "description": "",
                        "has_index": False,
                        "document_count": 0,
                        "total_chunks": 0,
                        "structure_version": "1.0",
                        "last_updated": "",
                    }
                )
        else:
            kbs_info.append(
                {
                    "name": kb_name,
                    "display_name": kb_name,
                    "description": "",
                    "has_index": False,
                    "document_count": 0,
                    "total_chunks": 0,
                    "structure_version": "1.0",
                    "last_updated": "",
                }
            )

    return {"kbs": kbs_list, "kbs_info": kbs_info}


@router.get("/kbs/descriptor-status", dependencies=_ADMIN)
def api_descriptor_status():
    """Get status of all descriptors, including whether they are stale (admin only)."""
    kb_manager = get_app_state().kb_manager
    if kb_manager is None:
        return error_response(
            ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503
        )
    return {"ok": True, "status": kb_manager.descriptor_status()}


@router.get("/kbs/{kb_name}", dependencies=_ADMIN)
def api_get_kb_info(kb_name: str):
    """Get detailed information about a specific Knowledge Base"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

    kb_info = kb_manager.get_kb_info(kb_name)
    if kb_info is None:
        return error_response(ErrorCode.NOT_FOUND, f"Knowledge Base '{kb_name}' not found", status_code=404)

    return {"ok": True, "kb_info": kb_info}


@router.post("/kbs", dependencies=_ADMIN)
def api_create_kb(req: CreateKBRequest):
    """Create a new Knowledge Base"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

    # Validate KB name
    if not req.name or not req.name.replace("_", "").replace("-", "").isalnum():
        return error_response(
            ErrorCode.VALIDATION_ERROR,
            "Invalid KB name. Use only alphanumeric characters, hyphens, and underscores.",
            status_code=400,
        )

    if req.name in ["default", "admin", "system"]:
        return error_response(ErrorCode.VALIDATION_ERROR, "Reserved KB name", status_code=400)

    success = kb_manager.create_kb(
        kb_name=req.name,
        display_name=req.display_name or req.name,
        description=req.description,
    )

    if success:
        return {
            "ok": True,
            "message": f"Knowledge Base '{req.name}' created successfully",
        }
    else:
        return error_response(ErrorCode.INTERNAL_ERROR, f"Failed to create Knowledge Base '{req.name}'", status_code=500)


@router.delete("/kbs/{kb_name}", dependencies=_ADMIN)
def api_delete_kb(kb_name: str, force: bool = Query(False)):
    """Delete a Knowledge Base"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

    success = kb_manager.delete_kb(kb_name, force=force)

    if success:
        return {
            "ok": True,
            "message": f"Knowledge Base '{kb_name}' deleted successfully",
        }
    else:
        return error_response(ErrorCode.INTERNAL_ERROR, f"Failed to delete Knowledge Base '{kb_name}'", status_code=500)


@router.post("/build-index", status_code=202, dependencies=_ADMIN)
def api_build_index(kb: str = Query("default")):
    """Schedule a background index rebuild. Returns 202 immediately; poll
    /build-index/status?kb=... for progress. Per-kb_name single-flight."""
    submit_rebuild(kb, build_index_for_kb)
    return rebuild_status(kb)


@router.get("/build-index/status", dependencies=_ADMIN)
def api_build_index_status(kb: str = Query("default")):
    """Poll the status of a background index rebuild for a KB."""
    return rebuild_status(kb)


@router.get("/kbs/{kb_name}/consistency", dependencies=_ADMIN)
def api_check_kb_consistency(kb_name: str):
    """Check embedding model consistency for a Knowledge Base"""
    state = get_app_state()
    kb_manager = state.kb_manager
    current_emb_path = state.current_emb_path

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

    consistency_check = kb_manager.check_embedding_consistency(
        kb_name, current_emb_path
    )
    return {"ok": True, "consistency_check": consistency_check}


@router.post("/kbs/{kb_name}/migrate", dependencies=_ADMIN)
def api_migrate_kb(kb_name: str):
    """Migrate Knowledge Base from legacy structure to new structure"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

    if not kb_manager.is_legacy_structure(kb_name):
        return error_response(
            ErrorCode.VALIDATION_ERROR,
            f"KB '{kb_name}' is already using new structure or doesn't exist",
            status_code=400,
        )

    success = kb_manager.migrate_legacy_kb(kb_name)

    if success:
        return {
            "ok": True,
            "message": f"Successfully migrated KB '{kb_name}' to new structure",
        }
    else:
        return error_response(ErrorCode.INTERNAL_ERROR, f"Failed to migrate KB '{kb_name}'", status_code=500)


@router.post("/kbs/migrate-all", dependencies=_ADMIN)
def api_migrate_all_kbs():
    """Migrate all Knowledge Bases from legacy structure to new structure"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

    results = kb_manager.auto_migrate_all_legacy()

    success_count = sum(1 for success in results.values() if success)
    total_count = len(results)

    return {
        "ok": True,
        "message": f"Migration completed: {success_count}/{total_count} KBs migrated successfully",
        "results": results,
    }


@router.get("/kbs/statistics", dependencies=_ADMIN)
def api_get_kb_statistics():
    """Get overall statistics for all Knowledge Bases"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)

    stats = kb_manager.get_statistics()
    return {"ok": True, "statistics": stats}


# =============================================================================
#                        KB AUTO-ROUTING DESCRIPTOR APIs
# =============================================================================


@router.post("/kbs/{kb_name}/generate-samples", dependencies=_ADMIN)
def api_generate_kb_samples(kb_name: str, n: int = Query(15, ge=1, le=30)):
    """Generate candidate sample queries for a KB using the local LLM."""
    state = get_app_state()
    kb_manager = state.kb_manager
    if kb_manager is None:
        return error_response(
            ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503
        )
    if not kb_manager.kb_exists(kb_name):
        return error_response(
            ErrorCode.KB_NOT_FOUND,
            f"Knowledge Base '{kb_name}' not found",
            status_code=404,
        )
    if state.llm_loader is None:
        return error_response(
            ErrorCode.SERVICE_UNAVAILABLE,
            "LLM loader not initialized",
            status_code=503,
        )

    kb_info = kb_manager.get_kb_info(kb_name) or {}
    display_name = kb_info.get("metadata", {}).get("display_name", kb_name)
    descriptor = kb_manager.get_descriptor(kb_name) or {}
    existing = descriptor.get("sample_queries") or []

    if load_docs_for_kb is None:
        return error_response(
            ErrorCode.SERVICE_UNAVAILABLE,
            "KB document loader not initialized",
            status_code=503,
        )
    try:
        docs = load_docs_for_kb(kb_name) or []
    except FileNotFoundError as e:
        return error_response(ErrorCode.NOT_FOUND, str(e), status_code=404)
    except Exception:
        logger.exception("Failed to load docs for KB %s", kb_name)
        return error_response(
            ErrorCode.INTERNAL_ERROR,
            "Failed to load KB documents",
            status_code=500,
        )

    llm = state.llm_loader(state.current_llm_path or None)
    result = generate_sample_queries(
        kb_name=kb_name,
        kb_display_name=display_name,
        docs=docs,
        llm=llm,
        existing_samples=existing,
        n=n,
    )
    return {"ok": True, **result}


@router.post("/kbs/{kb_name}/sample-queries", dependencies=_ADMIN)
def api_set_kb_sample_queries(kb_name: str, req: SampleQueriesRequest):
    """Persist admin-approved sample queries; toggles go_live by threshold."""
    if not req.sample_queries:
        return error_response(
            ErrorCode.VALIDATION_ERROR,
            "sample_queries cannot be empty",
            status_code=400,
        )
    kb_manager = get_app_state().kb_manager
    if kb_manager is None:
        return error_response(
            ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503
        )
    if not kb_manager.kb_exists(kb_name):
        return error_response(
            ErrorCode.KB_NOT_FOUND,
            f"Knowledge Base '{kb_name}' not found",
            status_code=404,
        )

    new_go_live = len(req.sample_queries) >= GO_LIVE_MIN_SAMPLE_QUERIES
    success = kb_manager.set_sample_queries_and_go_live(
        kb_name, req.sample_queries, new_go_live
    )
    if not success:
        return error_response(
            ErrorCode.INTERNAL_ERROR,
            "Failed to save sample queries",
            status_code=500,
        )
    return {
        "ok": True,
        "kb": kb_name,
        "sample_queries": req.sample_queries,
        "go_live": new_go_live,
    }


# =============================================================================
#                           DOCUMENT MANAGEMENT APIs
# =============================================================================


@router.get("/kbs/{kb_name}/documents", dependencies=_ADMIN)
def api_get_kb_documents(kb_name: str):
    """Get list of documents in a Knowledge Base"""
    try:
        docs = load_docs_for_kb(kb_name)

        # Add file statistics
        documents = []
        for doc in docs:
            file_path = Path(doc["path"])
            file_size = file_path.stat().st_size if file_path.exists() else 0
            file_modified = (
                datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                if file_path.exists()
                else None
            )

            documents.append(
                {
                    "path": doc["path"],
                    "filename": file_path.name,
                    "size_bytes": file_size,
                    "size_mb": round(file_size / 1024 / 1024, 2),
                    "modified_at": file_modified,
                    "text_length": len(doc["text"]),
                    "exists": file_path.exists(),
                }
            )

        return {
            "ok": True,
            "kb_name": kb_name,
            "documents": documents,
            "total_documents": len(documents),
            "total_size_bytes": sum(doc["size_bytes"] for doc in documents),
        }
    except FileNotFoundError as e:
        logger.warning("Document listing error: %s", e)
        return error_response(ErrorCode.NOT_FOUND, str(e), status_code=404)
    except Exception as e:
        logger.exception("Unexpected error in /kbs/%s/documents", kb_name)
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.delete("/kbs/{kb_name}/documents", dependencies=_ADMIN)
def api_delete_kb_document(kb_name: str, file_path: str = Query(...)):
    """Delete a document from Knowledge Base"""
    import re
    from fastapi import HTTPException
    from core.path_safety import safe_join
 
    # Validate kb_name against strict regex to refuse weird KB names
    if not re.match(r"^[a-z0-9_-]{1,64}$", kb_name):
        raise HTTPException(400, "Invalid file path")
 
    try:
        # Check if file is in the correct KB directory using realpath-based containment
        kb_data_dir = DATA_DIR / (kb_name if kb_name != "default" else "")
        
        # If absolute path, convert to relative regarding kb_data_dir to satisfy safe_join.
        # relative_to raises ValueError if path is not inside kb_data_dir (clean 400).
        path_obj = Path(file_path)
        if path_obj.is_absolute():
            rel_path = str(path_obj.relative_to(kb_data_dir))
        else:
            rel_path = file_path

        safe_path = safe_join(kb_data_dir, rel_path)
        
        # Collapse delete & existence check to single try/except block to avoid TOCTOU
        safe_path.unlink()
 
        return {
            "ok": True,
            "message": "Document deleted successfully",
            "kb_name": kb_name,
        }
    except (ValueError, OSError):
        raise HTTPException(400, "Invalid file path")


@router.post("/kbs/{kb_name}/upload", dependencies=_ADMIN)
def api_upload_kb_document(kb_name: str, file: UploadFile = File(...)):
    """Upload a document to specific Knowledge Base"""
    kb_manager = get_app_state().kb_manager

    try:
        # Validate KB exists
        if kb_manager is not None and not kb_manager.kb_exists(kb_name):
            return error_response(ErrorCode.NOT_FOUND, f"Knowledge Base '{kb_name}' does not exist", status_code=404)

        # Determine upload directory
        if kb_name == "default":
            upload_dir = DATA_DIR
        else:
            upload_dir = DATA_DIR / kb_name

        # Hardened save (extension allowlist, size cap, MIME sniff, TOCTOU-safe)
        saved = save_upload_safely(file, upload_dir)
        size_bytes = saved.stat().st_size

        return {
            "ok": True,
            "message": f"Document uploaded successfully to KB '{kb_name}'",
            "filename": saved.name,
            "path": str(saved),
            "size_bytes": size_bytes,
            "kb_name": kb_name,
        }
    except IOError as e:
        logger.warning("Upload IO error: %s", e)
        return error_response(ErrorCode.INTERNAL_ERROR, "Failed to save uploaded file", status_code=500)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error uploading document")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/kbs/{kb_name}/documents/analyze", dependencies=_ADMIN)
def api_analyze_kb_documents(kb_name: str):
    """Analyze documents in Knowledge Base for content insights"""
    try:
        docs = load_docs_for_kb(kb_name)

        if not docs:
            return error_response(ErrorCode.NOT_FOUND, f"No documents found in KB '{kb_name}'", status_code=404)

        analysis = {
            "total_documents": len(docs),
            "total_characters": sum(len(doc["text"]) for doc in docs),
            "avg_document_length": 0,
            "file_types": {},
            "content_analysis": {
                "articles_detected": 0,
                "sections_detected": 0,
                "tables_detected": 0,
                "lists_detected": 0,
            },
            "keyword_frequency": {},
            "documents": [],
        }

        # Calculate average
        if docs:
            analysis["avg_document_length"] = analysis["total_characters"] / len(docs)

        # Analyze each document
        for doc in docs:
            file_path = Path(doc["path"])
            file_ext = file_path.suffix.lower()

            # File type distribution
            analysis["file_types"][file_ext] = (
                analysis["file_types"].get(file_ext, 0) + 1
            )

            # Content analysis
            text = doc["text"].lower()

            # Simple pattern detection
            if "điều" in text and ("khoản" in text or "mục" in text):
                analysis["content_analysis"]["articles_detected"] += 1

            if "chương" in text or "phần" in text:
                analysis["content_analysis"]["sections_detected"] += 1

            if "bảng" in text or "|" in text:
                analysis["content_analysis"]["tables_detected"] += 1

            if "- " in text or "• " in text:
                analysis["content_analysis"]["lists_detected"] += 1

            # Keyword frequency (top Vietnamese legal terms)
            keywords = [
                "quy định",
                "điều",
                "khoản",
                "mục",
                "chương",
                "phần",
                "luật",
                "nghị định",
                "thông tư",
                "quyết định",
            ]
            doc_keywords = {}
            for keyword in keywords:
                count = text.count(keyword)
                if count > 0:
                    doc_keywords[keyword] = count
                    analysis["keyword_frequency"][keyword] = (
                        analysis["keyword_frequency"].get(keyword, 0) + count
                    )

            # Document info
            analysis["documents"].append(
                {
                    "path": doc["path"],
                    "filename": file_path.name,
                    "length": len(doc["text"]),
                    "keywords": doc_keywords,
                }
            )

        return {"ok": True, "analysis": analysis}

    except Exception as e:
        logger.exception("Unexpected error analyzing documents for KB '%s'", kb_name)
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


import time
from fastapi import status, Response

def precompute_then_flip(kb_name: str):
    from routes.state import get_app_state
    from core.kb_descriptor import precompute_for_kb, DescriptorBuilder
    
    state = get_app_state()
    emb = state.get_emb()
    kb_manager = state.kb_manager
    
    try:
        new_hash = DescriptorBuilder.compute_embedding_model_hash(state.current_emb_path)
    except Exception:
        new_hash = None
        
    success = precompute_for_kb(
        kb_name,
        emb,
        kb_manager,
        current_hash=new_hash,
        expected_go_live=False,
    )
    if success:
        if not kb_manager.set_go_live(kb_name, True):
            raise RuntimeError("Failed to persist go-live state")
        logger.info(f"Successfully eager precomputed and flipped go_live=True for KB {kb_name}")
    else:
        if not kb_manager.set_go_live(kb_name, True):
            raise RuntimeError("Failed to persist go-live state after eager precompute failure")
        logger.warning(f"Eager precompute failed for KB {kb_name}, but go_live=True was flipped anyway (will use lazy fallback).")
        raise RuntimeError("Eager precompute failed")


@router.post("/kbs/{kb_name}/go-live", status_code=202, dependencies=_ADMIN)
def api_go_live_kb(kb_name: str, response: Response):
    """Transition a Knowledge Base to go_live with eager descriptor pre-compute."""
    state = get_app_state()
    kb_manager = state.kb_manager
    if kb_manager is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "KB Manager not available", status_code=503)
        
    if not kb_manager.kb_exists(kb_name):
        return error_response(ErrorCode.NOT_FOUND, f"Knowledge Base '{kb_name}' not found", status_code=404)
        
    descriptor = kb_manager.get_descriptor(kb_name) or {}
    sample_queries = descriptor.get("sample_queries") or []
    if len(sample_queries) < GO_LIVE_MIN_SAMPLE_QUERIES:
        return error_response(
            ErrorCode.VALIDATION_ERROR,
            f"KB '{kb_name}' has only {len(sample_queries)} sample queries, minimum {GO_LIVE_MIN_SAMPLE_QUERIES} required to go live.",
            status_code=400
        )
        
    fut = state.kb_descriptor_executor.submit(precompute_then_flip, kb_name)
    state.kb_precompute_status[kb_name] = (fut, time.time())
    
    response.status_code = status.HTTP_202_ACCEPTED
    return {
        "ok": True,
        "message": f"Go-live transition scheduled for KB '{kb_name}'",
        "status_url": f"/kbs/{kb_name}/go-live/status",
    }


@router.get("/kbs/{kb_name}/go-live/status", dependencies=_ADMIN)
def api_go_live_status(kb_name: str):
    """Poll status of eager precompute for a KB."""
    state = get_app_state()
    status_entry = state.kb_precompute_status.get(kb_name)
    if status_entry is None:
        return error_response(ErrorCode.NOT_FOUND, f"No go-live transition found for KB '{kb_name}'", status_code=404)
        
    fut, started_at = status_entry
    elapsed_ms = int((time.time() - started_at) * 1000)
    descriptor = state.kb_manager.get_descriptor(kb_name) if state.kb_manager else None
    go_live = bool(descriptor and descriptor.get("go_live"))
    
    if fut.running():
        return {
            "ok": True, "state": "running", "precompute_state": "running",
            "go_live": go_live, "elapsed_ms": elapsed_ms,
        }
    elif fut.done():
        exc = fut.exception()
        if exc is None:
            return {
                "ok": True, "state": "done", "precompute_state": "done",
                "go_live": go_live, "fallback_mode": None, "elapsed_ms": elapsed_ms,
            }
        else:
            return {
                "ok": True, "state": "failed", "precompute_state": "failed",
                "go_live": go_live,
                "fallback_mode": "lazy" if go_live else None,
                "error": type(exc).__name__, "elapsed_ms": elapsed_ms,
            }
    else:
        return {
            "ok": True, "state": "pending", "precompute_state": "pending",
            "go_live": go_live, "elapsed_ms": elapsed_ms,
        }

