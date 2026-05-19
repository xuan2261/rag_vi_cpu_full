"""Phase 02 Cycle 8 — multi_hop_context wrapper decision.

`core.pipeline_executor.multi_hop_context` was a guaranteed-broken wrapper:
it forwards `load_index_fn=None` into `core.search.multi_hop_context`, which
then crashes with TypeError on the first hop. The actual multi-hop path lives
in `index_and_run._multi_hop_context_with_index` and is wired into AppState
at startup, so the broken wrapper has zero callers in the codebase.

Decision: delete the dead wrapper rather than fix-and-leave-unused. These
tests enforce the deletion and verify the live path still resolves.
"""

from __future__ import annotations

import importlib

import pytest


class TestBrokenWrapperDeleted:
    def test_pipeline_executor_does_not_export_multi_hop_context(self):
        """The dead wrapper must be removed — keeping a permanently-broken
        function around invites accidental use."""
        from core import pipeline_executor

        assert not hasattr(pipeline_executor, "multi_hop_context"), (
            "core.pipeline_executor.multi_hop_context is the broken wrapper "
            "(load_index_fn=None → TypeError) and must be deleted; "
            "real multi-hop lives at index_and_run._multi_hop_context_with_index"
        )

    def test_pipeline_executor_no_longer_imports_core_multi_hop_context(self):
        """Drift check: the broken wrapper imported core.search.multi_hop_context
        as `core_multi_hop_context`. After deletion, that import name should
        also be gone."""
        from core import pipeline_executor

        assert not hasattr(pipeline_executor, "core_multi_hop_context"), (
            "core.pipeline_executor still aliases core.search.multi_hop_context; "
            "remove the dead import along with the wrapper"
        )


class TestLiveMultiHopPathIntact:
    def test_core_search_multi_hop_context_still_callable(self):
        """The live multi-hop function in core.search must still exist —
        we only delete the dead wrapper, not the underlying implementation."""
        from core import search as core_search

        assert hasattr(core_search, "multi_hop_context")
        assert callable(core_search.multi_hop_context)

    def test_index_and_run_multi_hop_wiring_imports_clean(self):
        """index_and_run.py wires `_multi_hop_context_with_index` into AppState.
        After Cycle 8 deletion the import surface must remain importable."""
        # We can't import index_and_run directly (it has CLI side-effects),
        # but we can read it and confirm the wiring helper is still defined.
        import inspect
        from pathlib import Path

        source = Path("index_and_run.py").read_text(encoding="utf-8")
        assert "_multi_hop_context_with_index" in source, (
            "index_and_run.py must still define the live multi-hop wiring helper"
        )
        # And it must NOT import the deleted broken wrapper
        assert "from core.pipeline_executor import multi_hop_context" not in source
        assert ", multi_hop_context," not in source.split("from core.pipeline_executor")[1].split(")")[0] if "from core.pipeline_executor" in source else True
