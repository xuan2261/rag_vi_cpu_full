"""Phase 9 — /ask auto-routing integration helper (TDD red phase).

Tests the thin adapter between the FastAPI request model and the resolver
in core.kb_resolver. The endpoint stays thin; this helper decides whether to
short-circuit (chitchat / disambiguate) or rewrite ``req.kb`` for retrieval.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np


# ---------- fakes ----------


class _FakeEmbedding:
    def encode(self, _text):
        return [1.0, 0.0]


class _FakeChitchat:
    def __init__(self, *, hit=False, response="Chào bạn!"):
        self._hit = hit
        self._response = response

    def is_chitchat(self, _q, query_embedding=None):
        return self._hit

    def get_response(self, _q):
        return self._response


class _FakeStore:
    def __init__(self, inherited=None):
        self._inherited = inherited
        self.updated_with = []

    def should_inherit(self, _sid, _q, _emb):
        return self._inherited

    def update(self, sid, kb, mode, emb):
        self.updated_with.append((sid, kb, mode))


def _decision(mode, kb="kb_a", margin=0.20, top1=0.6, top2=("kb_b", 0.4)):
    from core.kb_router import RoutingDecision, RoutingMode, CandidateScore

    return RoutingDecision(
        kb_name=kb,
        mode=RoutingMode(mode),
        confidence=top1,
        top1_sim=top1,
        margin=margin,
        top3_candidates=[
            CandidateScore(kb, top1),
            CandidateScore(top2[0], top2[1]),
        ],
    )


class _FakeRouter:
    def __init__(self, decision):
        self._d = decision
        self.delta_high = 0.15
        self.delta_low = 0.05
        self.abs_floor = 0.30
        self.kb_manager = None
        self.calls = 0

    def route(self, _q, query_embedding=None):
        self.calls += 1
        return self._d

    def resolve_tiebreak(self, *_a, **_kw):
        return self._d.kb_name


def _state(*, router=None, chitchat=None, store=None, embedding=None):
    return SimpleNamespace(
        kb_router=router,
        chitchat_gate=chitchat,
        session_kb_store=store,
        get_emb=lambda *_a, **_kw: embedding,
    )


def _req(kb="auto", question="quy chế đào tạo", session_id="s1"):
    return SimpleNamespace(kb=kb, question=question, session_id=session_id)


# ---------- explicit kb ----------


def test_explicit_kb_returns_passthrough_outcome():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(router=_FakeRouter(_decision("silent")), embedding=_FakeEmbedding())
    outcome = maybe_resolve_auto_kb(_req(kb="chucdanh"), state)
    assert outcome.early_response is None
    assert outcome.resolved_kb is None  # leave req.kb untouched
    assert outcome.routing_metadata == {}


def test_explicit_legacy_default_returns_passthrough():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(router=_FakeRouter(_decision("silent")), embedding=_FakeEmbedding())
    outcome = maybe_resolve_auto_kb(_req(kb="default"), state)
    assert outcome.early_response is None
    assert outcome.resolved_kb is None


# ---------- auto chitchat / disambiguate (early response) ----------


def test_auto_chitchat_returns_canned_early_response():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(
        router=_FakeRouter(_decision("silent")),
        chitchat=_FakeChitchat(hit=True, response="Hi!"),
        store=_FakeStore(),
        embedding=_FakeEmbedding(),
    )
    outcome = maybe_resolve_auto_kb(_req(), state)
    assert outcome.early_response is not None
    assert outcome.early_response["mode"] == "chitchat"
    assert outcome.early_response["answer"] == "Hi!"
    assert outcome.early_response["citations"] == []


def test_auto_disambiguate_returns_early_response_with_candidates():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(
        router=_FakeRouter(_decision("disambiguate", top1=0.20, top2=("kb_b", 0.18))),
        chitchat=_FakeChitchat(),
        store=_FakeStore(),
        embedding=_FakeEmbedding(),
    )
    outcome = maybe_resolve_auto_kb(_req(), state)
    assert outcome.early_response is not None
    assert outcome.early_response["mode"] == "disambiguate"
    candidates = outcome.early_response["candidates"]
    assert {c["kb_name"] for c in candidates} == {"kb_a", "kb_b"}
    assert "similarity" in candidates[0]


# ---------- auto silent / badge / session_lock / rerank ----------


def test_auto_silent_rewrites_kb_and_emits_metadata():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(
        router=_FakeRouter(_decision("silent", margin=0.20)),
        chitchat=_FakeChitchat(),
        store=_FakeStore(),
        embedding=_FakeEmbedding(),
    )
    outcome = maybe_resolve_auto_kb(_req(), state)
    assert outcome.early_response is None
    assert outcome.resolved_kb == "kb_a"
    md = outcome.routing_metadata
    assert md["routing_mode"] == "silent"
    assert md["kb_resolved"] == "kb_a"
    assert md["from_session_lock"] is False
    assert "confidence" in md and "margin" in md


def test_auto_session_lock_rewrites_kb_and_marks_metadata():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(
        router=_FakeRouter(_decision("silent")),
        chitchat=_FakeChitchat(),
        store=_FakeStore(inherited="kb_locked"),
        embedding=_FakeEmbedding(),
    )
    outcome = maybe_resolve_auto_kb(_req(), state)
    assert outcome.resolved_kb == "kb_locked"
    assert outcome.routing_metadata["from_session_lock"] is True


def test_auto_rerank_tiebreak_rewrites_kb_to_winner():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(
        router=_FakeRouter(
            _decision("rerank_tiebreak", kb="kb_a", top1=0.55, top2=("kb_b", 0.53))
        ),
        chitchat=_FakeChitchat(),
        store=_FakeStore(),
        embedding=_FakeEmbedding(),
    )
    outcome = maybe_resolve_auto_kb(_req(), state)
    assert outcome.resolved_kb == "kb_a"
    assert outcome.routing_metadata["routing_mode"] == "rerank_tiebreak"


# ---------- fallbacks ----------


def test_auto_without_router_falls_back_to_default():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(router=None, embedding=_FakeEmbedding())
    outcome = maybe_resolve_auto_kb(_req(), state)
    assert outcome.early_response is None
    assert outcome.resolved_kb == "default"


def test_auto_no_live_kbs_returns_disambiguate_early_response():
    from routes.ask_routing import maybe_resolve_auto_kb
    from core.kb_router import NoLiveKBCandidates

    class _Empty(_FakeRouter):
        def route(self, _q, query_embedding=None):
            raise NoLiveKBCandidates("none")

    state = _state(
        router=_Empty(_decision("silent")),
        chitchat=_FakeChitchat(),
        store=_FakeStore(),
        embedding=_FakeEmbedding(),
    )
    outcome = maybe_resolve_auto_kb(_req(), state)
    assert outcome.early_response is not None
    assert outcome.early_response["mode"] == "disambiguate"
    assert outcome.early_response["candidates"] == []


# ---------- session-id missing on auto ----------


def test_auto_resolves_when_session_id_is_none():
    from routes.ask_routing import maybe_resolve_auto_kb

    state = _state(
        router=_FakeRouter(_decision("silent")),
        chitchat=_FakeChitchat(),
        store=_FakeStore(),
        embedding=_FakeEmbedding(),
    )
    outcome = maybe_resolve_auto_kb(_req(session_id=None), state)
    assert outcome.resolved_kb == "kb_a"


# ---------- Phase 10 wiring: records routing events ----------


def test_silent_route_records_routing_decided_event():
    from routes.ask_routing import maybe_resolve_auto_kb
    from core.routing_events import clear_routing_events, get_routing_events

    clear_routing_events()
    state = _state(
        router=_FakeRouter(_decision("silent", margin=0.20)),
        chitchat=_FakeChitchat(),
        store=_FakeStore(),
        embedding=_FakeEmbedding(),
    )
    maybe_resolve_auto_kb(_req(question="quy chế"), state)
    events = [e for e in get_routing_events() if e.get("type") == "routing_decided"]
    assert len(events) == 1
    e = events[0]
    assert e["kb"] == "kb_a"
    assert e["mode"] == "silent"
    assert "query" not in e
    assert "query_raw" not in e
    assert e["query_redacted"]["len"] == len("quy chế")
    assert len(e["query_redacted"]["sha256_16"]) == 16


def test_chitchat_does_not_record_routing_event():
    from routes.ask_routing import maybe_resolve_auto_kb
    from core.routing_events import clear_routing_events, get_routing_events

    clear_routing_events()
    state = _state(
        router=_FakeRouter(_decision("silent")),
        chitchat=_FakeChitchat(hit=True),
        store=_FakeStore(),
        embedding=_FakeEmbedding(),
    )
    maybe_resolve_auto_kb(_req(), state)
    routing_events = [
        e for e in get_routing_events() if e.get("type") == "routing_decided"
    ]
    assert routing_events == []


def test_explicit_kb_does_not_record_routing_event():
    from routes.ask_routing import maybe_resolve_auto_kb
    from core.routing_events import clear_routing_events, get_routing_events

    clear_routing_events()
    state = _state(router=_FakeRouter(_decision("silent")), embedding=_FakeEmbedding())
    maybe_resolve_auto_kb(_req(kb="chucdanh"), state)
    assert get_routing_events() == []

