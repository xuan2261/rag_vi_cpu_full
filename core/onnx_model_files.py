"""Locate ONNX files and read encoder settings (pooling, prompts, length)."""

from __future__ import annotations

import json
import logging
import platform
import re
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

logger = logging.getLogger(__name__)
__all__ = ["has_onnx_model", "needs_word_segmentation", "resolve_onnx_model_file"]

_INT8_EXACT = ("model_quantized.onnx", "int8_accurate.onnx", "model_int8.onnx", "int8_fast.onnx")
_DEFAULT_MAX_LENGTH = 512
_HUGE_MAX_LENGTH = 8192


def _foreign_arch(low_name: str) -> bool:
    is_arm = platform.machine().lower() in ("arm64", "aarch64")
    return ("arm64" in low_name) != is_arm if ("arm64" in low_name or "avx" in low_name) else False


def _model_rank(name: str, pref: str) -> int:
    low = name.lower()
    # Some repos ship builds that their authors advise against, or builds for
    # another CPU family. Take those only when nothing else exists.
    if "not_recommended" in low or "not_default" in low or _foreign_arch(low):
        return 100
    is_quant = "int8" in low or "quant" in low
    is_fp16 = "fp16" in low
    if pref == "fp32":
        return 0 if low == "model.onnx" else (1 if is_fp16 else (2 if low in _INT8_EXACT else (3 if is_quant else 4)))
    if pref == "fp16":
        return 0 if low == "model_fp16.onnx" else (1 if is_fp16 else (2 if low == "model.onnx" else (3 if low in _INT8_EXACT else (4 if is_quant else 5))))
    if low in _INT8_EXACT:
        return _INT8_EXACT.index(low)
    return len(_INT8_EXACT) if is_quant else (len(_INT8_EXACT) + (1 if low == "model.onnx" else 2))


def resolve_onnx_model_file(model_path: str | Path, quant_preference: str = "int8") -> Optional[Path]:
    """Return the preferred .onnx file for a model file or directory."""
    path = Path(model_path)
    if path.is_file():
        return path if path.suffix.lower() == ".onnx" else None
    if not path.is_dir():
        return None
    pref = (quant_preference or "int8").strip().lower()
    candidates = [
        (_model_rank(entry.name, pref), dir_idx, entry.name, entry)
        for dir_idx, folder in enumerate((path, path / "onnx"))
        if folder.is_dir()
        for entry in folder.iterdir()
        if entry.is_file() and entry.suffix.lower() == ".onnx"
    ]
    return min(candidates, key=lambda item: item[:3])[3] if candidates else None


def _candidate_dirs(model_path: str | Path, onnx_file: Path) -> list[Path]:
    raw_path = Path(model_path)
    model_dir = raw_path if raw_path.is_dir() else raw_path.parent
    seen: set[Path] = set()
    ordered: list[Path] = []
    for folder in (model_dir, onnx_file.parent, onnx_file.parent.parent):
        resolved = folder.resolve()
        if resolved not in seen:
            seen.add(resolved)
            ordered.append(folder)
    return ordered


def _find_tokenizer_json(model_path: str | Path, onnx_file: Path) -> Optional[Path]:
    for folder in _candidate_dirs(model_path, onnx_file):
        if (tok_path := folder / "tokenizer.json").is_file():
            return tok_path
    return None


def has_onnx_model(model_path: str | Path) -> bool:
    """Return True iff model_path resolves to an .onnx file with tokenizer.json."""
    onnx_file = resolve_onnx_model_file(model_path)
    return onnx_file is not None and _find_tokenizer_json(model_path, onnx_file) is not None


def _read_json_dict(path: Path) -> Optional[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _detect_max_length(dirs: Sequence[Path], override: Optional[int]) -> int:
    if override is not None:
        return max(1, int(override))
    cfg = next((d for f in dirs if (d := _read_json_dict(f / "config.json")) is not None), None)
    tok_cfg = next((d for f in dirs if (d := _read_json_dict(f / "tokenizer_config.json")) is not None), None)
    if cfg and cfg.get("model_type") == "roberta" and cfg.get("max_position_embeddings") == 258:
        return 256
    for src, key in ((tok_cfg, "model_max_length"), (cfg, "max_position_embeddings")):
        val = src.get(key) if src else None
        if isinstance(val, (int, float)) and not isinstance(val, bool) and 0 < val <= _HUGE_MAX_LENGTH:
            return int(val)
    return _DEFAULT_MAX_LENGTH


def _detect_pooling(dirs: Sequence[Path], override: Optional[str]) -> str:
    if override is not None:
        mode = override.strip().lower()
        if mode not in ("mean", "cls"):
            raise ValueError(f"Unsupported pooling mode: {override!r}")
        return mode
    for folder in dirs:
        if (data := _read_json_dict(folder / "1_Pooling" / "config.json")) is not None:
            return "cls" if data.get("pooling_mode_cls_token") and not data.get("pooling_mode_mean_tokens") else "mean"
    # Converted repos often drop 1_Pooling; BGE encoders are trained with CLS.
    return "cls" if dirs and "bge" in dirs[0].name.lower() else "mean"


def _detect_prompts(model_path: str | Path, dirs: Sequence[Path]) -> tuple[str, str]:
    """Return the ``(query, document)`` prefixes the model was trained with."""
    for folder in dirs:
        data = _read_json_dict(folder / "config_sentence_transformers.json") or {}
        prompts = data.get("prompts")
        if isinstance(prompts, dict) and any(prompts.values()):
            query = prompts.get("query") or ""
            doc = prompts.get("document") or prompts.get("passage") or ""
            if query or doc:
                return str(query), str(doc)
    if "e5" in re.split(r"[^a-z0-9]+", Path(model_path).name.lower()):
        return "query: ", "passage: "
    return "", ""


def needs_word_segmentation(dirs: Sequence[Path]) -> bool:
    """PhoBERT-based encoders expect ``học_viên`` instead of ``học viên``."""
    cfg = next((d for f in dirs if (d := _read_json_dict(f / "config.json")) is not None), None) or {}
    return cfg.get("model_type") == "roberta" and cfg.get("max_position_embeddings") == 258


def _load_segmenter(dirs: Sequence[Path]) -> Optional[Callable[[str], str]]:
    if not needs_word_segmentation(dirs):
        return None
    try:
        from pyvi import ViTokenizer

        return ViTokenizer.tokenize
    except ImportError:
        logger.warning(
            "Model PhoBERT cần tách từ nhưng chưa cài pyvi: độ chính xác sẽ giảm. "
            "Cài `pip install pyvi` rồi rebuild index, hoặc đổi model khác."
        )
        return None
