#!/usr/bin/env python3
"""Does the text handed to the LLM contain the answer? Compare models on that.

Runs questions through the real ``routes.ask_pipeline._do_retrieval`` and checks
the final context, after filters, expansion and the token budget. A retrieval
hit that is later cut away therefore counts as a miss.

  # No models needed (hashed TF-IDF stands in for the embedding):
  python scripts/eval_context.py

  # Compare real models on this machine:
  python scripts/eval_context.py \
      --emb models/embedding/bekko-embedding-v1-a25m \
      --emb models/embedding/vietnamese-embedding-v2-onnx \
      --reranker none --reranker models/reranker/gte-multilingual-reranker-base

``catalog_holdout.json`` was written from the documents, not from the rules in
this repo. Tune on ``--tag dev``; look at ``--tag test`` only to report a result.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

GOLDEN = ROOT / "tests" / "_golden" / "rag_accuracy"
CATALOGS = {"holdout": GOLDEN / "catalog_holdout.json", "golden": GOLDEN / "catalog_v7_extended.json"}


class _HashEmbedding:
    """Deterministic stand-in so the pipeline can run without a model."""

    def __init__(self, dense: Any) -> None:
        self._dense = dense

    def encode(self, texts: Any, **_: Any) -> np.ndarray:
        single = isinstance(texts, str)
        vecs = np.stack([self._dense.encode_query(t) for t in ([texts] if single else texts)])
        return vecs[0] if single else vecs


def _build_store(kb: str, emb: Any) -> Dict[str, Any]:
    import faiss

    from core.bm25_index import BM25SIndex
    from core.chunking import apply_contextual_index_texts, legal_chunk_article_based
    from scripts.benchmark_v7 import _HashedTfIdfDenseIndex, _load_docs_for_kb

    chunks: List[Dict] = []
    for doc in _load_docs_for_kb(kb):
        chunks.extend(legal_chunk_article_based(doc["text"], doc["path"]))
    texts = apply_contextual_index_texts(chunks, kb, True)
    started = time.perf_counter()
    if emb is None:
        dense = _HashedTfIdfDenseIndex.build(texts)
        emb, matrix = _HashEmbedding(dense), dense._matrix
    else:
        encode = getattr(emb, "encode_documents", None) or emb.encode
        matrix = encode(texts, batch_size=16, normalize_embeddings=True)
    matrix = np.asarray(matrix, dtype="float32")
    index = faiss.IndexFlatIP(matrix.shape[1])
    index.add(matrix)
    return {
        "index": (index, chunks, BM25SIndex.build(texts)),
        "emb": emb,
        "build_s": time.perf_counter() - started,
    }


def _is_hit(case: Dict, articles: List[str]) -> bool:
    from core.rag_eval import _has_any_match

    expected = case["expected_articles"]
    if "holdout" in case.get("tags", []) and len(expected) > 1:
        return all(_has_any_match(articles, [e]) for e in expected)
    return _has_any_match(articles, expected)


def evaluate(cases: List[Dict], emb: Any, reranker: Any, llm: str) -> Dict[str, Any]:
    import core.model_initializer as mi
    from core import pipeline_executor as pe
    from core.cache import get_embedding_cache, get_rerank_cache
    from core.config_values import get_config
    from core.context import filter_context_by_query_intent
    from core.intent_classifier import get_intent_classifier
    from core.rag_eval import _article_text, _contains_all, _has_any_match
    from core.text_processing import normalize_text
    from routes.ask_pipeline import _do_retrieval

    cfg, classifier = get_config(), get_intent_classifier()
    stores = {kb: _build_store(kb, emb) for kb in sorted({c["kb"] for c in cases})}
    original, mi.load_reranker = mi.load_reranker, lambda *a, **k: reranker
    hits, top1, facts, skipped, times, misses = 0, 0, 0, 0, [], []
    try:
        for case in cases:
            for cache in (get_embedding_cache(), get_rerank_cache()):
                getattr(cache, "clear", lambda: None)()
            store = stores[case["kb"]]
            state = SimpleNamespace(
                rag_logger=pe.rag_logger, normalize_text=normalize_text,
                filter_context_by_query_intent=filter_context_by_query_intent,
                format_context=pe.format_context_with_token_limit, hybrid_pool=cfg.HYBRID_POOL,
                get_index=lambda kb, s=store: s["index"], hybrid_search=pe.retrieval_with_fusion,
                rerank_passages=pe.rerank_passages, reorder_context=pe.reorder_context,
                current_llm_path=llm,
            )
            req = SimpleNamespace(
                question=case["question"], top_k=5, kb=case["kb"], multi_hop=False,
                use_reranker=True, llm_model=None,
            )
            started = time.perf_counter()
            result = _do_retrieval(
                req, state, store["emb"], None, None,
                classification=classifier.classify(case["question"]),
            )
            times.append((time.perf_counter() - started) * 1000)
            articles = [_article_text(item) for item in result[4]]
            hit = _is_hit(case, articles)
            fact = hit and _contains_all(result[5], case["must_contain"])
            hits += hit
            facts += fact
            top1 += _has_any_match(articles[:1], case["expected_articles"])
            skipped += bool(result[8].get("fast_path", {}).get("reranker_skipped"))
            if not fact:
                misses.append((case["question"], case["expected_articles"], [a[:9].strip() for a in articles]))
    finally:
        mi.load_reranker = original
    n = max(1, len(cases))
    return {
        "n": len(cases), "answer": facts / n, "article": hits / n, "top1": top1 / n,
        "skip": skipped / n, "p50_ms": float(np.percentile(times, 50)),
        "p95_ms": float(np.percentile(times, 95)),
        "build_s": sum(s["build_s"] for s in stores.values()), "misses": misses,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--catalog", choices=[*CATALOGS, "both"], default="both")
    parser.add_argument("--tag", default="", help="dev | test (holdout only)")
    parser.add_argument("--emb", action="append", default=[], help="ONNX embedding directory; repeatable")
    parser.add_argument("--reranker", action="append", default=[], help="ONNX reranker directory or 'none'; repeatable")
    parser.add_argument("--llm", default="Qwen3.5-2B", help="model name, selects the context budget")
    parser.add_argument("--show-misses", action="store_true")
    args = parser.parse_args()
    logging.disable(logging.WARNING)
    os.environ.setdefault("RAG_DEBUG_PERSIST", "0")

    import psutil

    names = list(CATALOGS) if args.catalog == "both" else [args.catalog]
    print("| Embedding | Reranker | Bộ câu hỏi | n | Có đáp án | Đúng Điều | Top-1 | Bỏ rerank | p50 ms | p95 ms | RAM MB |")
    print("|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|")
    for emb_path in args.emb or [None]:
        emb = None
        if emb_path:
            from core.onnx_embedding import OnnxInt8Embedding

            emb = OnnxInt8Embedding(emb_path)
        for rr_path in args.reranker or ["none"]:
            reranker = None
            if rr_path != "none":
                from core.onnx_reranker import OnnxInt8Reranker

                reranker = OnnxInt8Reranker(rr_path)
            for name in names:
                cases = [
                    c for c in json.loads(CATALOGS[name].read_text(encoding="utf-8"))
                    if c["answerable"] and (not args.tag or name != "holdout" or args.tag in c["tags"])
                ]
                r = evaluate(cases, emb, reranker, args.llm)
                rss = psutil.Process().memory_info().rss / 2**20
                label = name + (f"/{args.tag}" if args.tag and name == "holdout" else "")
                print(
                    f"| {Path(emb_path).name if emb_path else 'không (giả lập)'} | {Path(rr_path).name} | {label} "
                    f"| {r['n']} | {r['answer']:.1%} | {r['article']:.1%} | {r['top1']:.1%} | {r['skip']:.0%} "
                    f"| {r['p50_ms']:.0f} | {r['p95_ms']:.0f} | {rss:.0f} |",
                    flush=True,
                )
                if args.show_misses:
                    for question, expected, got in r["misses"]:
                        print(f"  - {question} → cần {expected}, có {got}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
