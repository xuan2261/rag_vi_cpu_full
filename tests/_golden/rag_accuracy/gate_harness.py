"""Deterministic retrieval harness that drives the REAL ``_do_retrieval``.

The production answer path is ``routes/ask.py`` -> ``_do_retrieval``
(``routes/ask_pipeline.py``). The accuracy runner's ``retrieval`` mode bypasses
that function entirely (it calls ``hybrid_search``/``rerank`` directly), so a
green run there is no evidence that ``_do_retrieval`` did not regress.

This harness closes that gap WITHOUT a model or FAISS: it builds a fake
``state`` whose ``hybrid_search``/``rerank_passages`` score chunks by
deterministic Vietnamese token overlap, and lets every other stage run the
REAL code (intent filter, article/topic dedup, adaptive selection, context
formatting). Corpus = real chunks lifted from the production index metadata
(``index/<kb>/metadata.json`` is gitignored, so the slim copy under
``fixture_corpus.json`` is the tracked test asset).

Scope: this measures RETRIEVAL accuracy at the ``_do_retrieval`` boundary
(source/article hit, must_contain over retrieved context). Answer-level
metrics (echo-rate, fallback-rate) require the LLM answer path and belong to
the deferred answer-mode nightly eval, not this fixture gate.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

GOLDEN_DIR = Path(__file__).resolve().parent
FIXTURE_CORPUS = GOLDEN_DIR / "fixture_corpus.json"

_TOKEN_RE = re.compile(r"[0-9a-z]+")


def _strip_accents(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn").casefold()


def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(_strip_accents(text))


def _overlap_score(query_tokens: set[str], chunk_text: str) -> float:
    """Fraction of distinct query tokens present in the chunk.

    Deterministic, model-free, and order-independent so a code change in
    ``_do_retrieval`` (not in this scorer) is what moves the gate.
    """
    if not query_tokens:
        return 0.0
    chunk_tokens = set(_tokens(chunk_text))
    if not chunk_tokens:
        return 0.0
    hits = sum(1 for tok in query_tokens if tok in chunk_tokens)
    return hits / len(query_tokens)


def load_fixture_corpus() -> dict[str, list[dict[str, Any]]]:
    with FIXTURE_CORPUS.open("r", encoding="utf-8") as file:
        return json.load(file)


def _make_hybrid_search(corpus_holder: dict[str, Any]) -> Callable:
    def hybrid_search(query, index, bm25, chunks, emb_model,
                      top_k=5, pool=None, alpha=None, bm25_boost=None,
                      session_id=None, use_parallel=None):
        # ``alpha`` is captured so the harness can assert per-intent wiring
        # reaches the live call site (Phase 3) without a real fusion.
        corpus_holder["last_alpha"] = alpha
        corpus_holder["last_top_k"] = top_k
        q_tokens = set(_tokens(query))
        scored = []
        for chunk in chunks:
            score = _overlap_score(q_tokens, chunk.get("text", ""))
            if score <= 0:
                continue
            scored.append({
                "text": chunk.get("text", ""),
                "meta": dict(chunk.get("meta", {})),
                "score": round(score, 6),
                "rrf_score": round(score, 6),
            })
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]

    return hybrid_search


def _rerank_passages(query, passages, top_k=5, session_id=None, min_score=None):
    q_tokens = set(_tokens(query))
    for item in passages:
        item["rerank_score"] = round(_overlap_score(q_tokens, item.get("text", "")), 6)
    passages.sort(key=lambda item: item.get("rerank_score", 0), reverse=True)
    return passages[:top_k]


def build_gate_state(corpus: dict[str, list[dict[str, Any]]]) -> SimpleNamespace:
    """Build a fake AppState that drives the REAL ``_do_retrieval``.

    Only ``hybrid_search``/``rerank_passages`` are faked (they need a model);
    every other stage delegates to the production implementation so the gate
    exercises the code Phase 3/4 actually touch.
    """
    from core.context_pkg.intent_filter import filter_context_by_query_intent
    from core.pipeline_executor import reorder_context
    from core.search import format_context

    holder: dict[str, Any] = {}

    class _Logger:
        def start_timer(self, *a, **k):
            return None

        def end_timer(self, *a, **k):
            return 0.0

        def retrieval_performance(self, *a, **k):
            return None

        def info(self, *a, **k):
            return None

    state = SimpleNamespace()
    state.rag_logger = _Logger()
    state.normalize_text = lambda text: text
    state.hybrid_pool = None
    state.current_llm_path = ""
    state.get_index = lambda kb: (None, corpus.get(kb, []), None)
    state.hybrid_search = _make_hybrid_search(holder)
    state.rerank_passages = _rerank_passages
    state.reorder_context = lambda items: reorder_context(items)
    state.filter_context_by_query_intent = filter_context_by_query_intent
    state.format_context = lambda items, **kw: (format_context(items), list(items))
    state._gate_capture = holder
    return state


def retrieve_case_via_do_retrieval(case: dict[str, Any], state: SimpleNamespace,
                                   top_k: int = 5) -> list[dict[str, Any]]:
    """Run one golden case through the REAL ``_do_retrieval`` and return ctx items."""
    from routes import ask_pipeline

    req = SimpleNamespace(
        question=case["question"],
        kb=case["kb"],
        top_k=top_k,
        multi_hop=False,
        use_reranker=True,
        llm_model=None,
    )
    result = ask_pipeline._do_retrieval(
        req, state, emb_model=None, llm=None, debug_session_id="gate"
    )
    # _do_retrieval returns a tuple; ctx_items is index 4.
    ctx_items = result[4]
    return ctx_items
