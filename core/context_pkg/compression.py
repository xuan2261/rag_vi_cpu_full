"""Passage compression (Phase 04 split from core.context).

Two-stage compression preserving structured/enumerated content:
  1. compress_passage  — single passage; keeps a/b/c/d items, numbered
     lists, bullet points; falls back to 60/30 head+tail for narrative.
  2. compress_context_items — applies (1) to each item until total budget
     is hit; later items still get a "remaining_chars" pass before drop.
"""

from __future__ import annotations

import re
from typing import Dict, List


def _find_structured_section(text: str) -> int:
    """Find start position of structured/enumerated section in text.

    Returns position of structured section start, or -1 if not found.
    """
    structure_markers = [
        r"\n\d+\.\s+Điều kiện",
        r"\nĐiều kiện\b",
        r"\na\)\s",
        r"\na\.\s",
        r"\n[b-d]\)\s",
    ]

    best_pos = -1
    for pattern in structure_markers:
        match = re.search(pattern, text)
        if match:
            pos = match.start()
            if pos > len(text) * 0.15:
                if best_pos == -1 or pos < best_pos:
                    best_pos = pos

    return best_pos


def compress_passage(text: str, max_chars: int = 800) -> str:
    """Compress a passage while preserving structured/enumerated content."""
    if not text or len(text) <= max_chars:
        return text

    struct_pos = _find_structured_section(text)

    if struct_pos > 0:
        first_newline = text.find("\n")
        header = text[: first_newline + 1] if first_newline > 0 else ""
        header_len = len(header)
        struct_budget = max_chars - header_len

        structured_content = text[struct_pos:].strip()

        if len(structured_content) <= struct_budget:
            return f"{header.strip()}\n{structured_content}".strip()
        else:
            truncated = structured_content[:struct_budget]
            last_nl = truncated.rfind("\n")
            if last_nl > struct_budget * 0.6:
                truncated = truncated[:last_nl]
            return f"{header.strip()}\n{truncated.strip()}".strip()

    start_chars = int(max_chars * 0.6)
    end_chars = int(max_chars * 0.3)

    start_portion = text[:start_chars]
    end_portion = text[-end_chars:]

    last_period = max(
        start_portion.rfind("."),
        start_portion.rfind("。"),
        start_portion.rfind("\n"),
    )
    if last_period > start_chars * 0.7:
        start_portion = start_portion[: last_period + 1]

    first_period = min(
        end_portion.find(".") if end_portion.find(".") >= 0 else len(end_portion),
        end_portion.find("。") if end_portion.find("。") >= 0 else len(end_portion),
        end_portion.find("\n") if end_portion.find("\n") >= 0 else len(end_portion),
    )
    if first_period < end_chars * 0.3 and first_period > 0:
        end_portion = end_portion[first_period + 1:]

    return f"{start_portion.strip()}\n{end_portion.strip()}".strip()


def compress_context_items(
    items: List[Dict], max_total_chars: int = 6000, max_per_item: int = 800
) -> List[Dict]:
    """Compress multiple context items to fit within total character limit."""
    if not items:
        return []

    compressed: List[Dict] = []
    total_chars = 0

    for item in items:
        text = item.get("text", "")
        compressed_text = compress_passage(text, max_per_item)

        if total_chars + len(compressed_text) > max_total_chars:
            remaining_chars = max_total_chars - total_chars
            if remaining_chars > 200:
                compressed_text = compress_passage(text, remaining_chars)
                compressed.append({
                    **item,
                    "text": compressed_text,
                    "compressed": True,
                })
            break

        compressed.append({
            **item,
            "text": compressed_text,
            "compressed": len(compressed_text) < len(text),
        })
        total_chars += len(compressed_text)

    return compressed


__all__ = [
    "_find_structured_section",
    "compress_passage",
    "compress_context_items",
]
