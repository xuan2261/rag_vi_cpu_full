"""KBManager base class with init + path/hash helpers (Phase 04 split)."""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path
from typing import Tuple

from core.rag_logger import rag_logger


class KBManagerBase:
    """Init + low-level helpers used by every KBManager mixin."""

    def __init__(self, root_dir: Path, data_dir: Path, index_dir: Path):
        self.root_dir = Path(root_dir)
        self.data_dir = Path(data_dir)
        self.index_dir = Path(index_dir)
        self.lock = threading.Lock()

        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.index_dir.mkdir(parents=True, exist_ok=True)

        rag_logger.info(
            "KB_MANAGER",
            f"Initialized KB Manager - data: {self.data_dir}, index: {self.index_dir}",
        )

    def _get_kb_paths(
        self, kb_name: str
    ) -> Tuple[Path, Path, Path, Path, Path, Path, Path]:
        """Return all paths for a Knowledge Base."""
        kb_data_dir = (
            self.data_dir / kb_name if kb_name != "default" else self.data_dir
        )
        kb_index_dir = self.index_dir / kb_name

        faiss_path = kb_index_dir / "regulations.faiss"
        metadata_path = kb_index_dir / "metadata.json"
        bm25_path = kb_index_dir / "bm25.pkl"
        kb_config_path = kb_index_dir / "kb_config.json"
        kb_metadata_path = kb_index_dir / "kb_metadata.json"

        return (
            kb_data_dir,
            kb_index_dir,
            faiss_path,
            metadata_path,
            bm25_path,
            kb_config_path,
            kb_metadata_path,
        )

    def _calculate_model_hash(self, model_path: str) -> str:
        """Calculate hash for embedding model to detect changes."""
        try:
            model_path_obj = Path(model_path)
            if model_path_obj.is_file():
                with open(model_path_obj, "rb") as f:
                    return hashlib.md5(f.read()).hexdigest()
            elif model_path_obj.is_dir():
                config_file = model_path_obj / "config.json"
                if config_file.exists():
                    with open(config_file, "rb") as f:
                        return hashlib.md5(f.read()).hexdigest()
                else:
                    stat = model_path_obj.stat()
                    content = f"{model_path_obj.name}_{stat.st_mtime}".encode()
                    return hashlib.md5(content).hexdigest()
            else:
                return "unknown"
        except Exception as e:
            rag_logger.warning(
                "KB_MANAGER",
                f"Could not calculate model hash for {model_path}: {e}",
            )
            return "unknown"


__all__ = ["KBManagerBase"]
