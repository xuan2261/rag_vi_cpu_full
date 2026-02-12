"""Backwards-compatible import shim. Use `from core.kb_manager import ...` instead."""
import warnings
warnings.warn(
    "Import from 'kb_manager' is deprecated. Use 'from core.kb_manager import ...' instead.",
    DeprecationWarning, stacklevel=2
)
from core.kb_manager import *  # noqa: F401,F403
from core.kb_manager import get_kb_manager  # noqa: F401
