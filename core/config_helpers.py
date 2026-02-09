"""
Utility functions de doc config tu environment variables mot cach an toan.
Thay the 3 bo ham trung lap: core/config.py, index_and_run.py, config_manager.py
"""

import os
from pathlib import Path


def safe_int(env_var: str, default: int, logger=None) -> int:
    """Doc so nguyen tu env var, tra ve default neu loi"""
    try:
        value = os.environ.get(env_var, str(default))
        value = value.split("#")[0].strip()  # Bo comment inline
        return int(value)
    except (ValueError, TypeError):
        if logger:
            logger.warning("CONFIG", f"Invalid {env_var}, using default: {default}")
        return default


def safe_float(env_var: str, default: float, logger=None) -> float:
    """Doc so thuc tu env var, tra ve default neu loi"""
    try:
        value = os.environ.get(env_var, str(default))
        value = value.split("#")[0].strip()
        return float(value)
    except (ValueError, TypeError):
        if logger:
            logger.warning("CONFIG", f"Invalid {env_var}, using default: {default}")
        return default


def safe_float_range(
    env_var: str, default: float, min_val: float, max_val: float, logger=None
) -> float:
    """Doc so thuc tu env var voi kiem tra khoang [min_val, max_val]"""
    value = safe_float(env_var, default, logger)
    if value < min_val or value > max_val:
        if logger:
            logger.warning(
                "CONFIG",
                f"{env_var}={value} out of range [{min_val}, {max_val}], using default: {default}",
            )
        return default
    return value


def safe_bool(env_var: str, default: bool) -> bool:
    """Doc boolean tu env var. Nhan: true/1/yes/on"""
    val = os.environ.get(env_var, str(default)).lower().split("#")[0].strip()
    return val in ("true", "1", "yes", "on")


def safe_str(env_var: str, default: str) -> str:
    """Doc string tu env var, bo comment inline"""
    value = os.environ.get(env_var, default)
    return value.split("#")[0].strip()


def load_text_file(path: Path, default: str = "") -> str:
    """Doc noi dung file text, tra ve default neu khong ton tai"""
    if path.exists():
        return path.read_text(encoding="utf-8")
    return default
