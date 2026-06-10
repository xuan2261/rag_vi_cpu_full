"""Backward-compatible alias for the canonical atomic text-write helper.

The durable implementation (unique temp name, Windows replace retry, parent-dir
fsync on POSIX) lives in `core.atomic_write`. This module re-exports it so the
two historical call paths share one implementation.
"""

from core.atomic_write import _write_text_atomic

__all__ = ["_write_text_atomic"]
