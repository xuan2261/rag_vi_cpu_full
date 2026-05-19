"""KB statistics aggregation (Phase 04 split from core.kb_manager)."""

from __future__ import annotations

from typing import Any, Dict


class KBStatisticsMixin:
    """Aggregate stats across all knowledge bases."""

    def get_statistics(self) -> Dict[str, Any]:
        stats: Dict[str, Any] = {
            "total_kbs": 0,
            "legacy_kbs": 0,
            "new_structure_kbs": 0,
            "total_documents": 0,
            "total_chunks": 0,
            "total_size_bytes": 0,
            "embedding_models": set(),
            "kbs_by_model": {},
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
                        stats["kbs_by_model"].setdefault(model_name, []).append(kb_name)

        stats["embedding_models"] = list(stats["embedding_models"])
        return stats


__all__ = ["KBStatisticsMixin"]
