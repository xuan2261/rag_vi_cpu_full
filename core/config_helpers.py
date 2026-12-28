"""
Utility functions de doc config tu environment variables mot cach an toan.
Thay the 3 bo ham trung lap: core/config.py, index_and_run.py, config_manager.py
"""

import os
from pathlib import Path


def first_existing(folder: Path, *names: str) -> str:
    """Duong dan dau tien ton tai trong folder; khong co thi tra ve ten cuoi (cu nhat)."""
    return str(next((folder / n for n in names if (folder / n).exists()), folder / names[-1]))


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


def resolve_model_profile_target(llm_path: str = "") -> str:
    """Resolve model identifier string for profile matching (handles llama-server URLs)."""
    raw = (llm_path or "").strip()
    if raw and not raw.lower().startswith(("http://", "https://")):
        return raw

    for env_key in ("LLM_MODEL_PROFILE", "LLM_MODEL_NAME"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val

    try:
        from core.model_initializer import get_active_llm_model_hint

        hint = (get_active_llm_model_hint() or "").strip()
        if hint:
            return hint
    except Exception:
        pass

    gguf_env = os.environ.get("GGUF_PATH", "").strip()
    if gguf_env:
        return gguf_env

    return raw

