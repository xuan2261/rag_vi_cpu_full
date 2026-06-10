"""Common Vietnamese words must not be mistaken for anaphoric pronoun refs.

Pronoun-based lock inheritance fired whenever a short query contained a token
like "nay" or "do". After diacritic stripping the demonstrative "này" (this)
collapsed onto the temporal "nay" (as in "năm nay" = this year), and "đó"
(that) collapsed onto "do" (because / "lý do" = reason). A genuinely new short
question that merely happens to contain those homographs was force-inherited.

Matching with diacritics preserved keeps real demonstratives ("Điều này",
"điều đó") inheriting while rejecting the homographs.
"""

from __future__ import annotations

import numpy as np

from core.session_kb_state import SessionKBStore, _has_pronoun_ref
from core.kb_router import RoutingMode


def _store():
    return SessionKBStore(ttl_minutes=30)


def _silent_update(store, sid, kb, vec):
    store.update(sid, kb, RoutingMode.SILENT, np.asarray(vec, dtype=np.float32))


def test_temporal_nay_not_treated_as_pronoun_ref():
    # "năm nay" = this year — not an anaphoric reference.
    assert _has_pronoun_ref("Học phí năm nay là bao nhiêu?") is False


def test_reason_do_not_treated_as_pronoun_ref():
    # "lý do" = reason — not the demonstrative "đó".
    assert _has_pronoun_ref("Lý do tuyển sinh thay đổi là gì?") is False


def test_genuine_demonstrative_still_detected():
    assert _has_pronoun_ref("Điều này có gì khác?") is True
    assert _has_pronoun_ref("Quy định đó áp dụng khi nào?") is True


def test_new_short_question_with_homograph_not_force_inherited():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    # Topic-shifted, short, contains "nay" (năm nay) — must NOT inherit.
    inherited = store.should_inherit(
        "s1", "Học phí năm nay là bao nhiêu?", np.array([0.0, 1.0], dtype=np.float32)
    )
    assert inherited is None
