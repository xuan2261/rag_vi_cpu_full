"""Chitchat pre-router gate — Phase 5 of kb-auto-routing plan.

Two-tier classifier sitting in front of the KB router:

1. Keyword whitelist  — diacritic-robust, lowercase, length-bounded so a
   greeting that is followed by a real KB question (e.g. "Xin chào, điều
   kiện tốt nghiệp là gì?") is *not* misclassified as chitchat.
2. Centroid distance  — when the keyword path misses but an embedding model
   is available, compare the query embedding against the mean-pooled vector
   of the sample chitchat utterances.
"""

from __future__ import annotations

import re
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

import numpy as np


def _strip_diacritics(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _normalize_query(text: str) -> str:
    norm = _strip_diacritics(text or "").lower().strip()
    norm = re.sub(r"[^\w\s]", " ", norm, flags=re.UNICODE)
    norm = re.sub(r"\s+", " ", norm).strip()
    return norm


# Diacritic-stripped interrogative markers. A query carrying any of these (or a
# literal "?") is asking for information and must never be swallowed as chitchat
# by a substring keyword match (e.g. greeting "hi" inside "chi phí" = cost).
_QUESTION_MARKERS = ("gi", "nao", "bao nhieu", "the nao", "khi nao", "o dau", "tai sao", "vi sao")


def _has_question_marker(query: str) -> bool:
    if "?" in (query or ""):
        return True
    norm = _normalize_query(query)
    if not norm:
        return False
    tokens = set(norm.split())
    for marker in _QUESTION_MARKERS:
        if " " in marker:
            if marker in norm:
                return True
        elif marker in tokens:
            return True
    return False


def _word_count(text: str) -> int:
    if not text:
        return 0
    return len(text.split())


def load_chitchat_config(path: Union[str, Path]) -> Dict[str, Any]:
    """Load a chitchat YAML file with the schema documented in phase-05."""
    import yaml  # local import keeps module import cost low

    raw = Path(path).read_text(encoding="utf-8")
    data = yaml.safe_load(raw) or {}
    return {
        "keywords": list(data.get("keywords") or []),
        "samples": list(data.get("samples") or []),
        "threshold": float(data.get("threshold", 0.2)),
        "response_keywords": dict(data.get("response_keywords") or {}),
        "canned_responses": dict(data.get("canned_responses") or {"default": ""}),
    }


class ChitchatGate:
    """Two-tier chitchat classifier.

    Keyword path costs <1ms; centroid path requires an embedding model and is
    skipped silently when none is wired (e.g., in unit tests).
    """

    def __init__(self, config: Dict[str, Any], embedding_model: Any = None):
        self.config = dict(config or {})
        self.embedding_model = embedding_model
        self.threshold = float(self.config.get("threshold", 0.2))

        self._keywords_norm: List[str] = [
            _normalize_query(k) for k in (self.config.get("keywords") or [])
        ]
        self._keywords_norm = [k for k in self._keywords_norm if k]

        self._response_keywords: Dict[str, List[str]] = {
            key: [_normalize_query(p) for p in patterns or []]
            for key, patterns in (self.config.get("response_keywords") or {}).items()
        }
        self._canned: Dict[str, str] = dict(
            self.config.get("canned_responses") or {"default": ""}
        )

        samples: List[str] = list(self.config.get("samples") or [])
        self.centroid: Optional[np.ndarray] = self._build_centroid(samples)

    def _build_centroid(self, samples: Sequence[str]) -> Optional[np.ndarray]:
        if not samples or self.embedding_model is None:
            return None
        try:
            vectors = [
                np.asarray(self.embedding_model.encode(s), dtype=np.float32)
                for s in samples
            ]
        except Exception:
            return None
        if not vectors:
            return None
        stacked = np.vstack(vectors)
        return stacked.mean(axis=0).astype(np.float32)

    def rebuild_centroid(self, embedding_model: Any) -> None:
        """Rebuild the centroid representation when embedding model changes."""
        self.embedding_model = embedding_model
        samples: List[str] = list(self.config.get("samples") or [])
        self.centroid = self._build_centroid(samples)

    def _keyword_match(self, query: str) -> bool:
        # A substantive question (carries ? or an interrogative marker) is never
        # chitchat — guards against a greeting keyword matching as a substring of
        # a real short question (e.g. "hi" inside "chi phí").
        if _has_question_marker(query):
            return False
        norm = _normalize_query(query)
        if not norm:
            return False
        for kw in self._keywords_norm:
            if not kw:
                continue
            if norm == kw:
                return True
            kw_words = _word_count(kw)
            if kw not in norm:
                if not all(token in norm for token in kw.split()):
                    continue
            extra_budget = max(1, kw_words // 2 + 1)
            if _word_count(norm) <= kw_words + extra_budget:
                return True
        return False

    def _centroid_distance(
        self, query_emb_or_text: Union[str, np.ndarray]
    ) -> float:
        if self.centroid is None:
            return float("inf")
        if isinstance(query_emb_or_text, str):
            if self.embedding_model is None:
                return float("inf")
            vec = np.asarray(
                self.embedding_model.encode(query_emb_or_text), dtype=np.float32
            )
        else:
            vec = np.asarray(query_emb_or_text, dtype=np.float32)
            
        if vec.shape[-1] != self.centroid.shape[-1]:
            from core.rag_logger import rag_logger
            rag_logger.warning(
                "CHITCHAT",
                f"embedding dim mismatch — gate disabled until rebuild (query dim {vec.shape[-1]} != centroid dim {self.centroid.shape[-1]})"
            )
            return float("inf")
            
        norm_vec = float(np.linalg.norm(vec))
        norm_centroid = float(np.linalg.norm(self.centroid))
        if norm_vec <= 0 or norm_centroid <= 0:
            return float("inf")
        cosine = float(np.dot(vec, self.centroid) / (norm_vec * norm_centroid))
        return 1.0 - cosine

    def is_chitchat(
        self,
        query: str,
        query_embedding: Optional[np.ndarray] = None,
    ) -> bool:
        if self._keyword_match(query):
            return True
        if self.centroid is None:
            return False
        if query_embedding is not None:
            distance = self._centroid_distance(query_embedding)
        else:
            if self.embedding_model is None:
                return False
            distance = self._centroid_distance(query)
        return distance <= self.threshold

    def get_response(self, query: str) -> str:
        norm = _normalize_query(query)
        for template_key, patterns in self._response_keywords.items():
            for pattern in patterns:
                if pattern and pattern in norm:
                    return self._canned.get(template_key, self._canned.get("default", ""))
        return self._canned.get("default", "")


_chitchat_gate: Optional[ChitchatGate] = None


def get_chitchat_gate() -> Optional[ChitchatGate]:
    return _chitchat_gate


def set_chitchat_gate(gate: Optional[ChitchatGate]) -> None:
    global _chitchat_gate
    _chitchat_gate = gate


__all__ = [
    "ChitchatGate",
    "load_chitchat_config",
    "get_chitchat_gate",
    "set_chitchat_gate",
]
