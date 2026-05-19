"""KB dataclasses (Phase 04 split from core.kb_manager)."""

from __future__ import annotations

import dataclasses
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

# KB auto-routing: minimum sample queries required before a KB can serve auto-routed
# queries. Below this floor the descriptor is too thin to score reliably.
GO_LIVE_MIN_SAMPLE_QUERIES = 8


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

    # Descriptor fields for KB auto-routing (Phase 1 of kb-auto-routing plan).
    # Reuses existing embedding_model_hash for staleness detection.
    sample_queries: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    descriptor_vector: Optional[List[float]] = None
    go_live: bool = False
    last_descriptor_update: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KBMetadata":
        known_fields = {f.name for f in dataclasses.fields(cls)}
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)

    def can_go_live(self) -> bool:
        """Whether this KB has enough sample_queries to enter the auto-routing pool."""
        return len(self.sample_queries) >= GO_LIVE_MIN_SAMPLE_QUERIES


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
