"""PyTorch-free ONNX INT8 embedding backend using onnxruntime + tokenizers."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Optional, Sequence, Union

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from core.onnx_model_files import (
    _candidate_dirs,
    _detect_max_length,
    _detect_pooling,
    _detect_prompts,
    _find_tokenizer_json,
    _load_segmenter,
    has_onnx_model,
    resolve_onnx_model_file,
)

logger = logging.getLogger(__name__)
__all__ = ["OnnxInt8Embedding", "has_onnx_model", "resolve_onnx_model_file"]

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
        # Exports such as EmbeddingGemma add dense layers after pooling; only this
        # output includes them. Pooling the first output would be silently wrong.
        outputs = [getattr(out, "name", "") for out in getattr(self._session, "get_outputs", list)()]
        self._output_names = ["sentence_embedding"] if "sentence_embedding" in outputs else None
        self.query_prefix, self.document_prefix = _detect_prompts(model_path, dirs)
        self._segment = _load_segmenter(dirs)
        logger.info(
            "Loaded ONNX embedding %s (max_len=%d, pooling=%s, query_prefix=%r)",
            onnx_file.name, self.max_length, self._pooling, self.query_prefix,
        )

    def encode_documents(self, sentences: Sequence[str], **kwargs: Any) -> np.ndarray:
        """Encode passages for the index (document prefix instead of query prefix)."""
        return self.encode(sentences, prefix=self.document_prefix, **kwargs)

    def encode(
        self,
        sentences: Union[str, Sequence[str]],
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
        prefix: Optional[str] = None,
        **kwargs: Any,
    ) -> np.ndarray:
        """Encode queries by default; use :meth:`encode_documents` for passages."""
        del show_progress_bar, kwargs
        is_single = isinstance(sentences, str)
        texts = [sentences] if is_single else list(sentences)
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        lead = self.query_prefix if prefix is None else prefix
        if self._segment is not None:
            texts = [self._segment(str(t)) for t in texts]
        if lead:
            texts = [f"{lead}{t}" for t in texts]
        n = len(texts)
        step = max(1, int(batch_size))
        order = sorted(range(n), key=lambda i: len(str(texts[i]))) if n > step else None
        ordered_texts = [str(texts[i]) for i in order] if order is not None else [str(t) for t in texts]
        chunks: list[np.ndarray] = []
        for idx in range(0, n, step):
            encodings = self._tokenizer.encode_batch(ordered_texts[idx : idx + step])
            raw = np.asarray(self._session.run(self._output_names, _build_feeds(encodings, self._input_names))[0], dtype=np.float32)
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
