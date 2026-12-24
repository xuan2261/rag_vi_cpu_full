"""PyTorch-free ONNX INT8 embedding backend using onnxruntime + tokenizers."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional, Sequence, Union

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

logger = logging.getLogger(__name__)
__all__ = ["OnnxInt8Embedding", "has_onnx_model", "resolve_onnx_model_file"]

_INT8_EXACT = ("model_quantized.onnx", "int8_accurate.onnx", "model_int8.onnx", "int8_fast.onnx")
_DEFAULT_MAX_LENGTH = 512
_HUGE_MAX_LENGTH = 8192


def _model_rank(name: str, pref: str) -> int:
    low = name.lower()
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
    return "mean"


def _detect_pad_token(tokenizer: Any) -> tuple[int, str]:
    for token in ("[PAD]", "<pad>", "pad"):
        if (tid := tokenizer.token_to_id(token)) is not None:
            return int(tid), token
    return 0, "[PAD]"


def _load_tokenizer(tok_path: Path, max_length: int) -> Any:
    """Load tokenizer.json with truncation and forced dynamic padding (0.x & 1.x)."""
    tok = Tokenizer.from_file(str(tok_path))
    if hasattr(tok, "enable_truncation"):
        tok.enable_truncation(max_length=max_length)
        pad_cfg = getattr(tok, "padding", None)
        if isinstance(pad_cfg, dict) and "pad_id" in pad_cfg:
            kwargs: dict[str, Any] = {
                "pad_id": pad_cfg["pad_id"],
                "pad_token": pad_cfg.get("pad_token", "[PAD]"),
                "length": None,
            }
            if "direction" in pad_cfg:
                kwargs["direction"] = pad_cfg["direction"]
            if "pad_type_id" in pad_cfg:
                kwargs["pad_type_id"] = pad_cfg["pad_type_id"]
            tok.enable_padding(**kwargs)
        else:
            pad_id, pad_tok = _detect_pad_token(tok)
            tok.enable_padding(pad_id=pad_id, pad_token=pad_tok, length=None)
        return tok
    from tokenizers import Padding, Truncation

    tok.truncation = Truncation(max_length=max_length)
    existing = tok.padding
    if existing is not None:
        tok.padding = Padding(
            direction=existing.direction,
            pad_id=existing.pad_id,
            pad_token=existing.pad_token,
            pad_type_id=existing.pad_type_id,
            length=None,
        )
    else:
        pad_id, pad_tok = _detect_pad_token(tok.compile())
        tok.padding = Padding(pad_id=pad_id, pad_token=pad_tok, length=None)
    return tok.compile()


def _resolve_num_threads(num_threads: Optional[int] = None) -> int:
    if num_threads is not None and int(num_threads) > 0:
        return int(num_threads)
    env_threads = os.environ.get("ORT_NUM_THREADS", "").strip()
    if env_threads:
        try:
            if (val := int(env_threads)) > 0:
                return val
        except ValueError:
            pass
    env_backend = os.environ.get("LLM_BACKEND", "").strip().lower()
    env_url = os.environ.get("LLAMA_SERVER_URL", "").strip()
    cfg_backend, cfg_url, cfg_threads = "", "", 0
    try:
        from core.config_values import get_config

        cfg = get_config()
        cfg_threads = int(getattr(cfg, "N_THREADS", 0) or 0)
        cfg_backend = str(getattr(cfg, "LLM_BACKEND", "") or "").strip().lower()
        cfg_url = str(getattr(cfg, "LLAMA_SERVER_URL", "") or "").strip()
    except Exception:
        pass
    base = cfg_threads if cfg_threads > 0 else max(1, os.cpu_count() or 1)
    if cfg_backend == "llama_server" or env_backend == "llama_server" or cfg_url or env_url:
        return max(1, min(4, base // 2))
    return base


def _create_ort_session(onnx_file: Path, num_threads: Optional[int] = None) -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = _resolve_num_threads(num_threads)
    opts.inter_op_num_threads = 1
    opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    try:
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    except Exception:
        pass
    if os.environ.get("ORT_DISABLE_MEM_ARENA", "0").strip() == "1":
        opts.enable_cpu_mem_arena = False
    return ort.InferenceSession(str(onnx_file), sess_options=opts, providers=["CPUExecutionProvider"])


def _build_feeds(encodings: Sequence[Any], input_names: set[str]) -> dict[str, np.ndarray]:
    candidates = {
        "input_ids": np.asarray([e.ids for e in encodings], dtype=np.int64),
        "attention_mask": np.asarray([e.attention_mask for e in encodings], dtype=np.int64),
        "token_type_ids": np.asarray([e.type_ids for e in encodings], dtype=np.int64),
    }
    return {name: arr for name, arr in candidates.items() if name in input_names}


class OnnxInt8Embedding:
    """SentenceTransformer-compatible ONNX CPU embedding backend."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        max_length: Optional[int] = None,
        num_threads: Optional[int] = None,
        quant_preference: str = "int8",
        pooling: Optional[str] = None,
    ) -> None:
        onnx_file = resolve_onnx_model_file(model_path, quant_preference=quant_preference)
        if onnx_file is None:
            raise FileNotFoundError(f"No ONNX model file found under: {model_path}")
        tok_path = _find_tokenizer_json(model_path, onnx_file)
        if tok_path is None:
            raise FileNotFoundError(f"tokenizer.json not found for ONNX model: {model_path}")
        dirs = _candidate_dirs(model_path, onnx_file)
        self.model_path = Path(model_path)
        self.onnx_file = onnx_file
        self.max_length = _detect_max_length(dirs, max_length)
        self._pooling = _detect_pooling(dirs, pooling)
        self._tokenizer = _load_tokenizer(tok_path, self.max_length)
        self._session = _create_ort_session(onnx_file, num_threads=num_threads)
        self._input_names = {inp.name for inp in self._session.get_inputs()}
        logger.info("Loaded ONNX embedding %s (max_len=%d, pooling=%s)", onnx_file.name, self.max_length, self._pooling)

    def encode(
        self,
        sentences: Union[str, Sequence[str]],
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
        **kwargs: Any,
    ) -> np.ndarray:
        del show_progress_bar, kwargs
        is_single = isinstance(sentences, str)
        texts = [sentences] if is_single else list(sentences)
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        n = len(texts)
        step = max(1, int(batch_size))
        order = sorted(range(n), key=lambda i: len(str(texts[i]))) if n > step else None
        ordered_texts = [str(texts[i]) for i in order] if order is not None else [str(t) for t in texts]
        chunks: list[np.ndarray] = []
        for idx in range(0, n, step):
            encodings = self._tokenizer.encode_batch(ordered_texts[idx : idx + step])
            raw = np.asarray(self._session.run(None, _build_feeds(encodings, self._input_names))[0], dtype=np.float32)
            if raw.ndim == 2:
                pooled = raw
            elif raw.ndim == 3:
                if self._pooling == "cls":
                    pooled = raw[:, 0, :]
                else:
                    mask = np.asarray([e.attention_mask for e in encodings], dtype=np.float32)[..., None]
                    pooled = np.sum(raw * mask, axis=1) / np.clip(np.sum(mask, axis=1), 1e-9, None)
            else:
                raise ValueError(f"Unexpected ONNX embedding output shape: {raw.shape}")
            chunks.append(pooled)
        vecs = np.concatenate(chunks, axis=0).astype(np.float32, copy=False)
        if order is not None:
            unsorted = np.empty_like(vecs)
            unsorted[order] = vecs
            vecs = unsorted
        if normalize_embeddings:
            vecs = (vecs / np.clip(np.linalg.norm(vecs, axis=-1, keepdims=True), 1e-12, None)).astype(np.float32, copy=False)
        return vecs[0] if is_single else vecs
