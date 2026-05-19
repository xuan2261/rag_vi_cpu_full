"""Phase 02 Cycle 9 — `_normalize_placeholder_citations` actions threading.

The helper accepts `actions: Optional[List[str]]` so callers can introspect
what it changed. Two call sites must keep threading `actions`:

  1. `normalize_streaming_answer_text` (Phase 04: core.text_pkg.streaming_orchestrator)
  2. `clean_response_text`              (Phase 04: core.text_pkg.clean_response)

Phase 04 split the original core.text_processing module into a package — both
call sites now live in submodules, but the contract is unchanged.
"""

from __future__ import annotations

import importlib
import inspect
import re

import pytest


_MODULES_TO_SCAN = [
    "core.text_processing",
    "core.text_pkg.streaming_orchestrator",
    "core.text_pkg.clean_response",
    "core.text_pkg.internals",
]


class TestActionsThreaded:
    def test_every_call_site_passes_actions(self):
        call_sites = []
        for mod_name in _MODULES_TO_SCAN:
            mod = importlib.import_module(mod_name)
            try:
                source = inspect.getsource(mod)
            except OSError:
                continue
            for m in re.finditer(r"_normalize_placeholder_citations\((.*?)\)", source, re.DOTALL):
                args = m.group(1)
                if "def " in source[max(0, m.start() - 20):m.start()]:
                    continue
                call_sites.append((mod_name, args))

        assert call_sites, "expected at least one call site across scanned modules"
        for idx, (mod_name, args) in enumerate(call_sites):
            assert "actions" in args, (
                f"call site #{idx + 1} in {mod_name} drops actions parameter: "
                f"_normalize_placeholder_citations({args!r})"
            )

    def test_clean_response_text_threads_actions(self):
        """Specific to the previously-broken second call site."""
        from core.text_processing import clean_response_text

        src = inspect.getsource(clean_response_text)
        assert "_normalize_placeholder_citations(" in src
        assert "_normalize_placeholder_citations(cleaned_text)" not in src
