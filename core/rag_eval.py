from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable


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
        selected = [case for case in selected if tag_set.intersection(case.get("tags", []))]
    if case_ids:
        id_set = set(case_ids)
        selected = [case for case in selected if case.get("id") in id_set]
    if kb:
        selected = [case for case in selected if case.get("kb") == kb]
    return selected


def score_case(
    case: dict[str, Any],
    retrieval_items: list[dict[str, Any]],
    answer: str = "",
    latency_seconds: float = 0.0,
) -> dict[str, Any]:
    expected_sources = case.get("expected_sources", [])
    expected_articles = case.get("expected_articles", [])
    evidence_text = answer or "\n".join(str(item.get("text", "")) for item in retrieval_items)
    top_sources = [_source_name(item) for item in retrieval_items[:3]]
    articles = [_article_text(item) for item in retrieval_items]

    top1_source_hit = _has_any_match(top_sources[:1], expected_sources)
    top3_source_hit = _has_any_match(top_sources, expected_sources)
    article_hit = _has_any_match(articles, expected_articles)
    must_contain_pass = _contains_all(evidence_text, case.get("must_contain", []))
    must_not_contain_pass = not _contains_any(evidence_text, case.get("must_not_contain", []))
    not_found_pass = _not_found_pass(case, retrieval_items, answer, top3_source_hit, article_hit)

    return {
        "case_id": case["id"],
        "kb": case["kb"],
        "answerable": case["answerable"],
        "top1_source_hit": top1_source_hit,
        "top3_source_hit": top3_source_hit,
        "article_hit": article_hit,
        "citation_valid": _citation_valid(case, articles, answer),
        "must_contain_pass": must_contain_pass,
        "must_not_contain_pass": must_not_contain_pass,
        "not_found_pass": not_found_pass,
        "latency_seconds": round(latency_seconds, 4),
        "retrieved_sources": top_sources,
        "retrieved_articles": articles[:3],
        "retrieval_retry_count": _retrieval_retry_count(retrieval_items),
        "query_expansion_count": _query_expansion_count(retrieval_items),
        "validator_action": _validator_action(retrieval_items),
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
            metrics = score_case(case, items, latency_seconds=latency)
            results.append({"case": case, "metrics": metrics, "error": ""})
        except Exception as exc:
            latency = time.perf_counter() - started
            results.append(
                {
                    "case": case,
                    "metrics": score_case(case, [], latency_seconds=latency),
                    "error": sanitize_error(exc),
                }
            )
        if delay_seconds > 0:
            time.sleep(delay_seconds)
    return results


def summarize_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    answerable_results = [
        result for result in results if result["metrics"].get("answerable", True)
    ]
    retrieval_metric_names = [
        "top1_source_hit",
        "top3_source_hit",
        "article_hit",
        "citation_valid",
        "must_contain_pass",
        "must_not_contain_pass",
    ]
    summary = {
        "cases": len(results),
        "answerable_cases": len(answerable_results),
        "negative_cases": len(results) - len(answerable_results),
        "errors": sum(1 for result in results if result["error"]),
    }
    for name in retrieval_metric_names:
        values = [bool(result["metrics"][name]) for result in answerable_results]
        summary[name] = round(sum(values) / len(values), 4) if values else 0.0
    not_found_values = [bool(result["metrics"]["not_found_pass"]) for result in results]
    summary["not_found_pass"] = (
        round(sum(not_found_values) / len(not_found_values), 4) if not_found_values else 0.0
    )
    summary["retrieval_retry_count"] = sum(
        int(result["metrics"].get("retrieval_retry_count", 0)) for result in results
    )
    summary["query_expansion_count"] = sum(
        int(result["metrics"].get("query_expansion_count", 0)) for result in results
    )
    summary["validator_retry_count"] = sum(
        1 for result in results
        if result["metrics"].get("validator_action") in ("retry", "fallback")
    )
    summary["validator_fallback_count"] = sum(
        1 for result in results
        if result["metrics"].get("validator_action") == "fallback"
    )
    summary["validator_fallback_rate"] = (
        round(summary["validator_fallback_count"] / len(results), 4) if results else 0.0
    )
    summary["echo_response_count"] = sum(
        1 for result in results if result["metrics"].get("echo_response")
    )
    summary["echo_response_rate"] = (
        round(summary["echo_response_count"] / len(results), 4) if results else 0.0
    )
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
    for key, value in summary.items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Cases"])
    for result in results:
        case = result["case"]
        metrics = result["metrics"]
        status = "ERROR" if result["error"] else "OK"
        lines.append(f"- {case['id']} ({case['kb']}): {status}")
        if result["error"]:
            lines.append(f"  - error: `{result['error']}`")
        lines.append(
            "  - top3_source_hit: {top3_source_hit}; article_hit: {article_hit}; "
            "citation_valid: {citation_valid}; latency: {latency_seconds}s".format(**metrics)
        )
    return "\n".join(lines) + "\n"


def _source_name(item: dict[str, Any]) -> str:
    source = str(item.get("meta", {}).get("source", ""))
    return Path(source).name


def _article_text(item: dict[str, Any]) -> str:
    meta = item.get("meta", {})
    return " ".join(str(meta.get(key, "")) for key in ("article", "article_title", "title"))


def _retrieval_retry_count(items: list[dict[str, Any]]) -> int:
    seen = False
    for item in items or []:
        meta = item.get("meta", {}) if isinstance(item, dict) else {}
        retry = meta.get("_retrieval_retry", {}) if isinstance(meta, dict) else {}
        if isinstance(retry, dict) and retry.get("attempted"):
            seen = True
            break
    return 1 if seen else 0


def _query_expansion_count(items: list[dict[str, Any]]) -> int:
    for item in items or []:
        meta = item.get("meta", {}) if isinstance(item, dict) else {}
        expansion = meta.get("_query_expansion", {}) if isinstance(meta, dict) else {}
        if isinstance(expansion, dict) and expansion.get("used"):
            return 1
    return 0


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


def _has_any_match(actual_values: list[str], expected_values: list[str]) -> bool:
    if not expected_values:
        return False
    actual = " ".join(_normalize(value) for value in actual_values)
    return any(_normalize(expected) in actual for expected in expected_values)


def _contains_all(text: str, expected_terms: list[str]) -> bool:
    normalized = _normalize(text)
    return all(_normalize(term) in normalized for term in expected_terms)


def _contains_any(text: str, forbidden_terms: list[str]) -> bool:
    normalized = _normalize(text)
    return any(_normalize(term) in normalized for term in forbidden_terms)


def _citation_valid(case: dict[str, Any], articles: list[str], answer: str) -> bool:
    allowed = case.get("allowed_citations", [])
    if not allowed:
        return not case.get("answerable", True)
    return _has_any_match(articles + [answer], allowed)


def _not_found_pass(
    case: dict[str, Any],
    retrieval_items: list[dict[str, Any]],
    answer: str,
    source_hit: bool,
    article_hit: bool,
) -> bool:
    if case.get("answerable", True):
        return True
    if answer:
        return "khong tim thay" in _normalize(answer)
    return not retrieval_items or (not source_hit and not article_hit)
