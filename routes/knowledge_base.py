"""
Knowledge Base management endpoints
"""

from datetime import datetime
from pathlib import Path
from typing import Callable

from fastapi import APIRouter, File, Query, UploadFile
from pydantic import BaseModel

from .state import get_app_state

router = APIRouter(tags=["Knowledge Base"])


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
    name: str
    display_name: str = ""
    description: str = ""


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


@router.get("/kbs/{kb_name}")
def api_get_kb_info(kb_name: str):
    """Get detailed information about a specific Knowledge Base"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return {"error": "KB Manager not available"}

    kb_info = kb_manager.get_kb_info(kb_name)
    if kb_info is None:
        return {"error": f"Knowledge Base '{kb_name}' not found"}

    return {"ok": True, "kb_info": kb_info}


@router.post("/kbs")
def api_create_kb(req: CreateKBRequest):
    """Create a new Knowledge Base"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    # Validate KB name
    if not req.name or not req.name.replace("_", "").replace("-", "").isalnum():
        return {
            "ok": False,
            "error": "Invalid KB name. Use only alphanumeric characters, hyphens, and underscores.",
        }

    if req.name in ["default", "admin", "system"]:
        return {"ok": False, "error": "Reserved KB name"}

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
        return {"ok": False, "error": f"Failed to create Knowledge Base '{req.name}'"}


@router.delete("/kbs/{kb_name}")
def api_delete_kb(kb_name: str, force: bool = Query(False)):
    """Delete a Knowledge Base"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    success = kb_manager.delete_kb(kb_name, force=force)

    if success:
        return {
            "ok": True,
            "message": f"Knowledge Base '{kb_name}' deleted successfully",
        }
    else:
        return {"ok": False, "error": f"Failed to delete Knowledge Base '{kb_name}'"}


@router.post("/build-index")
def api_build_index(kb: str = Query("default")):
    """Build index for Knowledge Base with enhanced metadata tracking"""
    state = get_app_state()
    rag_logger = state.rag_logger
    kb_manager = state.kb_manager

    try:
        n = build_index_for_kb(kb)

        # Get updated KB info if KB Manager is available
        kb_info = None
        if kb_manager is not None:
            kb_info = kb_manager.get_kb_info(kb)

        return {"ok": True, "kb": kb, "chunks": n, "kb_info": kb_info}
    except Exception as e:
        rag_logger.error("API", f"Failed to build index for KB {kb}: {e}")
        return {"ok": False, "error": str(e)}


@router.get("/kbs/{kb_name}/consistency")
def api_check_kb_consistency(kb_name: str):
    """Check embedding model consistency for a Knowledge Base"""
    state = get_app_state()
    kb_manager = state.kb_manager
    current_emb_path = state.current_emb_path

    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    consistency_check = kb_manager.check_embedding_consistency(
        kb_name, current_emb_path
    )
    return {"ok": True, "consistency_check": consistency_check}


@router.post("/kbs/{kb_name}/migrate")
def api_migrate_kb(kb_name: str):
    """Migrate Knowledge Base from legacy structure to new structure"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    if not kb_manager.is_legacy_structure(kb_name):
        return {
            "ok": False,
            "error": f"KB '{kb_name}' is already using new structure or doesn't exist",
        }

    success = kb_manager.migrate_legacy_kb(kb_name)

    if success:
        return {
            "ok": True,
            "message": f"Successfully migrated KB '{kb_name}' to new structure",
        }
    else:
        return {"ok": False, "error": f"Failed to migrate KB '{kb_name}'"}


@router.post("/kbs/migrate-all")
def api_migrate_all_kbs():
    """Migrate all Knowledge Bases from legacy structure to new structure"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    results = kb_manager.auto_migrate_all_legacy()

    success_count = sum(1 for success in results.values() if success)
    total_count = len(results)

    return {
        "ok": True,
        "message": f"Migration completed: {success_count}/{total_count} KBs migrated successfully",
        "results": results,
    }


@router.get("/kbs/statistics")
def api_get_kb_statistics():
    """Get overall statistics for all Knowledge Bases"""
    kb_manager = get_app_state().kb_manager

    if kb_manager is None:
        return {"ok": False, "error": "KB Manager not available"}

    stats = kb_manager.get_statistics()
    return {"ok": True, "statistics": stats}


# =============================================================================
#                           DOCUMENT MANAGEMENT APIs
# =============================================================================


@router.get("/kbs/{kb_name}/documents")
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
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.delete("/kbs/{kb_name}/documents")
def api_delete_kb_document(kb_name: str, file_path: str = Query(...)):
    """Delete a document from Knowledge Base"""
    try:
        # Validate file path
        full_path = Path(file_path)
        if not full_path.exists():
            return {"ok": False, "error": f"File not found: {file_path}"}

        # Check if file is in the correct KB directory
        kb_data_dir = DATA_DIR / (kb_name if kb_name != "default" else "")
        if not str(full_path).startswith(str(kb_data_dir)):
            return {
                "ok": False,
                "error": "File is not in the specified Knowledge Base directory",
            }

        # Delete the file
        full_path.unlink()

        return {
            "ok": True,
            "message": f"Document deleted successfully: {file_path}",
            "kb_name": kb_name,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.post("/kbs/{kb_name}/upload")
def api_upload_kb_document(kb_name: str, file: UploadFile = File(...)):
    """Upload a document to specific Knowledge Base"""
    kb_manager = get_app_state().kb_manager

    try:
        # Validate KB exists
        if kb_manager is not None and not kb_manager.kb_exists(kb_name):
            return {"ok": False, "error": f"Knowledge Base '{kb_name}' does not exist"}

        # Determine upload directory
        if kb_name == "default":
            upload_dir = DATA_DIR
        else:
            upload_dir = DATA_DIR / kb_name

        upload_dir.mkdir(parents=True, exist_ok=True)

        # Save file
        filename = file.filename or "uploaded_file"
        file_path = upload_dir / filename

        # Check if file already exists
        if file_path.exists():
            return {
                "ok": False,
                "error": f"File '{file.filename}' already exists in KB '{kb_name}'",
            }

        with open(file_path, "wb") as f:
            content = file.file.read()
            f.write(content)

        return {
            "ok": True,
            "message": f"Document uploaded successfully to KB '{kb_name}'",
            "filename": file.filename,
            "path": str(file_path),
            "size_bytes": len(content),
            "kb_name": kb_name,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.get("/kbs/{kb_name}/documents/analyze")
def api_analyze_kb_documents(kb_name: str):
    """Analyze documents in Knowledge Base for content insights"""
    try:
        docs = load_docs_for_kb(kb_name)

        if not docs:
            return {"ok": False, "error": f"No documents found in KB '{kb_name}'"}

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
        return {"ok": False, "error": str(e)}
