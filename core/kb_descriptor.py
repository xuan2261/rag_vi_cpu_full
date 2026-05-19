"""DescriptorBuilder — utility for KB auto-routing descriptors.

Phase 1 of plans/260519-2145-kb-auto-routing/. Computes the text representation
used to embed a KB descriptor, validates descriptor completeness, and hashes
the embedding model file so we can detect drift between the descriptor vector
and the model that produced it.

Pure utility class with @staticmethod methods; no state, no I/O outside hash.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List, Tuple

from core.kb_pkg.models import GO_LIVE_MIN_SAMPLE_QUERIES, KBMetadata
from core.rag_logger import rag_logger


class DescriptorBuilder:
    """Compute descriptor text, validate descriptor fields, and hash the model file."""

    @staticmethod
    def compute_descriptor_text(metadata: KBMetadata) -> str:
        """Concatenate KB descriptor-relevant fields into a single text blob.

        The result is the input we embed to obtain `descriptor_vector`. Layout:
            <display_name>
            <description>
            Sample queries:
            - q1
            - q2
            ...
            Tags: t1, t2, ...
        Empty fields are skipped silently.
        """
        parts: List[str] = []
        if metadata.display_name:
            parts.append(metadata.display_name.strip())
        if metadata.description:
            parts.append(metadata.description.strip())
        if metadata.sample_queries:
            parts.append("Sample queries:")
            parts.extend(f"- {q}" for q in metadata.sample_queries)
        if metadata.tags:
            parts.append("Tags: " + ", ".join(metadata.tags))
        return "\n".join(parts)

    @staticmethod
    def validate_descriptor(metadata: KBMetadata) -> Tuple[bool, List[str]]:
        """Return (is_valid, errors). Empty errors list means descriptor is ready to go live."""
        errors: List[str] = []
        if not metadata.description or not metadata.description.strip():
            errors.append("description is empty")
        n = len(metadata.sample_queries)
        if n == 0:
            errors.append("sample_queries is empty")
        elif n < GO_LIVE_MIN_SAMPLE_QUERIES:
            errors.append(
                f"sample_queries has {n} entries, minimum {GO_LIVE_MIN_SAMPLE_QUERIES} required"
            )
        return (not errors, errors)

    @staticmethod
    def compute_embedding_model_hash(model_path: str) -> str:
        """Hash the embedding model so we can detect drift later.

        Mirrors KBManagerBase._calculate_model_hash so descriptor staleness checks
        compare against the same hash format that lives in KBMetadata.embedding_model_hash.
        """
        try:
            p = Path(model_path)
            if p.is_file():
                with open(p, "rb") as f:
                    return hashlib.md5(f.read()).hexdigest()
            if p.is_dir():
                config = p / "config.json"
                if config.exists():
                    with open(config, "rb") as f:
                        return hashlib.md5(f.read()).hexdigest()
                stat = p.stat()
                content = f"{p.name}_{stat.st_mtime}".encode()
                return hashlib.md5(content).hexdigest()
            return "unknown"
        except Exception as e:
            rag_logger.warning(
                "KB_DESCRIPTOR",
                f"Could not compute embedding model hash for {model_path}: {e}",
            )
            return "unknown"


__all__ = ["DescriptorBuilder"]
