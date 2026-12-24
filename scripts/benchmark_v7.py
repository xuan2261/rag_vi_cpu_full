#!/usr/bin/env python3
"""Benchmark harness for HVHQ Vietnamese RAG v7 retrieval & runtime profiles.

Supports two modes:
- ``offline-bm25s`` (default): Zero model downloads, zero PyTorch/FAISS.
  Loads real documents from ``data/<kb>``, chunks with
  ``core.chunking.legal_chunk_article_based``, indexes with real
  ``core.bm25_index.BM25SIndex`` plus a deterministic 384-dim hashed TF-IDF
  cosine index (``_HashedTfIdfDenseIndex``), and compares retrieval profiles.
- ``full``: Uses live FAISS/BM25 indexes via ``index_and_run.load_index``,
  ``core.model_initializer.load_emb``, ``core.pipeline_executor.hybrid_search``,
  and ``core.pipeline_executor.rerank_passages``.

Lazy imports are used for ``core.parent_child_expander`` and
``core.adaptive_fast_path`` inside profile runners to avoid import-order
coupling.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path, PurePath, PureWindowsPath
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.bm25_index import BM25SIndex
from core.chunking import apply_contextual_index_texts, legal_chunk_article_based
from core.rag_eval import (
    _contains_any,
    filter_cases,
    load_catalog,
    sanitize_error,
    score_case,
    summarize_results,
)
from core.text_processing import tokenize_vi_dual

DEFAULT_CATALOG = ROOT / "tests" / "_golden" / "rag_accuracy" / "catalog_v7_extended.json"
DEFAULT_DATA_DIR = Path(os.environ.get("DATA_DIR", str(ROOT / "data")))
DEFAULT_OUTPUT_DIR = "plans/reports"

DEFAULT_PROFILES: Dict[str, List[str]] = {
    "offline-bm25s": ["bm25s_only", "bm25s_parent_child", "hybrid_fast_path"],
    "full": ["hybrid_rerank", "hybrid_fast_path", "parent_child_fast_path", "no_rerank"],
}

ALLOWED_PROFILES: Dict[str, set[str]] = {
    "offline-bm25s": {"bm25s_only", "bm25s_parent_child", "hybrid_only", "hybrid_fast_path"},
    "full": {"hybrid_rerank", "hybrid_fast_path", "parent_child_fast_path", "no_rerank"},
}


def _get_rss_mb() -> float:
    """Return current process RSS in MiB, or 0.0 if psutil is unavailable."""
    try:
        import psutil

        return float(psutil.Process().memory_info().rss) / (1024.0 * 1024.0)
    except Exception:
        return 0.0


def _percentile(values: List[float], pct: float) -> float:
    """Return percentile of non-empty float list using linear interpolation."""
    if not values:
        return 0.0
    return float(np.percentile(np.asarray(values, dtype=np.float64), pct))


def _load_docs_for_kb(kb: str, data_dir: Path = DEFAULT_DATA_DIR) -> List[Dict[str, str]]:
    """Load documents for a KB without importing ``index_and_run``.

    Mirrors ``index_and_run.load_docs_for_kb`` (including DOCX paragraph + table
    order extraction) so ``offline-bm25s`` runs without FAISS and without
    mutating ``app_config.json``.
    """
    docs: List[Dict[str, str]] = []
    base = data_dir if kb == "default" else data_dir / kb
    if not base.exists():
        return docs

    for path in sorted(glob.glob(str(base / "**/*"), recursive=True)):
        if os.path.isdir(path):
            continue
        ext = path.lower().rsplit(".", 1)[-1] if "." in path else ""
        text = ""
        if ext in ("txt", "md"):
            text = Path(path).read_text(encoding="utf-8", errors="ignore")
        elif ext == "docx":
            try:
                from docx import Document
                from docx.oxml.table import CT_Tbl
                from docx.oxml.text.paragraph import CT_P
                from docx.table import Table
                from docx.text.paragraph import Paragraph

                doc = Document(path)
                parts: List[str] = []
                for child in doc.element.body.iterchildren():
                    if isinstance(child, CT_P):
                        para_text = Paragraph(child, doc).text
                        if para_text and para_text.strip():
                            parts.append(para_text)
                    elif isinstance(child, CT_Tbl):
                        table = Table(child, doc)
                        for row in table.rows:
                            seen_tc = set()
                            cell_texts: List[str] = []
                            for cell in row.cells:
                                if id(cell._tc) in seen_tc:
                                    continue
                                seen_tc.add(id(cell._tc))
                                cleaned = " ".join(cell.text.split())
                                if cleaned:
                                    cell_texts.append(cleaned)
                            if cell_texts:
                                parts.append(" | ".join(cell_texts))
                text = "\n".join(parts)
            except Exception as exc:
                print(f"[WARN] Failed to read DOCX {path}: {exc}", file=sys.stderr)
                continue
        elif ext == "pdf":
            try:
                import pypdf

                pdf = pypdf.PdfReader(path)
                text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            except Exception as exc:
                print(f"[WARN] Failed to read PDF {path}: {exc}", file=sys.stderr)
                continue
        else:
            continue
        docs.append({"path": path, "text": text})
    return docs


def _hash_token(token: str, dim: int) -> Tuple[int, float]:
    """Deterministic cross-process signed hash bucket for a token."""
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "little", signed=False)
    bucket = value % dim
    sign = 1.0 if ((value >> 32) & 1) == 0 else -1.0
    return bucket, sign


class _HashedTfIdfDenseIndex:
    """Lightweight deterministic 384-dim cosine index using hashed dual-field Vietnamese tokens."""

    def __init__(
        self,
        matrix: np.ndarray,
        idf: Dict[str, float],
        dim: int = 384,
    ) -> None:
        self._matrix = matrix
        self._idf = idf
        self._dim = dim

    @classmethod
    def build(cls, texts: List[str], dim: int = 384) -> "_HashedTfIdfDenseIndex":
        n_docs = len(texts)
        if n_docs == 0:
            return cls(np.zeros((0, dim), dtype=np.float32), {}, dim=dim)

        tokenized: List[List[str]] = [tokenize_vi_dual(text) for text in texts]
        df: Counter[str] = Counter()
        for tokens in tokenized:
            df.update(set(tokens))

        idf: Dict[str, float] = {
            tok: math.log((1.0 + n_docs) / (1.0 + freq)) + 1.0
            for tok, freq in df.items()
        }

        matrix = np.zeros((n_docs, dim), dtype=np.float32)
        for row_idx, tokens in enumerate(tokenized):
            if not tokens:
                continue
            tf_counts = Counter(tokens)
            vec = matrix[row_idx]
            for tok, count in tf_counts.items():
                weight = (1.0 + math.log(count)) * idf[tok]
                bucket, sign = _hash_token(tok, dim)
                vec[bucket] += sign * weight
            norm = float(np.linalg.norm(vec))
            if norm > 0.0:
                vec /= norm

        return cls(matrix=matrix, idf=idf, dim=dim)

    def encode_query(self, query: str) -> np.ndarray:
        tokens = tokenize_vi_dual(query)
        vec = np.zeros(self._dim, dtype=np.float32)
        if not tokens:
            return vec
        tf_counts = Counter(tokens)
        for tok, count in tf_counts.items():
            idf_w = self._idf.get(tok)
            if idf_w is None:
                continue
            weight = (1.0 + math.log(count)) * idf_w
            bucket, sign = _hash_token(tok, self._dim)
            vec[bucket] += sign * weight
        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return vec

    def search(self, query: str, top_k: int) -> Dict[int, float]:
        if self._matrix.shape[0] == 0 or top_k <= 0:
            return {}
        q_vec = self.encode_query(query)
        if not np.any(q_vec):
            return {}
        scores = self._matrix @ q_vec
        k = min(int(top_k), scores.shape[0])
        if k == scores.shape[0]:
            top_indices = np.argsort(-scores)
        else:
            part = np.argpartition(scores, -k)[-k:]
            top_indices = part[np.argsort(-scores[part])]
        return {
            int(idx): float(scores[idx])
            for idx in top_indices
            if float(scores[idx]) > 0.0
        }


def _select_with_article_cap(
    ranked: List[Tuple[int, float]],
    chunks: List[Dict[str, Any]],
    top_k: int,
    max_per_article: int = 2,
) -> List[Tuple[int, float]]:
    selected: List[Tuple[int, float]] = []
    overflow: List[Tuple[int, float]] = []
    counts: Dict[Tuple[str, str], int] = {}
    for entry in ranked:
        cid = entry[0]
        meta = chunks[cid].get("meta", {}) if 0 <= cid < len(chunks) else {}
        art_num = str(meta.get("article_number") or "").strip().lower()
        if art_num:
            src = str(meta.get("source") or "")
            basename = (PureWindowsPath(src).name or PurePath(src).name).lower()
            key = (basename, art_num)
            if counts.get(key, 0) >= max_per_article:
                overflow.append(entry)
                continue
            counts[key] = counts.get(key, 0) + 1
        selected.append(entry)
        if len(selected) >= top_k:
            return selected
    for entry in overflow:
        selected.append(entry)
        if len(selected) >= top_k:
            break
    return selected


def _apply_offline_role_rank_boost(
    query: str,
    scores: Dict[int, float],
    chunks: List[Dict[str, Any]],
    intent_name: Optional[str] = None,
) -> Dict[int, float]:
    from core.adaptive_fast_path import is_complex_or_comparison_query
    from utils.legal_utils import detect_role_and_rank_from_query

    if is_complex_or_comparison_query(query, intent_name=intent_name):
        return scores
    expected_role, expected_rank = detect_role_and_rank_from_query(query)
    if not expected_role:
        return scores

    adjusted: Dict[int, float] = {}
    for cid, score in scores.items():
        if 0 <= cid < len(chunks):
            meta = chunks[cid].get("meta", {})
            chunk_role = meta.get("role", "khac")
            chunk_rank = meta.get("rank")
            mult = 1.0
            if chunk_role == expected_role and expected_rank and chunk_rank == expected_rank:
                mult = 1.35
            elif chunk_role == expected_role and not expected_rank:
                mult = 1.15
            elif chunk_role == expected_role and expected_rank and chunk_rank and chunk_rank != expected_rank:
                mult = 0.75
            elif chunk_role != expected_role:
                mult = 0.85
            adjusted[cid] = score * mult
        else:
            adjusted[cid] = score
    return adjusted


def _build_offline_kb_store(kb: str) -> Dict[str, Any]:
    docs = _load_docs_for_kb(kb)
    chunks: List[Dict[str, Any]] = []
    for doc in docs:
        chunks.extend(legal_chunk_article_based(doc["text"], doc["path"]))
    texts = apply_contextual_index_texts(chunks, kb, True)
    return {
        "kb": kb,
        "docs_count": len(docs),
        "chunks": chunks,
        "bm25": BM25SIndex.build(texts),
        "dense": _HashedTfIdfDenseIndex.build(texts, dim=384),
    }


def _offline_bm25_search(query: str, store: Dict[str, Any], top_k: int) -> List[Dict[str, Any]]:
    chunks = store["chunks"]
    bm_map = store["bm25"].search(query, top_k)
    ranked = sorted(bm_map.items(), key=lambda item: item[1], reverse=True)[:top_k]
    items: List[Dict[str, Any]] = []
    for cid, score in ranked:
        if 0 <= cid < len(chunks):
            item = dict(chunks[cid])
            item["meta"] = dict(chunks[cid].get("meta", {}))
            item["bm25_score"] = float(score)
            item["score"] = float(score)
            items.append(item)
    return items


def _offline_hybrid_search(
    query: str,
    store: Dict[str, Any],
    top_k: int,
    *,
    pool: int = 50,
    alpha: float = 0.65,
    rrf_k: int = 60,
    bm25_boost: float = 1.0,
    intent_name: Optional[str] = None,
    max_subchunks_per_article: int = 2,
) -> List[Dict[str, Any]]:
    chunks = store["chunks"]
    effective_pool = min(max(pool, top_k), len(chunks))
    if effective_pool <= 0:
        return []

    from core.query import expand_query
    from core.text_processing import normalize_text

    q_norm = normalize_text(query)
    q_aug = expand_query(query)
    fa_map = store["dense"].search(q_norm, effective_pool)
    bm_map = store["bm25"].search(q_aug, effective_pool)

    fa_ranks = {
        cid: rank
        for rank, (cid, _sc) in enumerate(
            sorted(fa_map.items(), key=lambda item: item[1], reverse=True),
            start=1,
        )
    }
    bm_ranks = {
        cid: rank
        for rank, (cid, _sc) in enumerate(
            sorted(bm_map.items(), key=lambda item: item[1], reverse=True),
            start=1,
        )
    }

    ids = set(fa_ranks) | set(bm_ranks)
    scores = {
        cid: (
            (alpha / (rrf_k + fa_ranks[cid]) if cid in fa_ranks else 0.0)
            + ((1.0 - alpha) * bm25_boost / (rrf_k + bm_ranks[cid]) if cid in bm_ranks else 0.0)
        )
        for cid in ids
    }
    scores = _apply_offline_role_rank_boost(query, scores, chunks, intent_name=intent_name)
    ranked_all = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    ranked = _select_with_article_cap(
        ranked_all, chunks, top_k, max_per_article=max_subchunks_per_article
    )
    items: List[Dict[str, Any]] = []
    for cid, final_sc in ranked:
        if 0 <= cid < len(chunks):
            item = dict(chunks[cid])
            item["meta"] = dict(chunks[cid].get("meta", {}))
            item["rrf_score"] = float(final_sc)
            item["_hybrid_signals"] = {
                "rrf_score": float(final_sc),
                "faiss_score": float(fa_map.get(cid, 0.0)),
                "bm25_score": float(bm_map.get(cid, 0.0)),
                "faiss_rank": fa_ranks.get(cid),
                "bm25_rank": bm_ranks.get(cid),
            }
            items.append(item)
    return items


def _make_offline_runner(
    profile: str,
    stores: Dict[str, Dict[str, Any]],
    top_k: int,
) -> Callable[[Dict[str, Any]], Tuple[List[Dict[str, Any]], bool, str]]:
    def _run(case: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], bool, str]:
        kb = case["kb"]
        if kb not in stores:
            stores[kb] = _build_offline_kb_store(kb)
        store = stores[kb]
        query = case["question"]

        if profile == "bm25s_only":
            return _offline_bm25_search(query, store, top_k=top_k), False, ""

        if profile == "bm25s_parent_child":
            from core.parent_child_expander import expand_to_parent_articles

            raw_items = _offline_bm25_search(query, store, top_k=top_k)
            expanded = expand_to_parent_articles(
                raw_items,
                store["chunks"],
                max_passage_chars=2400,
                max_total_chars=6000,
                query=query,
            )
            return expanded, False, ""

        if profile == "hybrid_only":
            items = _offline_hybrid_search(
                query,
                store,
                top_k=top_k,
                pool=max(50, top_k * 4),
                alpha=0.65,
                rrf_k=60,
                intent_name=case.get("intent"),
            )
            return items, False, ""

        if profile == "hybrid_fast_path":
            from core.adaptive_fast_path import apply_fast_path_scores, evaluate_fast_path
            from core.parent_child_expander import expand_to_parent_articles

            candidates = _offline_hybrid_search(
                query,
                store,
                top_k=max(top_k * 3, top_k),
                pool=max(50, top_k * 4),
                alpha=0.65,
                rrf_k=60,
                intent_name=case.get("intent"),
            )
            skip_rerank, fp_reason = evaluate_fast_path(
                query,
                candidates,
                intent_name=case.get("intent"),
                enabled=True,
            )
            if skip_rerank:
                items = apply_fast_path_scores(candidates, top_k=top_k, reason=fp_reason)
            else:
                items = candidates[:top_k]
            expanded = expand_to_parent_articles(
                items,
                store["chunks"],
                max_passage_chars=2400,
                max_total_chars=6000,
                query=query,
            )
            return expanded, bool(skip_rerank), str(fp_reason)

        raise ValueError(f"Unsupported offline profile: {profile}")

    return _run


def _make_full_runner(
    profile: str,
    indexes: Dict[str, Tuple[Any, List[Dict[str, Any]], Any]],
    emb_holder: Dict[str, Any],
    top_k: int,
) -> Callable[[Dict[str, Any]], Tuple[List[Dict[str, Any]], bool, str]]:
    def _ensure_loaded(kb: str) -> Tuple[Any, List[Dict[str, Any]], Any, Any]:
        from core.model_initializer import load_emb
        from index_and_run import load_index

        if kb not in indexes:
            indexes[kb] = load_index(kb)
        if "emb" not in emb_holder:
            emb_holder["emb"] = load_emb()
        index, chunks, bm25 = indexes[kb]
        return index, chunks, bm25, emb_holder["emb"]

    def _run(case: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], bool, str]:
        from core.pipeline_executor import hybrid_search, rerank_passages

        kb = case["kb"]
        query = case["question"]
        index, chunks, bm25, emb_model = _ensure_loaded(kb)

        if profile == "no_rerank":
            items = hybrid_search(query, index, bm25, chunks, emb_model, top_k=top_k)
            return items, True, "no_rerank_profile"

        candidates = hybrid_search(
            query,
            index,
            bm25,
            chunks,
            emb_model,
            top_k=max(top_k * 3, top_k),
        )

        if profile == "hybrid_rerank":
            items = rerank_passages(query, candidates, top_k=top_k)
            return items, False, "rerank_profile"

        if profile in ("hybrid_fast_path", "parent_child_fast_path"):
            from core.adaptive_fast_path import apply_fast_path_scores, evaluate_fast_path

            skip_rerank, fp_reason = evaluate_fast_path(
                query,
                candidates,
                intent_name=case.get("intent"),
                enabled=True,
            )
            if skip_rerank:
                items = apply_fast_path_scores(candidates, top_k=top_k, reason=fp_reason)
            else:
                items = rerank_passages(query, candidates, top_k=top_k)

            if profile == "parent_child_fast_path":
                from core.parent_child_expander import expand_to_parent_articles

                items = expand_to_parent_articles(
                    items,
                    chunks,
                    max_passage_chars=2400,
                    max_total_chars=6000,
                    query=query,
                )
            return items, bool(skip_rerank), str(fp_reason)

        raise ValueError(f"Unsupported full profile: {profile}")

    return _run


def _evaluate_profile(
    name: str,
    cases: List[Dict[str, Any]],
    runner: Callable[[Dict[str, Any]], Tuple[List[Dict[str, Any]], bool, str]],
) -> Dict[str, Any]:
    rss_start_mb = _get_rss_mb()
    rss_peak_mb = rss_start_mb
    latencies_ms: List[float] = []
    skipped_count = 0
    expanded_count = 0
    top1_must_nc_hits = 0
    answerable_count = 0
    eval_results: List[Dict[str, Any]] = []
    case_records: List[Dict[str, Any]] = []

    for case in cases:
        t0 = time.perf_counter()
        error_msg = ""
        reranker_skipped = False
        fp_reason = ""
        parent_expanded = False
        items: List[Dict[str, Any]] = []
        try:
            items, reranker_skipped, fp_reason = runner(case)
            parent_expanded = any(
                bool((item.get("meta") or {}).get("parent_expanded"))
                for item in items
                if isinstance(item, dict)
            )
        except Exception as exc:
            error_msg = sanitize_error(exc)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)
        rss_peak_mb = max(rss_peak_mb, _get_rss_mb())

        if reranker_skipped:
            skipped_count += 1
        if parent_expanded:
            expanded_count += 1

        top1_text = str(items[0].get("text", "")) if items and isinstance(items[0], dict) else ""
        top1_must_nc_pass = not _contains_any(top1_text, case.get("must_not_contain", []))
        if case.get("answerable", True):
            answerable_count += 1
            if top1_must_nc_pass:
                top1_must_nc_hits += 1

        metrics = score_case(case, items, latency_seconds=elapsed_ms / 1000.0)
        metrics["top1_must_not_contain_pass"] = top1_must_nc_pass
        eval_results.append({"case": case, "metrics": metrics, "error": error_msg})
        case_records.append(
            {
                "case_id": case["id"],
                "kb": case["kb"],
                "metrics": metrics,
                "error": error_msg,
                "reranker_skipped": reranker_skipped,
                "fast_path_reason": fp_reason,
                "parent_expanded": parent_expanded,
            }
        )

    summary = summarize_results(eval_results)
    summary["top1_must_not_contain_pass"] = (
        round(top1_must_nc_hits / answerable_count, 4) if answerable_count else 0.0
    )
    n = len(cases)
    telemetry: Dict[str, Any] = {
        "latency_p50_ms": round(_percentile(latencies_ms, 50), 2),
        "latency_p95_ms": round(_percentile(latencies_ms, 95), 2),
        "latency_mean_ms": round(float(np.mean(latencies_ms)) if latencies_ms else 0.0, 2),
        "reranker_skip_rate": round(skipped_count / n, 4) if n else 0.0,
        "parent_expanded_cases": int(expanded_count),
        "rss_start_mb": round(rss_start_mb, 2),
        "rss_peak_mb": round(rss_peak_mb, 2),
        "rss_delta_mb": round(max(0.0, rss_peak_mb - rss_start_mb), 2),
    }

    return {
        "name": name,
        "summary": summary,
        "telemetry": telemetry,
        "cases": case_records,
    }


def _render_markdown(payload: Dict[str, Any]) -> str:
    lines = [
        f"# v7 Benchmark Report ({payload['mode']})",
        "",
        f"- **Catalog**: `{payload['catalog']}`",
        f"- **Cases**: {payload['cases_count']}",
        f"- **Top-K**: {payload['top_k']}",
        f"- **Timestamp**: `{payload['timestamp']}`",
        "",
        "| Profile | Top1 Src | Top3 Src | Article Hit | MRR | Citation | Must Contain | MustNC | Top1 MustNC | Not Found | Errors | Skip Rate | Parent Exp | P50 (ms) | P95 (ms) | RSS Peak (MB) | RSS Delta (MB) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, data in payload["profiles"].items():
        s = data["summary"]
        t = data["telemetry"]
        lines.append(
            f"| `{name}` | {s['top1_source_hit']:.4f} | {s['top3_source_hit']:.4f} | "
            f"{s['article_hit']:.4f} | {s['mrr']:.4f} | {s['citation_valid']:.4f} | "
            f"{s['must_contain_pass']:.4f} | {s['must_not_contain_pass']:.4f} | "
            f"{s.get('top1_must_not_contain_pass', 0.0):.4f} | {s['not_found_pass']:.4f} | "
            f"{s['errors']} | {t['reranker_skip_rate']:.4f} | {t['parent_expanded_cases']} | "
            f"{t['latency_p50_ms']:.2f} | {t['latency_p95_ms']:.2f} | "
            f"{t['rss_peak_mb']:.2f} | {t['rss_delta_mb']:.2f} |"
        )
    return "\n".join(lines) + "\n"


def _parse_profiles(raw: str, mode: str) -> List[str]:
    if not raw.strip():
        return list(DEFAULT_PROFILES[mode])
    profiles = [p.strip() for p in raw.split(",") if p.strip()]
    allowed = ALLOWED_PROFILES[mode]
    invalid = [p for p in profiles if p not in allowed]
    if invalid:
        raise ValueError(
            f"Invalid profile(s) for mode '{mode}': {', '.join(invalid)}. "
            f"Allowed: {', '.join(sorted(allowed))}"
        )
    return profiles


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Benchmark HVHQ RAG v7 retrieval profiles")
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    parser.add_argument("--mode", choices=["offline-bm25s", "full"], default="offline-bm25s")
    parser.add_argument(
        "--profiles",
        default="",
        help="Comma-separated profile names (defaults depend on --mode)",
    )
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--kb", default="")
    parser.add_argument("--tag", action="append", default=[])
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Print summary table to stdout without writing report files",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    profiles = _parse_profiles(args.profiles, args.mode)

    catalog = load_catalog(Path(args.catalog))
    cases = filter_cases(catalog, tags=args.tag or None, kb=args.kb or None)
    if not cases:
        print("No cases selected.", file=sys.stderr)
        return 2

    results_by_profile: Dict[str, Dict[str, Any]] = {}
    if args.mode == "offline-bm25s":
        stores: Dict[str, Dict[str, Any]] = {}
        # Warm up KB stores once so per-profile latency reflects query time.
        for kb in sorted({c["kb"] for c in cases}):
            stores[kb] = _build_offline_kb_store(kb)
        for profile in profiles:
            runner = _make_offline_runner(profile, stores, top_k=args.top_k)
            prof_data = _evaluate_profile(profile, cases, runner)
            results_by_profile[profile] = {
                "summary": prof_data["summary"],
                "telemetry": prof_data["telemetry"],
                "cases": prof_data["cases"],
            }
    else:
        indexes: Dict[str, Tuple[Any, List[Dict[str, Any]], Any]] = {}
        emb_holder: Dict[str, Any] = {}
        for profile in profiles:
            runner = _make_full_runner(profile, indexes, emb_holder, top_k=args.top_k)
            prof_data = _evaluate_profile(profile, cases, runner)
            results_by_profile[profile] = {
                "summary": prof_data["summary"],
                "telemetry": prof_data["telemetry"],
                "cases": prof_data["cases"],
            }

    timestamp = datetime.now().strftime("%y%m%d-%H%M%S")
    payload: Dict[str, Any] = {
        "mode": args.mode,
        "catalog": str(args.catalog),
        "cases_count": len(cases),
        "top_k": args.top_k,
        "timestamp": timestamp,
        "profiles": results_by_profile,
    }
    markdown = _render_markdown(payload)
    print(markdown, end="")

    if not args.no_write:
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        md_path = out_dir / f"v7-benchmark-{timestamp}.md"
        json_path = out_dir / f"v7-benchmark-{timestamp}.json"
        md_path.write_text(markdown, encoding="utf-8")
        json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nWrote: {md_path}\nWrote: {json_path}")

    has_errors = any(
        prof["summary"].get("errors", 0) > 0
        for prof in results_by_profile.values()
    )
    return 1 if has_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
