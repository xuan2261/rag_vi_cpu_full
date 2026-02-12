"""Backwards-compatible import shim. Use `from core.rag_debugger import ...` instead."""
import warnings
warnings.warn(
    "Import from 'rag_debugger' is deprecated. Use 'from core.rag_debugger import ...' instead.",
    DeprecationWarning, stacklevel=2
)
from core.rag_debugger import *  # noqa: F401,F403
from core.rag_debugger import rag_debugger  # noqa: F401
