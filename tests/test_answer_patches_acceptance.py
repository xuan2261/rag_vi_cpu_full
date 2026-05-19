"""Phase 05 Sprint 1 - acceptance + baseline capture for answer patches.

Marked `integration` because real LLM output is required. Excluded from
default `pytest` runs via pytest.ini marker filtering.

Two test classes:

  TestAnswerPatchesBaselineCapture
    Run ONCE before Sprint 2 starts. All patches monkey-patched to no-op
    so we capture LLM raw output without post-hoc rewrites. Snapshot is
    committed under tests/_golden/answer_baseline/<id>.json. Closes
    H2-refac baseline pollution: every Sprint 2 PR compares against this
    frozen snapshot, never against another in-flight branch.

  TestAnswerPatchesRubric
    Run with patches ENABLED (default). Each catalog entry's rubric must
    pass: must-mention synonyms, forbidden terms, article-number proximity
    (M5-refac fix), and optional cosmetic dedup window. This is the
    "patches keep their promise" test.
"""
from __future__ import annotations

import importlib
import json
import re
from pathlib import Path

import pytest

from tests._fixtures.patched_questions_catalog import (
    PATCH_FUNCTIONS_MODULE,
    PATCHED_QUESTIONS,
)


_BASELINE_DIR = Path("tests/_golden/answer_baseline")
_NOOP = lambda x, *a, **kw: x  # noqa: E731 - patches share `(text, *args, **kwargs)` shape


@pytest.fixture
def real_llm_client():
    """Real LLM-backed client. Skips when models are unavailable.

    Sprint 1 capture is intended to run on an operator workstation with
    models loaded; CI without GGUFs hits the skip and stays green."""
    try:
        from core.app_factory import create_app, register_routers
        from fastapi.testclient import TestClient
    except Exception as exc:
        pytest.skip(f"app factory unavailable: {exc}")

    try:
        app = create_app(test_mode=False)
        register_routers(app, data_dir=Path("data"))
    except Exception as exc:
        pytest.skip(f"real-LLM app boot failed: {exc}")

    return TestClient(app, raise_server_exceptions=False)


def _disable_all_patches(monkeypatch):
    mod = importlib.import_module(PATCH_FUNCTIONS_MODULE)
    for q in PATCHED_QUESTIONS:
        fn_name = q["patch_function"]
        if hasattr(mod, fn_name):
            monkeypatch.setattr(mod, fn_name, _NOOP)


def _assert_must_mention(q: dict, variant: str, answer: str) -> None:
    answer_lower = answer.lower()
    for synonym_group in q.get("must_mention_synonyms", []) or []:
        if isinstance(synonym_group, str):
            synonym_group = [synonym_group]
        if not any(syn.lower() in answer_lower for syn in synonym_group):
            pytest.fail(
                f"[{q['id']}] missing required term (any of {synonym_group}) "
                f"for variant {variant!r}\n--- answer ---\n{answer}"
            )


def _assert_must_not_mention(q: dict, variant: str, answer: str) -> None:
    answer_lower = answer.lower()
    for forbidden in q.get("must_NOT_mention", []) or []:
        if forbidden.lower() in answer_lower:
            pytest.fail(
                f"[{q['id']}] forbidden term {forbidden!r} present "
                f"for variant {variant!r}\n--- answer ---\n{answer}"
            )


def _assert_article_proximity(q: dict, variant: str, answer: str) -> None:
    """M5-refac fix: 'Dieu N' must appear with N within 30 chars of 'Dieu'."""
    for art_num in q.get("must_cite_article_numbers", []) or []:
        pattern = rf"(?:Dieu|Diều|dieu)\s+\D{{0,30}}?{re.escape(str(art_num))}"
        if not re.search(pattern, answer, re.IGNORECASE):
            pytest.fail(
                f"[{q['id']}] missing 'Dieu {art_num}' (with proximity) "
                f"for variant {variant!r}\n--- answer ---\n{answer}"
            )


def _assert_no_repeat(q: dict, variant: str, answer: str) -> None:
    window = q.get("no_repeated_phrase_within_chars")
    if not window:
        return
    for i in range(0, len(answer) - 30):
        phrase = answer[i:i + 30]
        if not phrase.strip():
            continue
        if answer.find(phrase, i + 30, i + 30 + window) != -1:
            pytest.fail(
                f"[{q['id']}] phrase {phrase!r} repeats within {window} chars "
                f"for variant {variant!r}\n--- answer ---\n{answer}"
            )


def assert_rubric(q: dict, variant: str, answer: str) -> None:
    _assert_must_mention(q, variant, answer)
    _assert_must_not_mention(q, variant, answer)
    _assert_article_proximity(q, variant, answer)
    _assert_no_repeat(q, variant, answer)


@pytest.mark.integration
class TestAnswerPatchesBaselineCapture:
    """Run ONCE pre-Sprint 2 to freeze LLM raw output (patches disabled)."""

    @pytest.fixture(autouse=True)
    def disable_all_patches(self, monkeypatch):
        _disable_all_patches(monkeypatch)

    @pytest.mark.parametrize("q", PATCHED_QUESTIONS, ids=lambda q: q["id"])
    def test_baseline_capture(self, q, real_llm_client):
        _BASELINE_DIR.mkdir(parents=True, exist_ok=True)
        results = []
        for variant in q["question_variants"]:
            response = real_llm_client.post(
                "/ask", json={"question": variant, "kb": "default"}
            )
            assert response.status_code == 200, (
                f"variant {variant!r} returned {response.status_code}: {response.text}"
            )
            body = response.json()
            results.append(
                {
                    "variant": variant,
                    "answer": body.get("answer", ""),
                    "citations": body.get("citations", []),
                }
            )
        baseline_file = _BASELINE_DIR / f"{q['id']}.json"
        baseline_file.write_text(
            json.dumps(results, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


@pytest.mark.integration
class TestAnswerPatchesRubric:
    """Patches ENABLED (default). Rubric MUST pass for each variant."""

    @pytest.mark.parametrize("q", PATCHED_QUESTIONS, ids=lambda q: q["id"])
    def test_answer_meets_structural_rubric(self, q, real_llm_client):
        for variant in q["question_variants"]:
            response = real_llm_client.post(
                "/ask", json={"question": variant, "kb": "default"}
            )
            assert response.status_code == 200, (
                f"variant {variant!r} returned {response.status_code}: {response.text}"
            )
            answer = response.json().get("answer", "")
            assert_rubric(q, variant, answer)


class TestCatalogShape:
    """Catalog must stay self-consistent. Runs WITHOUT a real LLM."""

    def test_every_entry_has_id_and_patch_function(self):
        ids = {q["id"] for q in PATCHED_QUESTIONS}
        assert len(ids) == len(PATCHED_QUESTIONS), "duplicate question id in catalog"
        for q in PATCHED_QUESTIONS:
            assert q["id"], "empty id"
            assert q["patch_function"], "empty patch_function"
            assert q["question_variants"], (
                f"[{q['id']}] question_variants empty - cannot rubric-check"
            )

    def test_patch_functions_resolve_in_named_module(self):
        """If a patch is renamed/moved, this catches drift early."""
        mod = importlib.import_module(PATCH_FUNCTIONS_MODULE)
        missing = [
            q["patch_function"]
            for q in PATCHED_QUESTIONS
            if not hasattr(mod, q["patch_function"])
        ]
        assert not missing, (
            f"patch functions not in {PATCH_FUNCTIONS_MODULE}: {missing}. "
            "Update PATCH_FUNCTIONS_MODULE in the catalog after Phase 04 Sprint 1."
        )
