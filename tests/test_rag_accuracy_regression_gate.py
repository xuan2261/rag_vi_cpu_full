"""Regression gate that runs the golden set through the REAL ``_do_retrieval``.

WHY this exists (red-team F1): the accuracy runner's ``retrieval`` mode calls
``hybrid_search``/``rerank`` directly and never touches ``_do_retrieval`` — the
function Phase 3/4 actually modify. A green run there is therefore NOT evidence
that the production retrieval orchestration did not regress. This gate drives
``_do_retrieval`` end to end with a deterministic, model-free scorer over real
index chunks (see ``gate_harness``), so a code change in the orchestration is
what moves the numbers.

SCOPE (honest): this is a RETRIEVAL-orchestration gate. The fake scorer ignores
``alpha`` when ranking (it only captures it), so this gate proves:
  1. orchestration does not regress (article/source hit, must_contain floors),
  2. per-intent alpha + top_k reach the live ``hybrid_search`` call site.
It does NOT prove an accuracy *gain* from intent-aware alpha — that needs the
real BGE model and belongs to the deferred answer-mode nightly eval. Likewise
echo-rate/fallback-rate are answer-level (LLM) metrics, not measurable here.

The floors below are the recorded baseline on the current ``master`` code.
Raise them only when a real, intended improvement lands; never lower them to
make a red gate pass.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pytest

from core.rag_eval import load_catalog, score_case

GOLDEN_DIR = Path(__file__).resolve().parent / "_golden" / "rag_accuracy"
CATALOG_PATH = GOLDEN_DIR / "catalog.json"

# Recorded baseline on master (deterministic token-overlap scorer over the
# 22-case golden set). These are FLOORS: Phase 3/4 must keep results >= here.
BASELINE = {
    "answerable_cases": 19,
    "total_cases": 22,
    "top1_source_hit": 19,
    "top3_source_hit": 19,
    "article_hit": 10,
    "must_contain_pass": 11,
    # not_found_pass is gone on purpose: refusal cannot be measured without an
    # answer, and the old retrieval-only value was always 100%.
}


@pytest.fixture(scope="module")
def gate_results():
    import sys

    sys.path.insert(0, str(GOLDEN_DIR))
    import gate_harness as gh

    corpus = gh.load_fixture_corpus()
    state = gh.build_gate_state(corpus)
    catalog = load_catalog(CATALOG_PATH)

    results = []
    for case in catalog:
        items = gh.retrieve_case_via_do_retrieval(case, state, top_k=5)
        metrics = score_case(case, items)
        results.append({"case": case, "metrics": metrics, "alpha": state._gate_capture.get("last_alpha")})
    return results


def _aggregate(gate_results) -> dict:
    answerable = [r for r in gate_results if r["case"]["answerable"]]
    agg = {
        "answerable_cases": len(answerable),
        "total_cases": len(gate_results),
    }
    for name in ("top1_source_hit", "top3_source_hit", "article_hit", "must_contain_pass"):
        agg[name] = sum(int(r["metrics"][name]) for r in answerable)
    return agg


def test_gate_runs_through_real_do_retrieval(gate_results):
    # Sanity: harness exercised _do_retrieval for every case and captured alpha.
    assert len(gate_results) == BASELINE["total_cases"]
    assert all(r["alpha"] is not None for r in gate_results), (
        "hybrid_search was called without alpha — live per-query tuning no-ops"
    )


def test_retrieval_metrics_meet_baseline_floor(gate_results):
    agg = _aggregate(gate_results)
    for name, floor in BASELINE.items():
        assert agg[name] >= floor, (
            f"REGRESSION: {name}={agg[name]} dropped below baseline floor {floor}. "
            f"Full aggregate: {agg}"
        )


def test_per_intent_breakdown_is_reported(gate_results):
    # F7: per-intent accuracy must be measurable for Phase 3 to tune by intent.
    by_intent: dict[str, dict[str, int]] = defaultdict(lambda: {"n": 0, "article_hit": 0})
    for r in gate_results:
        if not r["case"]["answerable"]:
            continue
        intent = r["case"]["intent"]
        by_intent[intent]["n"] += 1
        by_intent[intent]["article_hit"] += int(r["metrics"]["article_hit"])

    assert by_intent, "no per-intent breakdown produced"
    # Every answerable case carries an intent in the enum.
    assert set(by_intent).issubset({"legal", "technical", "comparison", "definition", "general"})
    # Intents that have golden coverage today (Phase 3 wires only these).
    assert {"legal", "definition", "general"}.issubset(set(by_intent))


def test_catalog_intent_matches_live_classifier():
    # Pin catalog['intent'] to the REAL classifier output so per-intent metrics
    # describe the intent the system actually routes on (red-team F5/F7). This
    # also freezes the known over-route traps (e.g. 'hơn' -> comparison) as data.
    from core.intent_classifier import get_intent_classifier

    classifier = get_intent_classifier()
    catalog = load_catalog(CATALOG_PATH)
    drift = []
    for case in catalog:
        live = classifier.classify(case["question"]).intent
        if live != case["intent"]:
            drift.append((case["id"], case["intent"], live))
    assert not drift, f"catalog intent drifted from live classifier: {drift}"
