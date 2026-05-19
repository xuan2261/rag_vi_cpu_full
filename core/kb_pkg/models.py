"""KB dataclasses (Phase 04 split from core.kb_manager)."""

from __future__ import annotations

import dataclasses
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional


@dataclass
class KBMetadata:
    """Metadata structure for Knowledge Base."""
    name: str
    display_name: str
    description: str
    created_at: str
    updated_at: str

    embedding_model_name: str
    embedding_model_path: str
    embedding_model_hash: str
    embedding_dimension: int

    total_documents: int
    total_chunks: int
    total_size_bytes: int

    index_version: str = "2.0"
    faiss_index_type: str = "IndexFlatIP"
    chunk_size: int = 1200
    chunk_overlap: int = 200

    last_build_time: Optional[str] = None
    build_duration_seconds: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KBMetadata":
        known_fields = {f.name for f in dataclasses.fields(cls)}
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)


@dataclass
class KBConfig:
    """Configuration for Knowledge Base."""
    name: str
    data_path: str
    index_path: str

    chunk_size: int = 1200
    chunk_overlap: int = 200
    batch_size: int = 64

    custom_settings: Dict[str, Any] = None

    def __post_init__(self):
        if self.custom_settings is None:
            self.custom_settings = {}


__all__ = ["KBMetadata", "KBConfig"]
