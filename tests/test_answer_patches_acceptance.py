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
import unicodedata
from pathlib import Path

import pytest

from tests._fixtures.patched_questions_catalog import (
    PATCH_FUNCTIONS_MODULE,
    PATCHED_QUESTIONS,
)


_BASELINE_DIR = Path("tests/_golden/answer_baseline")
_NOOP = lambda x, *a, **kw: x  # noqa: E731 - patches share `(text, *args, **kwargs)` shape


def _project_root() -> Path:
    """Repo root - parent of the `tests/` directory holding this file."""
    return Path(__file__).resolve().parent.parent


def _normalize_citations(citations):
    """Rewrite absolute citation `source` paths to repo-relative POSIX form
    so baseline JSON snapshots survive cross-machine and cross-checkout runs.
    Non-string sources or paths outside the repo root pass through unchanged.
    """
    root = _project_root().resolve()
    out = []
    for cit in citations or []:
        if not isinstance(cit, dict):
            out.append(cit)
            continue
        cit = dict(cit)
        src = cit.get("source")
        if isinstance(src, str):
            try:
                rel = Path(src).resolve().relative_to(root)
                cit["source"] = rel.as_posix()
            except (ValueError, OSError):
                pass
        out.append(cit)
    return out


@pytest.fixture(autouse=True)
def reset_singletons():
    """Override conftest.reset_singletons.

    The integration tests below need an initialized app state alive across
    each test (kb_manager, AppState._app_state, model loaders, rag_debugger).
    The project-level autouse reset wipes those singletons between tests,
    leaving /ask with `state.rag_debugger is None` and crashing the request.
    Non-integration TestCatalogShape only does importlib introspection and
    is unaffected by skipping the reset.
    """
    yield


@pytest.fixture
def real_llm_client():
    """Real LLM-backed client. Skips when models are unavailable.

    Imports `index_and_run` to trigger module-level `init_app_state(...)`
    which wires all loaders and singletons. Subsequent /ask calls run the
    real RAG pipeline against the live KB. Sprint 1 capture is intended to
    run on an operator workstation with models loaded; CI without GGUFs
    hits the skip and stays green."""
    try:
        import index_and_run  # noqa: F401 - module body wires AppState
        from fastapi.testclient import TestClient
    except Exception as exc:
        pytest.skip(f"real-LLM app boot failed: {exc}")

    return TestClient(index_and_run.app, raise_server_exceptions=False)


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
    """M5-refac fix: 'Điều N' must appear with N within 30 chars of 'Điều'.

    Real LLM output emits 'Điều' with full diacritics; ASCII fallback
    'Dieu' is also accepted for any test fixture that strips accents.
    Normalize answer to NFC so composed/decomposed forms compare equal.
    """
    answer_nfc = unicodedata.normalize("NFC", answer)
    for art_num in q.get("must_cite_article_numbers", []) or []:
        pattern = rf"(?:Điều|điều|Dieu|dieu)\s+\D{{0,30}}?{re.escape(str(art_num))}"
        if not re.search(pattern, answer_nfc, re.IGNORECASE):
            pytest.fail(
                f"[{q['id']}] missing 'Điều {art_num}' (with proximity) "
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
                "/ask", json={"question": variant, "kb": q["kb"]}
            )
            assert response.status_code == 200, (
                f"variant {variant!r} returned {response.status_code}: {response.text}"
            )
            body = response.json()
            results.append(
                {
                    "variant": variant,
                    "kb": q["kb"],
                    "answer": body.get("answer", ""),
                    "citations": _normalize_citations(body.get("citations", [])),
                }
            )
        baseline_file = _BASELINE_DIR / f"{q['id']}.json"
        baseline_file.write_text(
            json.dumps(results, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


_SPRINT2_PENDING_IDS = {
    "starter_lecturer_time",
    "exam_eligibility",
    "retake_conditions",
    "truong_khoa_scope",
    "lecturer_object_filter",
    "starter_lecturer_alt_phrasing",
}
"""Question ids whose patches don't yet meet the catalog rubric.

Sprint 1 reality (2026-05-19): six of seven rubrics fail with patches
enabled. Each Sprint 2 PR removes the matching id from this set as the
root-cause fix lands and the test flips from xfail to pass.
"""


def _rubric_params():
    params = []
    for q in PATCHED_QUESTIONS:
        marks = []
        if q["id"] in _SPRINT2_PENDING_IDS:
            marks.append(
                pytest.mark.xfail(
                    strict=True,
                    reason=(
                        "Sprint 2 root-cause fix must convert to PASS; "
                        "current patch does not satisfy the catalog rubric"
                    ),
                )
            )
        params.append(pytest.param(q, marks=marks, id=q["id"]))
    return params


@pytest.mark.integration
class TestAnswerPatchesRubric:
    """Patches ENABLED (default). Rubric MUST pass for each variant.

    Six of seven question rubrics are xfail strict pending Sprint 2
    root-cause fixes; see `_SPRINT2_PENDING_IDS`."""

    @pytest.mark.parametrize("q", _rubric_params())
    def test_answer_meets_structural_rubric(self, q, real_llm_client):
        for variant in q["question_variants"]:
            response = real_llm_client.post(
                "/ask", json={"question": variant, "kb": q["kb"]}
            )
            assert response.status_code == 200, (
                f"variant {variant!r} returned {response.status_code}: {response.text}"
            )
            answer = response.json().get("answer", "")
            assert_rubric(q, variant, answer)


class TestCatalogShape:
    """Catalog must stay self-consistent. Runs WITHOUT a real LLM.

    Note: shares the module-level `reset_singletons` override that keeps
    AppState alive across the integration tests in this file. These two
    methods only do importlib introspection and don't touch shared state,
    so the skipped reset is safe. Anyone adding stateful checks here
    should restore reset behavior locally.
    """

    def test_every_entry_has_id_and_patch_function(self):
        ids = {q["id"] for q in PATCHED_QUESTIONS}
        assert len(ids) == len(PATCHED_QUESTIONS), "duplicate question id in catalog"
        for q in PATCHED_QUESTIONS:
            assert q["id"], "empty id"
            assert q["patch_function"], "empty patch_function"
            assert q.get("kb"), f"[{q['id']}] missing kb - baseline capture needs target KB"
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
