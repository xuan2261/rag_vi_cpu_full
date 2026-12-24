"""A committed UTF-8 requirements.txt must exist (Dockerfile copies it) and must
declare nh3 and core runtime dependencies so output_safety uses the allowlist
sanitizer rather than the weaker regex fallback in deployed environments."""
from __future__ import annotations

import os

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REQ_PATH = os.path.join(_REPO_ROOT, "requirements.txt")

_CORE_RUNTIME_DEPS = [
    "nh3",
    "psutil",
    "python-multipart",
    "cachetools",
    "pypdf",
    "faiss-cpu",
    "fastapi",
    "llama-cpp-python",
    "python-docx",
    "rank-bm25",
]


def _read_requirements() -> str:
    with open(_REQ_PATH, encoding="utf-8") as f:
        return f.read()


def test_requirements_txt_exists_and_is_utf8():
    assert os.path.exists(_REQ_PATH), "requirements.txt missing (Dockerfile needs it)"
    text = _read_requirements()
    assert "\x00" not in text, "requirements.txt looks like UTF-16, not UTF-8"


def test_requirements_lists_core_runtime_deps():
    text = _read_requirements().lower()
    missing = [d for d in _CORE_RUNTIME_DEPS if d not in text]
    assert not missing, f"requirements.txt missing core deps: {missing}"


def test_output_safety_uses_nh3_when_available(monkeypatch):
    import core.output_safety as osafe

    if not osafe._NH3_AVAILABLE:
        pytest.skip("nh3 not installed in this environment")

    called = {"n": 0}

    def _sentinel_clean(text, **kwargs):
        called["n"] += 1
        return text

    monkeypatch.setattr(osafe._nh3, "clean", _sentinel_clean)
    osafe.sanitize_answer("<b>hello</b>")
    assert called["n"] == 1, "sanitize_answer did not route through nh3.clean"


def test_output_safety_uses_bleach_fallback_when_nh3_unavailable(monkeypatch):
    import core.output_safety as osafe

    if not osafe._BLEACH_AVAILABLE:
        pytest.skip("bleach not installed in this environment")

    called = {"n": 0}

    def _sentinel_clean(text, **kwargs):
        called["n"] += 1
        return text

    monkeypatch.setattr(osafe, "_NH3_AVAILABLE", False)
    monkeypatch.setattr(osafe._bleach, "clean", _sentinel_clean)
    osafe.sanitize_answer("<b>hello</b>")
    assert called["n"] == 1, "sanitize_answer did not fall back to bleach.clean"
