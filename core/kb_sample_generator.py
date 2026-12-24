"""KB sample-query generator — Phase 2 of kb-auto-routing plan.

Pure functions used by both `scripts/generate-kb-samples.py` (offline CLI) and
the `POST /kbs/{kb}/generate-samples` admin endpoint. No app-state imports —
caller passes in the LLM and the docs.
"""

from __future__ import annotations

import random
import re
import unicodedata
from typing import Any, Dict, List, Optional, Sequence

_NUMBERED_LINE_RE = re.compile(r"^\s*\d+[.)\-]\s*(.+?)\s*$")


def sample_representative_chunks(
    docs: Sequence[Dict[str, Any]],
    k: int = 10,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Pick up to k docs deterministically; if KB has fewer than k, return all."""
    docs_list = list(docs)
    if len(docs_list) <= k:
        return docs_list
    rng = random.Random(seed)
    return rng.sample(docs_list, k)


def build_sample_generation_prompt(
    docs: Sequence[Dict[str, Any]],
    kb_display_name: str,
    n: int = 15,
) -> str:
    """Vietnamese prompt asking the LLM for n diverse user-style questions."""
    chunks = "\n\n".join((d.get("text") or "") for d in docs)
    return (
        f'Bạn là chuyên gia tạo câu hỏi mẫu cho cơ sở tri thức "{kb_display_name}".\n\n'
        f"Dưới đây là một số đoạn nội dung đại diện trích từ cơ sở tri thức:\n\n"
        f"{chunks}\n\n"
        f"Hãy đưa ra {n} câu hỏi tiếng Việt đa dạng mà người dùng có thể hỏi về "
        f"cơ sở tri thức này. Mỗi câu hỏi nằm trên một dòng, đánh số theo dạng:\n"
        "1. ...\n2. ...\n"
    )


def _normalize_for_dedup(text: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace — for near-dupe key."""
    s = text.lower().strip()
    s = "".join(c for c in s if not unicodedata.category(c).startswith("P"))
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_llm_output(text: str, limit: int = 15) -> List[str]:
    """Extract numbered queries from LLM output, dedupe, truncate to limit.

    Falls back to the stripped raw text when no numbered list is present.
    Returns ``[]`` for empty/whitespace input.
    """
    if not text or not text.strip():
        return []
    queries: List[str] = []
    for line in text.splitlines():
        match = _NUMBERED_LINE_RE.match(line)
        if match:
            queries.append(match.group(1).strip())
    if not queries:
        queries = [text.strip()]

    seen: set = set()
    result: List[str] = []
    for q in queries:
        key = _normalize_for_dedup(q)
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(q)
        if len(result) >= limit:
            break
    return result


def _call_llm(llm: Any, prompt: str) -> str:
    """Invoke a llama-cpp ``Llama`` chat-completion or fall back to a callable."""
    create_chat = getattr(llm, "create_chat_completion", None)
    if callable(create_chat):
        from core.model_initializer import call_llm_locked
        result = call_llm_locked(
            llm,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=1500,
        )
        return result["choices"][0]["message"]["content"]
    return str(llm(prompt))


def generate_sample_queries(
    kb_name: str,
    kb_display_name: str,
    docs: Sequence[Dict[str, Any]],
    llm: Any,
    existing_samples: Optional[Sequence[str]] = None,
    n: int = 15,
) -> Dict[str, Any]:
    """End-to-end: sample chunks, prompt LLM, parse, merge with existing.

    Existing samples are preserved first (idempotent re-run) and the LLM result
    is appended after deduplication.
    """
    docs_list = list(docs)
    k = min(10, max(1, len(docs_list))) if docs_list else 1
    chunks = sample_representative_chunks(docs_list, k=k)
    prompt = build_sample_generation_prompt(chunks, kb_display_name, n=n)
    llm_text = _call_llm(llm, prompt)
    parsed = parse_llm_output(llm_text, limit=n * 2)

    seen: set = set()
    merged: List[str] = []
    for q in list(existing_samples or []) + parsed:
        key = _normalize_for_dedup(q)
        if not key or key in seen:
            continue
        seen.add(key)
        merged.append(q)
        if len(merged) >= n:
            break
    return {"kb": kb_name, "candidates": merged}


__all__ = [
    "sample_representative_chunks",
    "build_sample_generation_prompt",
    "parse_llm_output",
    "generate_sample_queries",
]
