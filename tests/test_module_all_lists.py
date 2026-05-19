"""Phase 04 — every split module exposes __all__ (M3-refac)."""

from __future__ import annotations

import importlib

import pytest


REQUIRED_ALL_MODULES = [
    "core.text_processing",
    "core.kb_manager",
    "core.context",
    "core.response_validator",
    "core.rag_debugger",
]


@pytest.mark.parametrize("module_name", REQUIRED_ALL_MODULES)
def test_module_declares_all_list(module_name):
    mod = importlib.import_module(module_name)
    assert hasattr(mod, "__all__"), (
        f"{module_name} must declare __all__ so static-analysis tools see "
        "the intended public surface."
    )
    assert isinstance(mod.__all__, (list, tuple))
    assert len(mod.__all__) > 0


@pytest.mark.parametrize("module_name", REQUIRED_ALL_MODULES)
def test_all_entries_are_actual_attributes(module_name):
    mod = importlib.import_module(module_name)
    if not hasattr(mod, "__all__"):
        pytest.skip(f"{module_name} missing __all__")
    missing = [name for name in mod.__all__ if not hasattr(mod, name)]
    assert not missing, (
        f"{module_name}.__all__ lists symbols that do not exist: {missing}"
    )
