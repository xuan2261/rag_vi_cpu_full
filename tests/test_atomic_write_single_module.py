"""Atomic text-write helper must live in a single module.

Two modules historically defined `_write_text_atomic` with diverging behaviour
(`core.atomic_write` — the production impl used by analytics/app_config/model
tracker — and `core._atomic_io`). They must resolve to one implementation so a
fix to durability/retry logic can't drift between call sites.
"""

from __future__ import annotations


def test_atomic_write_module_consolidated():
    from core.atomic_write import _write_text_atomic as canonical
    from core._atomic_io import _write_text_atomic as alias

    assert alias is canonical, (
        "core._atomic_io._write_text_atomic must re-export the canonical "
        "core.atomic_write implementation"
    )
