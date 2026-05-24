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


def precompute_for_kb(
    kb_name: str,
    embedding,
    kb_manager,
    *,
    current_hash: Optional[str] = None,
    expected_go_live: bool = False,
) -> bool:
    """Pre-computes descriptor vector for a KB and persists it atomically.
    Re-reads metadata under lock to ensure it hasn't changed.
    """
    if not kb_manager.kb_exists(kb_name):
        rag_logger.warning("KB_DESCRIPTOR", f"precompute_for_kb: KB {kb_name} not found")
        return False
        
    kb_info = kb_manager.get_kb_info(kb_name) or {}
    metadata_dict = kb_info.get("metadata")
    if not metadata_dict:
        return False
    try:
        metadata = KBMetadata.from_dict(metadata_dict)
    except Exception:
        return False
        
    descriptor_text = DescriptorBuilder.compute_descriptor_text(metadata)
    if not descriptor_text:
        return False
        
    if current_hash is None:
        from routes.state import get_app_state
        try:
            state = get_app_state()
            current_hash = DescriptorBuilder.compute_embedding_model_hash(state.current_emb_path)
        except Exception:
            current_hash = None
            
    try:
        embedded = embedding.encode(descriptor_text)
        new_vec = [float(x) for x in embedded]
        
        success = kb_manager.set_descriptor_vector(
            kb_name,
            new_vec,
            hash=current_hash,
            expected_go_live=expected_go_live,
        )
        return success
    except Exception as e:
        rag_logger.warning("KB_DESCRIPTOR", f"Failed eager precompute for {kb_name}: {e}", exc_info=True)
        return False


from typing import Optional

__all__ = ["DescriptorBuilder", "precompute_for_kb"]

