from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable

_REFUSAL_PHRASES = ("khong tim thay", "khong co thong tin", "khong du can cu")
_RETRIEVAL_METRICS = (
    "top1_source_hit",
    "top3_source_hit",
    "article_hit",
    "citation_valid",
    "must_contain_pass",
    "must_not_contain_pass",
)


def load_catalog(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as file:
        catalog = json.load(file)
    if not isinstance(catalog, list):
        raise ValueError("Golden catalog must be a JSON array")
    return catalog


def filter_cases(
    catalog: list[dict[str, Any]],
    tags: list[str] | None = None,
    case_ids: list[str] | None = None,
    kb: str | None = None,
) -> list[dict[str, Any]]:
    selected = catalog
    if tags:
        tag_set = set(tags)
        selected = [c for c in selected if tag_set.intersection(c.get("tags", []))]
    if case_ids:
        id_set = set(case_ids)
        selected = [c for c in selected if c.get("id") in id_set]
    if kb:
        selected = [c for c in selected if c.get("kb") == kb]
    return selected


def score_case(
    case: dict[str, Any],
    retrieval_items: list[dict[str, Any]],
    answer: str = "",
    latency_seconds: float = 0.0,
) -> dict[str, Any]:
    expected_sources = case.get("expected_sources", [])
    expected_articles = case.get("expected_articles", [])
    evidence_text = answer or "\n".join(str(i.get("text", "")) for i in retrieval_items)
    top_sources = [_source_name(i) for i in retrieval_items[:3]]
    articles = [_article_text(i) for i in retrieval_items]
    top1_source_hit = _has_source_match(top_sources[:1], expected_sources)
    top3_source_hit = _has_source_match(top_sources, expected_sources)
    article_hit = _has_any_match(articles, expected_articles)
    return {
        "case_id": case["id"],
        "kb": case["kb"],
        "answerable": case["answerable"],
        "top1_source_hit": top1_source_hit,
        "top3_source_hit": top3_source_hit,
        "article_hit": article_hit,
        "reciprocal_rank": _reciprocal_rank(articles, expected_articles),
        "citation_valid": _citation_valid(case, articles, answer),
        "must_contain_pass": _contains_all(evidence_text, case.get("must_contain", [])),
        "must_not_contain_pass": not _contains_any(evidence_text, case.get("must_not_contain", [])),
        "not_found_pass": _not_found_pass(case, retrieval_items, answer, top3_source_hit, article_hit),
        "latency_seconds": round(latency_seconds, 4),
        "retrieved_sources": top_sources,
        "retrieved_articles": articles[:3],
        "retrieval_retry_count": _retrieval_retry_count(retrieval_items),
        "query_expansion_count": _query_expansion_count(retrieval_items),
        "validator_action": _validator_action(retrieval_items),
        "validator_retry_skipped": _validator_retry_skipped(retrieval_items),
        "echo_response": _echo_response(evidence_text, case.get("question", "")),
    }


def run_retrieval_eval(
    cases: list[dict[str, Any]],
    retrieve: Callable[[dict[str, Any]], list[dict[str, Any]]],
    delay_seconds: float = 0.0,
) -> list[dict[str, Any]]:
    results = []
    for case in cases:
        started = time.perf_counter()
        try:
            items = retrieve(case)
            latency = time.perf_counter() - started
            results.append({"case": case, "metrics": score_case(case, items, latency_seconds=latency), "error": ""})
        except Exception as exc:
            latency = time.perf_counter() - started
            results.append({"case": case, "metrics": score_case(case, [], latency_seconds=latency), "error": sanitize_error(exc)})
        if delay_seconds > 0:
            time.sleep(delay_seconds)
    return results


def summarize_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    ans = [r for r in results if r["metrics"].get("answerable", True)]
    n, n_ans = len(results), len(ans)
    summary: dict[str, Any] = {
        "cases": n,
        "answerable_cases": n_ans,
        "negative_cases": n - n_ans,
        "errors": sum(1 for r in results if r["error"]),
    }
    for name in _RETRIEVAL_METRICS:
        summary[name] = round(sum(bool(r["metrics"][name]) for r in ans) / n_ans, 4) if n_ans else 0.0
    summary["mrr"] = round(sum(float(r["metrics"].get("reciprocal_rank", 0.0)) for r in ans) / n_ans, 4) if n_ans else 0.0
    refusals = [
        r["metrics"]["not_found_pass"] for r in results
        if not r["metrics"].get("answerable", True) and r["metrics"]["not_found_pass"] is not None
    ]
    summary["not_found_pass"] = round(sum(refusals) / len(refusals), 4) if refusals else None
    summary["retrieval_retry_count"] = sum(int(r["metrics"].get("retrieval_retry_count", 0)) for r in results)
    summary["query_expansion_count"] = sum(int(r["metrics"].get("query_expansion_count", 0)) for r in results)
    summary["validator_retry_count"] = sum(1 for r in results if r["metrics"].get("validator_action") in ("retry", "fallback"))
    summary["validator_retry_skipped_count"] = sum(
        1 for r in results
        if r["metrics"].get("validator_action") == "fallback" and bool(r["metrics"].get("validator_retry_skipped", 0))
    )
    summary["validator_fallback_count"] = sum(1 for r in results if r["metrics"].get("validator_action") == "fallback")
    summary["validator_fallback_rate"] = round(summary["validator_fallback_count"] / n, 4) if n else 0.0
    summary["echo_response_count"] = sum(1 for r in results if r["metrics"].get("echo_response"))
    summary["echo_response_rate"] = round(summary["echo_response_count"] / n, 4) if n else 0.0
    return summary


def sanitize_error(exc: Exception) -> str:
    message = str(exc).splitlines()[0][:180]
    message = re.sub(r"[A-Za-z]:\\[^\s`'\"]+", "<path>", message)
    message = re.sub(r"/(?:[^/\s`'\"]+/)+[^/\s`'\"]+", "<path>", message)
    return f"{type(exc).__name__}: {message}"


def write_reports(results: list[dict[str, Any]], output_dir: Path, timestamp: str) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = summarize_results(results)
    payload = {"summary": summary, "results": results}
    json_path = output_dir / f"rag-accuracy-eval-{timestamp}.json"
    md_path = output_dir / f"rag-accuracy-eval-{timestamp}.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_render_markdown(summary, results), encoding="utf-8")
    return json_path, md_path


def _render_markdown(summary: dict[str, Any], results: list[dict[str, Any]]) -> str:
    lines = ["# RAG Accuracy Eval", "", "## Summary"]
    lines.extend(f"- {key}: {value}" for key, value in summary.items())
    lines.extend(["", "## Cases"])
    for result in results:
        case, metrics = result["case"], result["metrics"]
        lines.append(f"- {case['id']} ({case['kb']}): {'ERROR' if result['error'] else 'OK'}")
        if result["error"]:
            lines.append(f"  - error: `{result['error']}`")
        lines.append(
            "  - top3_source_hit: {top3_source_hit}; article_hit: {article_hit}; "
            "citation_valid: {citation_valid}; latency: {latency_seconds}s".format(**metrics)
        )
    return "\n".join(lines) + "\n"


def _source_basename(source: str) -> str:
    return re.split(r"[\\/]", str(source or ""))[-1]


def _source_name(item: dict[str, Any]) -> str:
    return _source_basename(str(item.get("meta", {}).get("source", "")))


def _article_text(item: dict[str, Any]) -> str:
    meta = item.get("meta", {})
    return " ".join(str(meta.get(key, "")) for key in ("article", "article_title", "title"))


def _meta_flag(items: list[dict[str, Any]], section: str, flag: str) -> int:
    for item in items or []:
        meta = item.get("meta", {}) if isinstance(item, dict) else {}
        data = meta.get(section, {}) if isinstance(meta, dict) else {}
        if isinstance(data, dict) and data.get(flag):
            return 1
    return 0


def _retrieval_retry_count(items: list[dict[str, Any]]) -> int:
    return _meta_flag(items, "_retrieval_retry", "attempted")


def _query_expansion_count(items: list[dict[str, Any]]) -> int:
    return _meta_flag(items, "_query_expansion", "used")


def _validator_retry_skipped(items: list[dict[str, Any]]) -> int:
    return _meta_flag(items, "_validation", "retry_skipped")


def _validator_action(items: list[dict[str, Any]]) -> str:
    for item in items or []:
        meta = item.get("meta", {}) if isinstance(item, dict) else {}
        validation = meta.get("_validation", {}) if isinstance(meta, dict) else {}
        if isinstance(validation, dict) and validation:
            return str(validation.get("final_action", "keep"))
    return "unknown"


def _echo_response(answer: str, question: str) -> bool:
    if not answer or not question:
        return False
    from core.validation.response_validator_core import get_response_validator
    return bool(get_response_validator()._is_echo_response(answer, question))


def _normalize(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn").casefold()


def _term_matches(haystack_norm: str, needle_norm: str) -> bool:
    needle = (needle_norm or "").strip()
    if not needle:
        return False
    return re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", haystack_norm) is not None


def _has_source_match(actual_sources: list[str], expected_sources: list[str]) -> bool:
    if not expected_sources:
        return False
    actual_set = {_normalize(_source_basename(v)) for v in actual_sources if str(v).strip()}
    return any((n := _normalize(_source_basename(e))) and n in actual_set for e in expected_sources)


def _has_any_match(actual_values: list[str], expected_values: list[str]) -> bool:
    if not expected_values:
        return False
    actual_list = [_normalize(v) for v in actual_values if str(v).strip()]
    return any(
        (n := _normalize(e)) and any(_term_matches(a, n) for a in actual_list)
        for e in expected_values
    )


def _reciprocal_rank(articles: list[str], expected_articles: list[str]) -> float:
    if not expected_articles:
        return 0.0
    for rank, article in enumerate(articles, start=1):
        if _has_any_match([article], expected_articles):
            return round(1.0 / rank, 6)
    return 0.0


def _contains_all(text: str, expected_terms: list[str]) -> bool:
    norm = _normalize(text)
    return all(_term_matches(norm, _normalize(term)) for term in expected_terms)


def _contains_any(text: str, forbidden_terms: list[str]) -> bool:
    norm = _normalize(text)
    return any(_term_matches(norm, _normalize(term)) for term in forbidden_terms)


def _citation_valid(case: dict[str, Any], articles: list[str], answer: str) -> bool:
    allowed = case.get("allowed_citations", [])
    if not allowed:
        return not case.get("answerable", True)
    if not articles or not any(str(a).strip() for a in articles):
        return False
    return _has_any_match(articles, allowed)


def _not_found_pass(
    case: dict[str, Any],
    retrieval_items: list[dict[str, Any]],
    answer: str,
    source_hit: bool,
    article_hit: bool,
) -> bool | None:
    """Did the system refuse an unanswerable question? None = not measurable.

    Retrieval always returns something and a negative case has no expected
    source, so scoring it without an answer gave a fixed 100%.
    """
    if case.get("answerable", True):
        return True
    if not answer:
        return None if retrieval_items else True
    norm = _normalize(answer)
    return any(_term_matches(norm, phrase) for phrase in _REFUSAL_PHRASES)
