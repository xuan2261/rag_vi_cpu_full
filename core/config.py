"""
Configuration utilities cho hệ thống RAG tiếng Việt

Cung cấp các hàm để đọc config từ environment variables một cách an toàn.
"""

import os
from pathlib import Path
from typing import Union


def safe_int_from_env(env_var: str, default_value: int, logger=None) -> int:
    """Safely parse integer from environment variable"""
    try:
        value = os.environ.get(env_var, str(default_value))
        value = value.split("#")[0].strip()
        return int(value)
    except (ValueError, TypeError):
        if logger:
            logger.warning(
                "CONFIG", f"Invalid {env_var}, using default: {default_value}"
            )
        return default_value


def safe_float_from_env(env_var: str, default_value: float, logger=None) -> float:
    """Safely parse float from environment variable"""
    try:
        value = os.environ.get(env_var, str(default_value))
        value = value.split("#")[0].strip()
        return float(value)
    except (ValueError, TypeError):
        if logger:
            logger.warning(
                "CONFIG", f"Invalid {env_var}, using default: {default_value}"
            )
        return default_value


def safe_bool_from_env(env_var: str, default_value: bool) -> bool:
    """Safely parse boolean from environment variable"""
    try:
        value = os.environ.get(env_var, "1" if default_value else "0")
        value = value.split("#")[0].strip()
        return value == "1"
    except:
        return default_value


def safe_str_from_env(env_var: str, default_value: str) -> str:
    """Safely get string from environment variable"""
    value = os.environ.get(env_var, default_value)
    return value.split("#")[0].strip()


def load_text_file(path: Path, default: str = "") -> str:
    """Load text file content or return default"""
    if path.exists():
        return path.read_text(encoding="utf-8")
    return default
