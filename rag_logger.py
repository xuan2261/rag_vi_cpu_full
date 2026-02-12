"""Backwards-compatible import shim. Use `from core.rag_logger import ...` instead."""
import warnings
warnings.warn(
    "Import from 'rag_logger' is deprecated. Use 'from core.rag_logger import ...' instead.",
    DeprecationWarning, stacklevel=2
)
from core.rag_logger import *  # noqa: F401,F403
from core.rag_logger import rag_logger  # noqa: F401
