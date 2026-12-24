"""PyTorch-free ONNX INT8 cross-encoder reranker backend."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional, Sequence, Union

import numpy as np

from core.onnx_embedding import (
    _build_feeds,
    _create_ort_session,
    _find_tokenizer_json,
    _load_tokenizer,
    resolve_onnx_model_file,
)

logger = logging.getLogger(__name__)

__all__ = ["OnnxInt8Reranker"]


def _sigmoid(scores: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(scores, -60.0, 60.0)))


def _softmax_pos(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp[:, 1] / np.sum(exp, axis=1)


def _normalize_pairs(sentence_pairs: Any) -> tuple[bool, list[tuple[str, str]]]:
    if not isinstance(sentence_pairs, (list, tuple)):
        raise TypeError("sentence_pairs must be a pair (q, d) or a sequence of pairs")
    if len(sentence_pairs) == 0:
        return False, []
    if (
        len(sentence_pairs) == 2
        and isinstance(sentence_pairs[0], str)
        and isinstance(sentence_pairs[1], str)
    ):
        return True, [(sentence_pairs[0], sentence_pairs[1])]
    return False, [(str(q), str(d)) for q, d in sentence_pairs]


class OnnxInt8Reranker:
    """FlagReranker-compatible ONNX CPU cross-encoder reranker."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        max_length: int = 512,
        num_threads: Optional[int] = None,
        quant_preference: str = "int8",
    ) -> None:
        onnx_file = resolve_onnx_model_file(model_path, quant_preference=quant_preference)
        if onnx_file is None:
            raise FileNotFoundError(f"No ONNX model file found under: {model_path}")
        tok_path = _find_tokenizer_json(model_path, onnx_file)
        if tok_path is None:
            raise FileNotFoundError(f"tokenizer.json not found for ONNX model: {model_path}")
        self.model_path = Path(model_path)
        self.onnx_file = onnx_file
        self.max_length = max(1, int(max_length))
        self._tokenizer = _load_tokenizer(tok_path, self.max_length)
        self._session = _create_ort_session(onnx_file, num_threads=num_threads)
        self._input_names = {inp.name for inp in self._session.get_inputs()}
        logger.info("Loaded ONNX reranker %s (max_len=%d)", onnx_file.name, self.max_length)

    def compute_score(
        self,
        sentence_pairs: Union[Sequence[str], Sequence[Sequence[str]]],
        normalize: bool = True,
        batch_size: int = 4,
        **kwargs: Any,
    ) -> Union[float, list[float]]:
        del kwargs
        is_single, pairs = _normalize_pairs(sentence_pairs)
        if not pairs:
            return []
        n = len(pairs)
        step = max(1, int(batch_size))
        if n > step:
            order = sorted(range(n), key=lambda i: len(pairs[i][0]) + len(pairs[i][1]))
            ordered_pairs = [pairs[i] for i in order]
        else:
            order = None
            ordered_pairs = pairs
        scores = [0.0] * n
        for idx in range(0, n, step):
            batch = ordered_pairs[idx : idx + step]
            encodings = self._tokenizer.encode_batch(batch)
            feeds = _build_feeds(encodings, self._input_names)
            logits = np.asarray(self._session.run(None, feeds)[0], dtype=np.float32)
            if logits.ndim == 2 and logits.shape[1] == 2:
                vals = _softmax_pos(logits) if normalize else logits[:, 1]
            elif logits.ndim == 2 and logits.shape[1] == 1:
                raw = logits[:, 0]
                vals = _sigmoid(raw) if normalize else raw
            elif logits.ndim == 1:
                vals = _sigmoid(logits) if normalize else logits
            else:
                raise ValueError(f"Unexpected ONNX reranker output shape: {logits.shape}")
            for offset, val in enumerate(vals.tolist()):
                scores[order[idx + offset] if order is not None else idx + offset] = float(val)
        return scores[0] if is_single else scores
