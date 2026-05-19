"""Knowledge Base manager facade (Phase 04 split).

The implementation lives in core/kb_pkg/* — this module composes the
mixins into the public KBManager class and re-exports the legacy
public surface so existing callers keep working unchanged.

Submodules:
  - core.kb_pkg.models           — KBMetadata, KBConfig dataclasses
  - core.kb_pkg.manager_core     — KBManagerBase (init + path/hash helpers)
  - core.kb_pkg.crud             — KBCrudMixin (list/exists/info/create/delete/...)
  - core.kb_pkg.descriptor_crud  — KBDescriptorCrudMixin (KB auto-routing fields)
  - core.kb_pkg.legacy_migration — KBLegacyMigrationMixin (v1.0->v2.0)
  - core.kb_pkg.statistics       — KBStatisticsMixin (aggregate stats)
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from core.kb_pkg.models import KBConfig, KBMetadata
from core.kb_pkg.manager_core import KBManagerBase
from core.kb_pkg.crud import KBCrudMixin
from core.kb_pkg.descriptor_crud import KBDescriptorCrudMixin
from core.kb_pkg.legacy_migration import KBLegacyMigrationMixin
from core.kb_pkg.statistics import KBStatisticsMixin


class KBManager(
    KBCrudMixin,
    KBDescriptorCrudMixin,
    KBLegacyMigrationMixin,
    KBStatisticsMixin,
    KBManagerBase,
):
    """Advanced Knowledge Base Manager — composed via mixins."""


# Module-level singleton (kept for backward compat with `from core.kb_manager
# import kb_manager`). Reset chain: tests/conftest.py SINGLETON_RESET_REGISTRY.
kb_manager: Optional[KBManager] = None


def get_kb_manager(
    root_dir: Path = None,
    data_dir: Path = None,
    index_dir: Path = None,
) -> KBManager:
    """Get global KB Manager instance."""
    global kb_manager
    if kb_manager is None:
        if root_dir is None or data_dir is None or index_dir is None:
            raise ValueError(
                "KB Manager not initialized. Provide root_dir, data_dir, and index_dir."
            )
        kb_manager = KBManager(root_dir, data_dir, index_dir)
    return kb_manager


__all__ = [
    "KBManager",
    "KBMetadata",
    "KBConfig",
    "get_kb_manager",
]
