"""Config-driven subsection rules for query-aware context trimming."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any, Callable

import yaml

_RULE_CACHE: dict[Path, tuple[float, list[dict[str, Any]]]] = {}


def clear_subsection_rules_cache() -> None:
    _RULE_CACHE.clear()


def apply_keep_rule(
    text: str,
    query: str,
    rules_path: Path,
    keep_numbered_section: Callable[[str, str], str],
    keep_lettered_item: Callable[[str, str, str], str],
) -> str | None:
    q = _normalize(query)
    body = _normalize(text)
    for rule in _load_rules(rules_path):
        if rule.get("action") not in ("keep_numbered_section", "keep_lettered_item"):
            continue
        if not _matches(rule, q, body):
            continue
        pattern = _regex_pattern(rule.get("section_pattern", ""))
        if not pattern:
            continue
        if rule.get("action") == "keep_lettered_item":
            letter = str(rule.get("letter", "")).strip()
            if not letter:
                continue
            return keep_lettered_item(text, pattern, letter)
        return keep_numbered_section(text, pattern)
    return None


def should_skip(text: str, query: str, rules_path: Path) -> bool | None:
    q = _normalize(query)
    body = _normalize(text)
    matched = False
    for rule in _load_rules(rules_path):
        if rule.get("action") != "skip":
            continue
        if _matches(rule, q, body):
            matched = True
            break
    return True if matched else None


def _load_rules(path: Path) -> list[dict[str, Any]]:
    path = Path(path)
    try:
        stat = path.stat()
    except OSError:
        return []

    cached = _RULE_CACHE.get(path)
    if cached and cached[0] == stat.st_mtime:
        return cached[1]

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []

    raw_rules = data.get("rules", []) if isinstance(data, dict) else []
    rules = [rule for rule in raw_rules if isinstance(rule, dict)]
    _RULE_CACHE[path] = (stat.st_mtime, rules)
    return rules


def _matches(rule: dict[str, Any], query: str, body: str) -> bool:
    return (
        _contains_all(query, rule.get("query_all", []))
        and _contains_any_or_empty(query, rule.get("query_any", []))
        and not _contains_any(query, rule.get("query_none", []))
        and _contains_all(body, rule.get("text_all", []))
        and _contains_any_or_empty(body, rule.get("text_any", []))
        and not _contains_any(body, rule.get("text_none", []))
    )


def _contains_all(text: str, terms: Any) -> bool:
    values = _term_list(terms)
    return all(term in text for term in values)


def _contains_any_or_empty(text: str, terms: Any) -> bool:
    values = _term_list(terms)
    return not values or any(term in text for term in values)


def _contains_any(text: str, terms: Any) -> bool:
    return any(term in text for term in _term_list(terms))


def _term_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [_normalize(value)]
    if isinstance(value, list):
        return [_normalize(str(item)) for item in value if str(item).strip()]
    return []


def _regex_pattern(value: Any) -> str:
    pattern = str(value or "")
    return (
        pattern
        .replace("\\\\n", "\\n")
        .replace("\\\\s", "\\s")
        .replace("\\\\d", "\\d")
        .replace("\\\\.", "\\.")
        .replace("\\\\b", "\\b")
    )


def _normalize(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    normalized = "".join(c for c in nfd if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", normalized).strip()
