"""KB descriptor CRUD operations (Phase 1 of kb-auto-routing plan).

Split from core.kb_pkg.crud to keep modules under the 250-LOC budget. Holds
the methods that read/write the descriptor fields on KBMetadata for the KB
auto-routing feature.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from core.kb_pkg.models import KBMetadata
from core.rag_logger import rag_logger


class KBDescriptorCrudMixin:
    """Descriptor read/write on the existing kb_metadata.json file.

    Requires KBManagerBase + KBCrudMixin (uses self.lock, self._get_kb_paths,
    self.kb_exists).
    """

    def _load_metadata(self, kb_name: str) -> Optional[KBMetadata]:
        """Read kb_metadata.json into a KBMetadata. Returns None if KB missing."""
        if not self.kb_exists(kb_name):
            return None
        kb_metadata_path = self._get_kb_paths(kb_name)[6]
        if not kb_metadata_path.exists():
            return None
        try:
            with open(kb_metadata_path, "r", encoding="utf-8") as f:
                return KBMetadata.from_dict(json.load(f))
        except Exception as e:
            rag_logger.error("KB_MANAGER", f"Failed to load metadata for {kb_name}: {e}")
            return None

    def _save_metadata(self, kb_name: str, metadata: KBMetadata) -> bool:
        """Persist KBMetadata to kb_metadata.json atomically (write-temp-rename)."""
        kb_metadata_path = self._get_kb_paths(kb_name)[6]
        try:
            kb_metadata_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = kb_metadata_path.with_suffix(kb_metadata_path.suffix + ".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(metadata.to_dict(), f, ensure_ascii=False, indent=2)
            tmp_path.replace(kb_metadata_path)
            return True
        except Exception as e:
            rag_logger.error("KB_MANAGER", f"Failed to save metadata for {kb_name}: {e}")
            return False

    def set_sample_queries(self, kb_name: str, samples: List[str]) -> bool:
        with self.lock:
            metadata = self._load_metadata(kb_name)
            if metadata is None:
                rag_logger.warning("KB_MANAGER", f"set_sample_queries: KB {kb_name} not found")
                return False
            metadata.sample_queries = list(samples)
            metadata.last_descriptor_update = datetime.now().isoformat()
            metadata.updated_at = metadata.last_descriptor_update
            return self._save_metadata(kb_name, metadata)

    def set_descriptor_vector(self, kb_name: str, vector: List[float]) -> bool:
        with self.lock:
            metadata = self._load_metadata(kb_name)
            if metadata is None:
                rag_logger.warning(
                    "KB_MANAGER", f"set_descriptor_vector: KB {kb_name} not found"
                )
                return False
            metadata.descriptor_vector = list(vector)
            metadata.last_descriptor_update = datetime.now().isoformat()
            metadata.updated_at = metadata.last_descriptor_update
            return self._save_metadata(kb_name, metadata)

    def set_go_live(self, kb_name: str, go_live: bool) -> bool:
        with self.lock:
            metadata = self._load_metadata(kb_name)
            if metadata is None:
                rag_logger.warning("KB_MANAGER", f"set_go_live: KB {kb_name} not found")
                return False
            if go_live and not metadata.can_go_live():
                rag_logger.warning(
                    "KB_MANAGER",
                    f"set_go_live: KB {kb_name} has only "
                    f"{len(metadata.sample_queries)} sample_queries — minimum required",
                )
                return False
            metadata.go_live = bool(go_live)
            metadata.last_descriptor_update = datetime.now().isoformat()
            metadata.updated_at = metadata.last_descriptor_update
            return self._save_metadata(kb_name, metadata)

    def set_sample_queries_and_go_live(
        self, kb_name: str, samples: List[str], go_live: bool
    ) -> bool:
        """Atomically replace sample_queries and set go_live in one write.

        Used by the admin /sample-queries endpoint where the caller has already
        decided whether the post-write state crosses the go-live threshold.
        """
        with self.lock:
            metadata = self._load_metadata(kb_name)
            if metadata is None:
                rag_logger.warning(
                    "KB_MANAGER",
                    f"set_sample_queries_and_go_live: KB {kb_name} not found",
                )
                return False
            metadata.sample_queries = list(samples)
            metadata.go_live = bool(go_live)
            metadata.last_descriptor_update = datetime.now().isoformat()
            metadata.updated_at = metadata.last_descriptor_update
            return self._save_metadata(kb_name, metadata)

    def get_descriptor(self, kb_name: str) -> Optional[Dict[str, Any]]:
        """Return descriptor-relevant fields, or None if KB missing."""
        metadata = self._load_metadata(kb_name)
        if metadata is None:
            return None
        return {
            "sample_queries": list(metadata.sample_queries),
            "tags": list(metadata.tags),
            "descriptor_vector": (
                list(metadata.descriptor_vector)
                if metadata.descriptor_vector is not None
                else None
            ),
            "go_live": metadata.go_live,
            "last_descriptor_update": metadata.last_descriptor_update,
            "embedding_model_hash": metadata.embedding_model_hash,
        }


__all__ = ["KBDescriptorCrudMixin"]
