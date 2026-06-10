"""LLM context formatter (Phase 04 split from core.context)."""

from __future__ import annotations

from typing import Dict, List

from core.text_pkg.basics import estimate_tokens


def format_context_for_llm(ctx_items: List[Dict], max_tokens: int = 2000) -> str:
    """Format context items for LLM consumption."""
    result: List[str] = []
    estimated_tokens = 0

    for i, item in enumerate(ctx_items, 1):
        text = item.get("text", "")
        meta = item.get("meta", {})

        source = meta.get("source", "")
        article_title = meta.get("article_title", "")
        article_full = meta.get("article_full", "")

        title = (
            article_full or article_title or source.split("/")[-1]
            if source
            else f"Nguồn {i}"
        )

        entry = f"[{i}] {title}\n{text}\n"
        entry_tokens = estimate_tokens(entry)

        if estimated_tokens + entry_tokens > max_tokens:
            break

        result.append(entry)
        estimated_tokens += entry_tokens

    return "\n---\n".join(result)


__all__ = ["format_context_for_llm"]
