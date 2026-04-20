"""
=============================================================================
                    KNOWLEDGE BASE MANAGER - HỆ THỐNG QUẢN LÝ KB
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================

Module chuyên dụng để quản lý Knowledge Base với các tính năng:
- CRUD operations cho Knowledge Base
- Metadata management với embedding model tracking
- Index structure management với thư mục riêng biệt
- Consistency checking và validation
- Migration tools cho backward compatibility

Tác giả: Khoa Kỹ thuật Cơ sở - Học viện Hải quân
Phiên bản: 1.0 - Advanced KB Management System
"""

import hashlib
import json
import os
import shutil
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.rag_logger import rag_logger


@dataclass
class KBMetadata:
    """Metadata structure for Knowledge Base"""
    name: str
    display_name: str
    description: str
    created_at: str
    updated_at: str
    
    # Embedding model info
    embedding_model_name: str
    embedding_model_path: str
    embedding_model_hash: str
    embedding_dimension: int
    
    # Statistics
    total_documents: int
    total_chunks: int
    total_size_bytes: int
    
    # Index info
    index_version: str = "2.0"
    faiss_index_type: str = "IndexFlatIP"
    chunk_size: int = 1200
    chunk_overlap: int = 200
    
    # Processing info
    last_build_time: Optional[str] = None
    build_duration_seconds: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'KBMetadata':
        """Create from dictionary, ignoring unknown fields."""
        import dataclasses
        known_fields = {f.name for f in dataclasses.fields(cls)}
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)


@dataclass
class KBConfig:
    """Configuration for Knowledge Base"""
    name: str
    data_path: str
    index_path: str
    
    # Processing settings
    chunk_size: int = 1200
    chunk_overlap: int = 200
    batch_size: int = 64
    
    # Custom settings
    custom_settings: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.custom_settings is None:
            self.custom_settings = {}


