"""Backwards-compatible import shim. Use `from core.model_performance_tracker import ...` instead."""
import warnings
warnings.warn(
    "Import from 'model_performance_tracker' is deprecated. Use 'from core.model_performance_tracker import ...' instead.",
    DeprecationWarning, stacklevel=2
)
from core.model_performance_tracker import *  # noqa: F401,F403
from core.model_performance_tracker import ModelInfo, model_tracker  # noqa: F401
