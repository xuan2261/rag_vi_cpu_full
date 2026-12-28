"""Stateless text basics (Phase 04 split from core.text_processing).

Tiny pure functions used directly across the codebase: normalize_text,
tokenize_vi, estimate_tokens, nice_title, plus the hot-path regex
patterns shared with the streaming orchestrator and clean_response.
"""

from __future__ import annotations

import os
import re
import unicodedata
from typing import List


# Pre-compiled hot-path regex patterns shared with internals.py.
_PAT_WHITESPACE_RUN = re.compile(r"\s+")
_PAT_WORD_TOKEN = re.compile(r"\w+", re.UNICODE)
_PAT_CITATION = re.compile(r"\[\d+\]")
_PAT_THINK_BLOCK = re.compile(r"<think>.*?</think>\s*", re.DOTALL)
_PAT_THINK_OPEN = re.compile(r"<think>.*$", re.DOTALL)
_PAT_BULLET_LINE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


def normalize_text(t: str) -> str:
    """Collapse non-breaking spaces and runs of whitespace to a single space."""
    if not t:
        return ""
    t = t.replace(" ", " ").strip()
    t = _PAT_WHITESPACE_RUN.sub(" ", t)
    return t


def tokenize_vi(s: str) -> List[str]:
    """Tokenize Vietnamese text into lowercase word tokens."""
    return _PAT_WORD_TOKEN.findall((s or "").lower())


def _normalize_vi_for_match(text: str) -> str:
    """Strip diacritics + tones + lowercase. Used for fuzzy matching only."""
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn").lower()


def tokenize_vi_dual(s: str) -> List[str]:
    """Emit accented tokens plus diacritic-folded forms for Vietnamese BM25."""
    out: List[str] = []
    for tok in tokenize_vi(s):
        out.append(tok)
        folded = _normalize_vi_for_match(tok)
        if folded and folded != tok:
            out.append(folded)
    return out


def tokenize_vi_bigram(s: str) -> List[str]:
    """Dual tokens plus folded syllable bigrams.

    Most Vietnamese words are two syllables ("học viên", "học phần"), so bigrams
    give BM25 word-level matching without a segmentation model.
    """
    folded = [_normalize_vi_for_match(tok) for tok in tokenize_vi(s)]
    return tokenize_vi_dual(s) + [f"{a}_{b}" for a, b in zip(folded, folded[1:])]


def estimate_tokens(text: str) -> int:
    """Rough estimate: 1 token ~ 3 chars for Vietnamese."""
    if not text:
        return 0
    return len(text) // 3


def nice_title(source: str) -> str:
    """Extract a human-readable title from a source path/string."""
    if not source:
        return "Unknown"
    name = os.path.basename(source)
    name = os.path.splitext(name)[0]
    name = name.replace("_", " ").replace("-", " ")
    return name.title()


__all__ = [
    "_PAT_WHITESPACE_RUN",
    "_PAT_WORD_TOKEN",
    "_PAT_CITATION",
    "_PAT_THINK_BLOCK",
    "_PAT_THINK_OPEN",
    "_PAT_BULLET_LINE",
    "normalize_text",
    "tokenize_vi",
    "tokenize_vi_dual",
    "tokenize_vi_bigram",
    "_normalize_vi_for_match",
    "estimate_tokens",
    "nice_title",
]
