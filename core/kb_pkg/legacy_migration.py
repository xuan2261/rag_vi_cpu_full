"""Legacy v1.0 -> v2.0 KB structure migration (Phase 04 split).

Old layout: regulations_<kb>.faiss + meta_<kb>.json sit flat in index/.
New layout: index/<kb>/regulations.faiss + metadata.json + kb_metadata.json.

Run automatically via auto_migrate_all_legacy at startup.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple

from core.rag_logger import rag_logger
from core.kb_pkg.models import KBConfig, KBMetadata


class KBLegacyMigrationMixin:
    """v1.0 (flat) -> v2.0 (per-kb dir) migration helpers."""

    def migrate_legacy_kb(self, kb_name: str) -> bool:
        try:
            legacy_faiss = self.index_dir / f"regulations_{kb_name}.faiss"
            legacy_metadata = self.index_dir / f"meta_{kb_name}.json"
            legacy_bm25 = self.index_dir / f"bm25_{kb_name}.pkl"

            if not (legacy_faiss.exists() and legacy_metadata.exists()):
                rag_logger.warning("KB_MANAGER", f"No legacy files found for KB {kb_name}")
                return False

            paths = self._get_kb_paths(kb_name)
            kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = paths

            kb_index_dir.mkdir(parents=True, exist_ok=True)

            shutil.move(str(legacy_faiss), str(faiss_path))
            shutil.move(str(legacy_metadata), str(metadata_path))

            if legacy_bm25.exists():
                shutil.move(str(legacy_bm25), str(bm25_path))

            config = KBConfig(
                name=kb_name,
                data_path=str(kb_data_dir),
                index_path=str(kb_index_dir),
            )
            with open(kb_config_path, "w", encoding="utf-8") as f:
                json.dump(asdict(config), f, ensure_ascii=False, indent=2)

            try:
                with open(metadata_path, "r", encoding="utf-8") as f:
                    legacy_data = json.load(f)
                    chunks = legacy_data.get("chunks", [])

                metadata = KBMetadata(
                    name=kb_name,
                    display_name=kb_name,
                    description="Migrated from legacy structure",
                    created_at=datetime.now().isoformat(),
                    updated_at=datetime.now().isoformat(),
                    embedding_model_name="unknown",
                    embedding_model_path="unknown",
                    embedding_model_hash="unknown",
                    embedding_dimension=0,
                    total_documents=len({chunk.get("meta", {}).get("source", "") for chunk in chunks}),
                    total_chunks=len(chunks),
                    total_size_bytes=0,
                )

                with open(kb_metadata_path, "w", encoding="utf-8") as f:
                    json.dump(metadata.to_dict(), f, ensure_ascii=False, indent=2)
            except Exception as e:
                rag_logger.warning("KB_MANAGER", f"Could not create metadata during migration: {e}")

            rag_logger.info("KB_MANAGER", f"Successfully migrated KB {kb_name} from legacy structure")
            return True
        except Exception as e:
            rag_logger.error("KB_MANAGER", f"Failed to migrate KB {kb_name}: {e}")
            return False

    def get_kb_paths_legacy(self, kb_name: str) -> Tuple[Path, Path, Path]:
        faiss_path = self.index_dir / f"regulations_{kb_name}.faiss"
        metadata_path = self.index_dir / f"meta_{kb_name}.json"
        bm25_path = self.index_dir / f"bm25_{kb_name}.pkl"
        return faiss_path, metadata_path, bm25_path

    def get_kb_paths_new(self, kb_name: str) -> Tuple[Path, Path, Path, Path, Path]:
        paths = self._get_kb_paths(kb_name)
        kb_data_dir, kb_index_dir, faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path = paths
        return faiss_path, metadata_path, bm25_path, kb_config_path, kb_metadata_path

    def is_legacy_structure(self, kb_name: str) -> bool:
        legacy_faiss, legacy_metadata, _ = self.get_kb_paths_legacy(kb_name)
        new_faiss, new_metadata, *_ = self.get_kb_paths_new(kb_name)

        has_legacy = legacy_faiss.exists() and legacy_metadata.exists()
        has_new = new_faiss.exists() and new_metadata.exists()

        if has_legacy and not has_new:
            return True
        elif has_new:
            return False
        else:
            return False

    def auto_migrate_all_legacy(self) -> Dict[str, bool]:
        results: Dict[str, bool] = {}
        for kb_name in self.list_kbs():
            if self.is_legacy_structure(kb_name):
                rag_logger.info("KB_MANAGER", f"Auto-migrating legacy KB: {kb_name}")
                results[kb_name] = self.migrate_legacy_kb(kb_name)
            else:
                results[kb_name] = True
        return results


__all__ = ["KBLegacyMigrationMixin"]
