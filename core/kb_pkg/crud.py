"""KB CRUD operations (Phase 04 split from core.kb_manager).

list/exists/info/create/delete/update_metadata + embedding consistency check.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict
from datetime import datetime
from typing import Any, Dict, List, Optional

from core.rag_logger import rag_logger
from core.kb_pkg.models import KBConfig, KBMetadata


class KBCrudMixin:
    """CRUD operations on knowledge bases. Requires KBManagerBase."""

    def list_kbs(self) -> List[str]:
        kbs = set(["default"])
        if self.data_dir.exists():
            for p in self.data_dir.iterdir():
                if p.is_dir() and p.name != "default":
                    kbs.add(p.name)
        if self.index_dir.exists():
            for p in self.index_dir.iterdir():
                if p.is_dir():
                    kbs.add(p.name)
        for p in self.index_dir.glob("regulations_*.faiss"):
            kb_name = p.stem.replace("regulations_", "")
            if kb_name:
                kbs.add(kb_name)
        return sorted(kbs)

    def kb_exists(self, kb_name: str) -> bool:
        return kb_name in self.list_kbs()

    def get_kb_info(self, kb_name: str) -> Optional[Dict[str, Any]]:
        if not self.kb_exists(kb_name):
            return None

        paths = self._get_kb_paths(kb_name)
        kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = paths

        info: Dict[str, Any] = {
            "name": kb_name,
            "exists": True,
            "has_index": faiss_path.exists() and metadata_path.exists(),
            "has_bm25": bm25_path.exists(),
            "has_config": kb_config_path.exists(),
            "has_metadata": kb_metadata_path.exists(),
            "data_path": str(kb_data_dir),
            "index_path": str(kb_index_dir),
            "structure_version": "2.0" if kb_index_dir.exists() else "1.0",
        }

        if kb_metadata_path.exists():
            try:
                with open(kb_metadata_path, "r", encoding="utf-8") as f:
                    info["metadata"] = json.load(f)
            except Exception as e:
                rag_logger.warning("KB_MANAGER", f"Could not load metadata for {kb_name}: {e}")
                info["metadata"] = None

        if kb_config_path.exists():
            try:
                with open(kb_config_path, "r", encoding="utf-8") as f:
                    info["config"] = json.load(f)
            except Exception as e:
                rag_logger.warning("KB_MANAGER", f"Could not load config for {kb_name}: {e}")
                info["config"] = None

        if kb_data_dir.exists():
            doc_count = 0
            total_size = 0
            for file_path in kb_data_dir.rglob("*"):
                if file_path.is_file() and file_path.suffix.lower() in [".pdf", ".docx", ".txt", ".md"]:
                    doc_count += 1
                    total_size += file_path.stat().st_size
            info["document_count"] = doc_count
            info["total_size_bytes"] = total_size

        return info

    def create_kb(self, kb_name, display_name=None, description="", config=None):
        with self.lock:
            if self.kb_exists(kb_name):
                rag_logger.warning("KB_MANAGER", f"KB {kb_name} already exists")
                return False
            try:
                paths = self._get_kb_paths(kb_name)
                kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = paths

                kb_data_dir.mkdir(parents=True, exist_ok=True)
                kb_index_dir.mkdir(parents=True, exist_ok=True)

                if config is None:
                    config = KBConfig(name=kb_name, data_path=str(kb_data_dir), index_path=str(kb_index_dir))

                with open(kb_config_path, "w", encoding="utf-8") as f:
                    json.dump(asdict(config), f, ensure_ascii=False, indent=2)

                metadata = KBMetadata(
                    name=kb_name,
                    display_name=display_name or kb_name,
                    description=description,
                    created_at=datetime.now().isoformat(),
                    updated_at=datetime.now().isoformat(),
                    embedding_model_name="",
                    embedding_model_path="",
                    embedding_model_hash="",
                    embedding_dimension=0,
                    total_documents=0,
                    total_chunks=0,
                    total_size_bytes=0,
                )
                with open(kb_metadata_path, "w", encoding="utf-8") as f:
                    json.dump(metadata.to_dict(), f, ensure_ascii=False, indent=2)

                rag_logger.info("KB_MANAGER", f"Created KB: {kb_name}")
                return True
            except Exception as e:
                rag_logger.error("KB_MANAGER", f"Failed to create KB {kb_name}: {e}")
                return False

    def delete_kb(self, kb_name, force=False):
        with self.lock:
            if not self.kb_exists(kb_name):
                rag_logger.warning("KB_MANAGER", f"KB {kb_name} does not exist")
                return False

            if kb_name == "default" and not force:
                rag_logger.warning("KB_MANAGER", "Cannot delete default KB without force=True")
                return False

            try:
                paths = self._get_kb_paths(kb_name)
                kb_data_dir, kb_index_dir = paths[0], paths[1]

                if kb_index_dir.exists():
                    shutil.rmtree(kb_index_dir)

                if kb_name != "default" and kb_data_dir.exists():
                    shutil.rmtree(kb_data_dir)

                legacy_files = [
                    self.index_dir / f"regulations_{kb_name}.faiss",
                    self.index_dir / f"meta_{kb_name}.json",
                    self.index_dir / f"bm25_{kb_name}.pkl",
                ]

                for legacy_file in legacy_files:
                    if legacy_file.exists():
                        legacy_file.unlink()

                rag_logger.info("KB_MANAGER", f"Deleted KB: {kb_name}")
                return True
            except Exception as e:
                rag_logger.error("KB_MANAGER", f"Failed to delete KB {kb_name}: {e}")
                return False

    def update_kb_metadata(self, kb_name, embedding_model_name, embedding_model_path,
                           embedding_dimension, total_documents, total_chunks,
                           total_size_bytes, build_duration=None):
        try:
            paths = self._get_kb_paths(kb_name)
            kb_metadata_path = paths[6]

            if kb_metadata_path.exists():
                with open(kb_metadata_path, "r", encoding="utf-8") as f:
                    metadata = KBMetadata.from_dict(json.load(f))
            else:
                metadata = KBMetadata(
                    name=kb_name, display_name=kb_name, description="",
                    created_at=datetime.now().isoformat(),
                    updated_at=datetime.now().isoformat(),
                    embedding_model_name="", embedding_model_path="",
                    embedding_model_hash="", embedding_dimension=0,
                    total_documents=0, total_chunks=0, total_size_bytes=0,
                )

            metadata.updated_at = datetime.now().isoformat()
            metadata.embedding_model_name = embedding_model_name
            metadata.embedding_model_path = embedding_model_path
            metadata.embedding_model_hash = self._calculate_model_hash(embedding_model_path)
            metadata.embedding_dimension = embedding_dimension
            metadata.total_documents = total_documents
            metadata.total_chunks = total_chunks
            metadata.total_size_bytes = total_size_bytes
            metadata.last_build_time = datetime.now().isoformat()

            if build_duration is not None:
                metadata.build_duration_seconds = build_duration

            with open(kb_metadata_path, "w", encoding="utf-8") as f:
                json.dump(metadata.to_dict(), f, ensure_ascii=False, indent=2)

            rag_logger.info("KB_MANAGER", f"Updated metadata for KB: {kb_name}")
            return True
        except Exception as e:
            rag_logger.error("KB_MANAGER", f"Failed to update metadata for KB {kb_name}: {e}")
            return False

    def check_embedding_consistency(self, kb_name, current_model_path):
        try:
            kb_info = self.get_kb_info(kb_name)
            if not kb_info or not kb_info.get("has_metadata"):
                return {"consistent": True, "reason": "no_metadata",
                        "message": "No metadata found - first time build"}

            metadata = kb_info.get("metadata", {})
            stored_model_path = metadata.get("embedding_model_path", "")
            stored_model_hash = metadata.get("embedding_model_hash", "")

            if not stored_model_path:
                return {"consistent": True, "reason": "no_stored_model",
                        "message": "No stored model info - first time build"}

            if stored_model_path == current_model_path:
                return {"consistent": True, "reason": "same_path", "message": "Same model path"}

            current_model_hash = self._calculate_model_hash(current_model_path)
            if stored_model_hash == current_model_hash and current_model_hash != "unknown":
                return {"consistent": True, "reason": "same_hash",
                        "message": "Same model (different path but same content)"}

            return {
                "consistent": False, "reason": "different_model",
                "message": "Different embedding model detected",
                "stored_model": stored_model_path,
                "current_model": current_model_path,
                "stored_hash": stored_model_hash,
                "current_hash": current_model_hash,
            }
        except Exception as e:
            rag_logger.error("KB_MANAGER",
                             f"Failed to check embedding consistency for KB {kb_name}: {e}")
            return {"consistent": False, "reason": "error",
                    "message": f"Error checking consistency: {e}"}


__all__ = ["KBCrudMixin"]