class KBManager:
    """Advanced Knowledge Base Manager"""
    
    def __init__(self, root_dir: Path, data_dir: Path, index_dir: Path):
        self.root_dir = Path(root_dir)
        self.data_dir = Path(data_dir)
        self.index_dir = Path(index_dir)
        self.lock = threading.Lock()
        
        # Ensure directories exist
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        
        rag_logger.info("KB_MANAGER", f"Initialized KB Manager - data: {self.data_dir}, index: {self.index_dir}")
    
    def _get_kb_paths(self, kb_name: str) -> Tuple[Path, Path, Path, Path, Path]:
        """Get all paths for a Knowledge Base"""
        kb_data_dir = self.data_dir / kb_name if kb_name != "default" else self.data_dir
        kb_index_dir = self.index_dir / kb_name
        
        faiss_path = kb_index_dir / "regulations.faiss"
        metadata_path = kb_index_dir / "metadata.json"
        bm25_path = kb_index_dir / "bm25.pkl"
        kb_config_path = kb_index_dir / "kb_config.json"
        kb_metadata_path = kb_index_dir / "kb_metadata.json"
        
        return kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path
    
    def _calculate_model_hash(self, model_path: str) -> str:
        """Calculate hash for embedding model to detect changes"""
        try:
            model_path_obj = Path(model_path)
            if model_path_obj.is_file():
                # For single file models
                with open(model_path_obj, 'rb') as f:
                    return hashlib.md5(f.read()).hexdigest()
            elif model_path_obj.is_dir():
                # For directory-based models, hash config.json if exists
                config_file = model_path_obj / "config.json"
                if config_file.exists():
                    with open(config_file, 'rb') as f:
                        return hashlib.md5(f.read()).hexdigest()
                else:
                    # Fallback: hash directory name and modification time
                    stat = model_path_obj.stat()
                    content = f"{model_path_obj.name}_{stat.st_mtime}".encode()
                    return hashlib.md5(content).hexdigest()
            else:
                return "unknown"
        except Exception as e:
            rag_logger.warning("KB_MANAGER", f"Could not calculate model hash for {model_path}: {e}")
            return "unknown"
    
    def list_kbs(self) -> List[str]:
        """List all available Knowledge Bases"""
        kbs = set(["default"])
        
        # Check data directories
        if self.data_dir.exists():
            for p in self.data_dir.iterdir():
                if p.is_dir() and p.name != "default":
                    kbs.add(p.name)
        
        # Check index directories (new structure)
        if self.index_dir.exists():
            for p in self.index_dir.iterdir():
                if p.is_dir():
                    kbs.add(p.name)
        
        # Check legacy index files (old structure)
        for p in self.index_dir.glob("regulations_*.faiss"):
            kb_name = p.stem.replace("regulations_", "")
            if kb_name:
                kbs.add(kb_name)
        
        return sorted(kbs)
    
    def kb_exists(self, kb_name: str) -> bool:
        """Check if Knowledge Base exists"""
        return kb_name in self.list_kbs()
    
    def get_kb_info(self, kb_name: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a Knowledge Base"""
        if not self.kb_exists(kb_name):
            return None
        
        kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = self._get_kb_paths(kb_name)
        
        info = {
            "name": kb_name,
            "exists": True,
            "has_index": faiss_path.exists() and metadata_path.exists(),
            "has_bm25": bm25_path.exists(),
            "has_config": kb_config_path.exists(),
            "has_metadata": kb_metadata_path.exists(),
            "data_path": str(kb_data_dir),
            "index_path": str(kb_index_dir),
            "structure_version": "2.0" if kb_index_dir.exists() else "1.0"
        }
        
        # Load metadata if available
        if kb_metadata_path.exists():
            try:
                with open(kb_metadata_path, 'r', encoding='utf-8') as f:
                    metadata_dict = json.load(f)
                    info["metadata"] = metadata_dict
            except Exception as e:
                rag_logger.warning("KB_MANAGER", f"Could not load metadata for {kb_name}: {e}")
                info["metadata"] = None
        
        # Load config if available
        if kb_config_path.exists():
            try:
                with open(kb_config_path, 'r', encoding='utf-8') as f:
                    config_dict = json.load(f)
                    info["config"] = config_dict
            except Exception as e:
                rag_logger.warning("KB_MANAGER", f"Could not load config for {kb_name}: {e}")
                info["config"] = None
        
        # Count documents
        if kb_data_dir.exists():
            doc_count = 0
            total_size = 0
            for file_path in kb_data_dir.rglob("*"):
                if file_path.is_file() and file_path.suffix.lower() in ['.pdf', '.docx', '.txt', '.md']:
                    doc_count += 1
                    total_size += file_path.stat().st_size
            
            info["document_count"] = doc_count
            info["total_size_bytes"] = total_size
        
        return info
    
    def create_kb(self, kb_name: str, display_name: str = None, description: str = "", 
                  config: Optional[KBConfig] = None) -> bool:
        """Create a new Knowledge Base"""
        with self.lock:
            if self.kb_exists(kb_name):
                rag_logger.warning("KB_MANAGER", f"KB {kb_name} already exists")
                return False
            
            try:
                kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = self._get_kb_paths(kb_name)
                
                # Create directories
                kb_data_dir.mkdir(parents=True, exist_ok=True)
                kb_index_dir.mkdir(parents=True, exist_ok=True)
                
                # Create default config
                if config is None:
                    config = KBConfig(
                        name=kb_name,
                        data_path=str(kb_data_dir),
                        index_path=str(kb_index_dir)
                    )
                
                # Save config
                with open(kb_config_path, 'w', encoding='utf-8') as f:
                    json.dump(asdict(config), f, ensure_ascii=False, indent=2)
                
                # Create initial metadata (will be updated when index is built)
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
                    total_size_bytes=0
                )
                
                with open(kb_metadata_path, 'w', encoding='utf-8') as f:
                    json.dump(metadata.to_dict(), f, ensure_ascii=False, indent=2)
                
                rag_logger.info("KB_MANAGER", f"Created KB: {kb_name}")
                return True

            except Exception as e:
                rag_logger.error("KB_MANAGER", f"Failed to create KB {kb_name}: {e}")
                return False

    def delete_kb(self, kb_name: str, force: bool = False) -> bool:
        """Delete a Knowledge Base"""
        with self.lock:
            if not self.kb_exists(kb_name):
                rag_logger.warning("KB_MANAGER", f"KB {kb_name} does not exist")
                return False

            if kb_name == "default" and not force:
                rag_logger.warning("KB_MANAGER", "Cannot delete default KB without force=True")
                return False

            try:
                kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = self._get_kb_paths(kb_name)

                # Delete index directory
                if kb_index_dir.exists():
                    shutil.rmtree(kb_index_dir)

                # Delete data directory (except for default)
                if kb_name != "default" and kb_data_dir.exists():
                    shutil.rmtree(kb_data_dir)

                # Clean up legacy files if they exist
                legacy_files = [
                    self.index_dir / f"regulations_{kb_name}.faiss",
                    self.index_dir / f"meta_{kb_name}.json",
                    self.index_dir / f"bm25_{kb_name}.pkl"
                ]

                for legacy_file in legacy_files:
                    if legacy_file.exists():
                        legacy_file.unlink()

                rag_logger.info("KB_MANAGER", f"Deleted KB: {kb_name}")
                return True

            except Exception as e:
                rag_logger.error("KB_MANAGER", f"Failed to delete KB {kb_name}: {e}")
                return False

    def update_kb_metadata(self, kb_name: str, embedding_model_name: str,
                          embedding_model_path: str, embedding_dimension: int,
                          total_documents: int, total_chunks: int,
                          total_size_bytes: int, build_duration: float = None) -> bool:
        """Update Knowledge Base metadata after building index"""
        try:
            kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = self._get_kb_paths(kb_name)

            # Load existing metadata or create new
            if kb_metadata_path.exists():
                with open(kb_metadata_path, 'r', encoding='utf-8') as f:
                    metadata_dict = json.load(f)
                    metadata = KBMetadata.from_dict(metadata_dict)
            else:
                metadata = KBMetadata(
                    name=kb_name,
                    display_name=kb_name,
                    description="",
                    created_at=datetime.now().isoformat(),
                    updated_at=datetime.now().isoformat(),
                    embedding_model_name="",
                    embedding_model_path="",
                    embedding_model_hash="",
                    embedding_dimension=0,
                    total_documents=0,
                    total_chunks=0,
                    total_size_bytes=0
                )

            # Update metadata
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

            # Save updated metadata
            with open(kb_metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata.to_dict(), f, ensure_ascii=False, indent=2)

            rag_logger.info("KB_MANAGER", f"Updated metadata for KB: {kb_name}")
            return True

        except Exception as e:
            rag_logger.error("KB_MANAGER", f"Failed to update metadata for KB {kb_name}: {e}")
            return False

    def check_embedding_consistency(self, kb_name: str, current_model_path: str) -> Dict[str, Any]:
        """Check if current embedding model is consistent with KB's stored model"""
        try:
            kb_info = self.get_kb_info(kb_name)
            if not kb_info or not kb_info.get("has_metadata"):
                return {
                    "consistent": True,  # No metadata to check against
                    "reason": "no_metadata",
                    "message": "No metadata found - first time build"
                }

            metadata = kb_info.get("metadata", {})
            stored_model_path = metadata.get("embedding_model_path", "")
            stored_model_hash = metadata.get("embedding_model_hash", "")

            if not stored_model_path:
                return {
                    "consistent": True,
                    "reason": "no_stored_model",
                    "message": "No stored model info - first time build"
                }

            # Check if paths are the same
            if stored_model_path == current_model_path:
                return {
                    "consistent": True,
                    "reason": "same_path",
                    "message": "Same model path"
                }

            # Check if model hash is the same (model might have been moved)
            current_model_hash = self._calculate_model_hash(current_model_path)
            if stored_model_hash == current_model_hash and current_model_hash != "unknown":
                return {
                    "consistent": True,
                    "reason": "same_hash",
                    "message": "Same model (different path but same content)"
                }

            # Models are different
            return {
                "consistent": False,
                "reason": "different_model",
                "message": f"Different embedding model detected",
                "stored_model": stored_model_path,
                "current_model": current_model_path,
                "stored_hash": stored_model_hash,
                "current_hash": current_model_hash
            }

        except Exception as e:
            rag_logger.error("KB_MANAGER", f"Failed to check embedding consistency for KB {kb_name}: {e}")
            return {
                "consistent": False,
                "reason": "error",
                "message": f"Error checking consistency: {e}"
            }

    def migrate_legacy_kb(self, kb_name: str) -> bool:
        """Migrate Knowledge Base from legacy structure (v1.0) to new structure (v2.0)"""
        try:
            # Check if legacy files exist
            legacy_faiss = self.index_dir / f"regulations_{kb_name}.faiss"
            legacy_metadata = self.index_dir / f"meta_{kb_name}.json"
            legacy_bm25 = self.index_dir / f"bm25_{kb_name}.pkl"

            if not (legacy_faiss.exists() and legacy_metadata.exists()):
                rag_logger.warning("KB_MANAGER", f"No legacy files found for KB {kb_name}")
                return False

            # Get new paths
            kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = self._get_kb_paths(kb_name)

            # Create new directory structure
            kb_index_dir.mkdir(parents=True, exist_ok=True)

            # Move files to new structure
            shutil.move(str(legacy_faiss), str(faiss_path))
            shutil.move(str(legacy_metadata), str(metadata_path))

            if legacy_bm25.exists():
                shutil.move(str(legacy_bm25), str(bm25_path))

            # Create default config
            config = KBConfig(
                name=kb_name,
                data_path=str(kb_data_dir),
                index_path=str(kb_index_dir)
            )

            with open(kb_config_path, 'w', encoding='utf-8') as f:
                json.dump(asdict(config), f, ensure_ascii=False, indent=2)

            # Create metadata from legacy data
            try:
                with open(metadata_path, 'r', encoding='utf-8') as f:
                    legacy_data = json.load(f)
                    chunks = legacy_data.get("chunks", [])

                metadata = KBMetadata(
                    name=kb_name,
                    display_name=kb_name,
                    description=f"Migrated from legacy structure",
                    created_at=datetime.now().isoformat(),
                    updated_at=datetime.now().isoformat(),
                    embedding_model_name="unknown",
                    embedding_model_path="unknown",
                    embedding_model_hash="unknown",
                    embedding_dimension=0,
                    total_documents=len(set(chunk.get("meta", {}).get("source", "") for chunk in chunks)),
                    total_chunks=len(chunks),
                    total_size_bytes=0
                )

                with open(kb_metadata_path, 'w', encoding='utf-8') as f:
                    json.dump(metadata.to_dict(), f, ensure_ascii=False, indent=2)

            except Exception as e:
                rag_logger.warning("KB_MANAGER", f"Could not create metadata during migration: {e}")

            rag_logger.info("KB_MANAGER", f"Successfully migrated KB {kb_name} from legacy structure")
            return True

        except Exception as e:
            rag_logger.error("KB_MANAGER", f"Failed to migrate KB {kb_name}: {e}")
            return False

    def get_kb_paths_legacy(self, kb_name: str) -> Tuple[Path, Path, Path]:
        """Get legacy paths for backward compatibility"""
        faiss_path = self.index_dir / f"regulations_{kb_name}.faiss"
        metadata_path = self.index_dir / f"meta_{kb_name}.json"
        bm25_path = self.index_dir / f"bm25_{kb_name}.pkl"
        return faiss_path, metadata_path, bm25_path

    def get_kb_paths_new(self, kb_name: str) -> Tuple[Path, Path, Path, Path, Path]:
        """Get new structure paths"""
        kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = self._get_kb_paths(kb_name)
        return faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path

    def is_legacy_structure(self, kb_name: str) -> bool:
        """Check if KB uses legacy structure"""
        legacy_faiss, legacy_metadata, legacy_bm25 = self.get_kb_paths_legacy(kb_name)
        new_faiss, new_metadata, new_bm25, new_config, new_kb_metadata = self.get_kb_paths_new(kb_name)

        has_legacy = legacy_faiss.exists() and legacy_metadata.exists()
        has_new = new_faiss.exists() and new_metadata.exists()

        if has_legacy and not has_new:
            return True
        elif has_new:
            return False
        else:
            return False  # No structure found

    def auto_migrate_all_legacy(self) -> Dict[str, bool]:
        """Automatically migrate all legacy Knowledge Bases"""
        results = {}

        for kb_name in self.list_kbs():
            if self.is_legacy_structure(kb_name):
                rag_logger.info("KB_MANAGER", f"Auto-migrating legacy KB: {kb_name}")
                results[kb_name] = self.migrate_legacy_kb(kb_name)
            else:
                results[kb_name] = True  # Already migrated or new structure

        return results

    def get_statistics(self) -> Dict[str, Any]:
        """Get overall statistics for all Knowledge Bases"""
        stats = {
            "total_kbs": 0,
            "legacy_kbs": 0,
            "new_structure_kbs": 0,
            "total_documents": 0,
            "total_chunks": 0,
            "total_size_bytes": 0,
            "embedding_models": set(),
            "kbs_by_model": {}
        }

        for kb_name in self.list_kbs():
            stats["total_kbs"] += 1

            if self.is_legacy_structure(kb_name):
                stats["legacy_kbs"] += 1
            else:
                stats["new_structure_kbs"] += 1

            kb_info = self.get_kb_info(kb_name)
            if kb_info:
                stats["total_documents"] += kb_info.get("document_count", 0)
                stats["total_size_bytes"] += kb_info.get("total_size_bytes", 0)

                metadata = kb_info.get("metadata", {})
                if metadata:
                    stats["total_chunks"] += metadata.get("total_chunks", 0)

                    model_name = metadata.get("embedding_model_name", "unknown")
                    if model_name and model_name != "unknown":
                        stats["embedding_models"].add(model_name)

                        if model_name not in stats["kbs_by_model"]:
                            stats["kbs_by_model"][model_name] = []
                        stats["kbs_by_model"][model_name].append(kb_name)

        stats["embedding_models"] = list(stats["embedding_models"])
        return stats


# Global instance
kb_manager = None

def get_kb_manager(root_dir: Path = None, data_dir: Path = None, index_dir: Path = None) -> KBManager:
    """Get global KB Manager instance"""
    global kb_manager

    if kb_manager is None:
        if root_dir is None or data_dir is None or index_dir is None:
            raise ValueError("KB Manager not initialized. Provide root_dir, data_dir, and index_dir.")

        kb_manager = KBManager(root_dir, data_dir, index_dir)

    return kb_manager
