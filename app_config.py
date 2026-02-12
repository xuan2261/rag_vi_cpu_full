"""Backwards-compatible import shim. Use `from core.app_config import ...` instead."""
import warnings
warnings.warn(
    "Import from 'app_config' is deprecated. Use 'from core.app_config import ...' instead.",
    DeprecationWarning, stacklevel=2
)
from core.app_config import *  # noqa: F401,F403
from core.app_config import AppConfigManager, get_app_config  # noqa: F401
