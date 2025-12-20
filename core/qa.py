"""Canonical QA matching functions"""

import csv
from pathlib import Path
from typing import Optional

import numpy as np

from .text_processing import normalize_text


def try_canonical_answer(
    q_text: str,
    emb_model,
    canon_qa_path: Path,
    threshold: float = 0.85,
) -> Optional[str]:
    """Try to find a matching canonical answer for the question"""
    if not canon_qa_path.exists():
        return None

    qs, ans = [], []
    with open(canon_qa_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            qs.append(normalize_text(r["question"]))
            ans.append(r["answer"])

    if not qs:
        return None

    emb_q = emb_model.encode([q_text], normalize_embeddings=True)
    emb_c = emb_model.encode(qs, normalize_embeddings=True)
    sims = (emb_q @ emb_c.T)[0]
    j = int(np.argmax(sims))

    if sims[j] >= threshold:
        return ans[j] + " [Q&A chuẩn]"

    return None
