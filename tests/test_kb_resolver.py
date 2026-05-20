"""Phase 9 — KB resolver orchestration (TDD red phase).

The resolver fans the user query through chitchat → session-lock inherit →
embedding router → tiebreak → disambiguate, returning a structured decision
that ``/ask`` can dispatch on without re-implementing the orchestration.
"""

from __future__ import annotations

import numpy as np


# ---------- fakes ----------


class _FakeEmbedding:
    def __init__(self, vec=(1.0, 0.0)):
        self._vec = list(vec)

    def encode(self, _text):
        return list(self._vec)


class _FakeChitchatGate:
    def __init__(self, *, is_chitchat=False, response="Xin chào!"):
        self._chitchat = is_chitchat
        self._response = response
        self.calls = 0

    def is_chitchat(self, _query, query_embedding=None):
        self.calls += 1
        return self._chitchat

    def get_response(self, _query):
        return self._response


class _FakeSessionStore:
    def __init__(self, *, inherited=None):
        self._inherited = inherited
        self.updated_with = []

    def should_inherit(self, _sid, _query, _emb):
        return self._inherited

    def update(self, sid, kb, mode, emb):
        self.updated_with.append((sid, kb, mode))


class _FakeRouter:
    """Returns a pre-canned RoutingDecision regardless of input."""

    def __init__(self, decision):
        self._decision = decision
        self.calls = 0
        self.delta_high = 0.15
        self.delta_low = 0.05
        self.abs_floor = 0.30
        self.kb_manager = None

    def route(self, _query, query_embedding=None):
        self.calls += 1
        return self._decision

    def resolve_tiebreak(self, query, candidates, search_fn, rerank_fn, top_k=5):
        from core.kb_router_tiebreak import resolve_tiebreak as _resolve

        return _resolve(query, candidates, search_fn, rerank_fn, top_k=top_k)


def _make_decision(mode, kb="kb_a", margin=0.20, top1=0.6, top2=("kb_b", 0.4)):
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


# ---------- explicit kb (admin override) ----------


def test_resolve_explicit_kb_skips_router_and_chitchat():
    from core.kb_resolver import resolve_kb

    chitchat = _FakeChitchatGate(is_chitchat=False)
    router = _FakeRouter(_make_decision("silent"))
    decision = resolve_kb(
        query="Điều kiện tốt nghiệp?",
        requested_kb="chucdanh",
        session_id="s1",
        kb_router=router,
        chitchat_gate=chitchat,
        session_kb_store=_FakeSessionStore(),
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "explicit"
    assert decision.kb_name == "chucdanh"
    assert chitchat.calls == 0
    assert router.calls == 0


def test_resolve_kb_default_legacy_is_explicit_for_backcompat():
    from core.kb_resolver import resolve_kb

    decision = resolve_kb(
        query="hello",
        requested_kb="default",
        session_id=None,
        kb_router=_FakeRouter(_make_decision("silent")),
        chitchat_gate=_FakeChitchatGate(),
        session_kb_store=_FakeSessionStore(),
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "explicit"
    assert decision.kb_name == "default"


# ---------- chitchat ----------


def test_resolve_chitchat_returns_canned_and_skips_router():
    from core.kb_resolver import resolve_kb

    chitchat = _FakeChitchatGate(is_chitchat=True, response="Chào bạn!")
    router = _FakeRouter(_make_decision("silent"))
    store = _FakeSessionStore()
    decision = resolve_kb(
        query="Xin chào",
        requested_kb="auto",
        session_id="s1",
        kb_router=router,
        chitchat_gate=chitchat,
        session_kb_store=store,
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "chitchat"
    assert decision.chitchat_response == "Chào bạn!"
    assert decision.kb_name is None
    assert router.calls == 0
    assert store.updated_with == []  # don't pollute lock state on chitchat


# ---------- session-lock inherit ----------


def test_resolve_inherits_locked_kb_when_store_says_so():
    from core.kb_resolver import resolve_kb

    router = _FakeRouter(_make_decision("silent"))
    decision = resolve_kb(
        query="Điều này là gì?",
        requested_kb="auto",
        session_id="s1",
        kb_router=router,
        chitchat_gate=_FakeChitchatGate(),
        session_kb_store=_FakeSessionStore(inherited="kb_a"),
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "session_lock"
    assert decision.kb_name == "kb_a"
    assert decision.from_session_lock is True
    assert router.calls == 0


# ---------- silent / badge ----------


def test_resolve_silent_route_returns_top1_and_updates_session():
    from core.kb_resolver import resolve_kb

    store = _FakeSessionStore()
    router = _FakeRouter(_make_decision("silent"))
    decision = resolve_kb(
        query="quy chế đào tạo",
        requested_kb="auto",
        session_id="s1",
        kb_router=router,
        chitchat_gate=_FakeChitchatGate(),
        session_kb_store=store,
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "silent"
    assert decision.kb_name == "kb_a"
    assert router.calls == 1
    assert store.updated_with[0][:2] == ("s1", "kb_a")


def test_resolve_badge_mode_is_returned_as_badge():
    from core.kb_resolver import resolve_kb

    decision = resolve_kb(
        query="q",
        requested_kb="auto",
        session_id="s1",
        kb_router=_FakeRouter(_make_decision("badge", margin=0.08)),
        chitchat_gate=_FakeChitchatGate(),
        session_kb_store=_FakeSessionStore(),
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "badge"
    assert decision.kb_name == "kb_a"


# ---------- disambiguate ----------


def test_resolve_disambiguate_returns_candidates_no_kb():
    from core.kb_resolver import resolve_kb

    store = _FakeSessionStore()
    decision = resolve_kb(
        query="q",
        requested_kb="auto",
        session_id="s1",
        kb_router=_FakeRouter(
            _make_decision("disambiguate", kb="kb_a", top1=0.20, top2=("kb_b", 0.18))
        ),
        chitchat_gate=_FakeChitchatGate(),
        session_kb_store=store,
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "disambiguate"
    assert decision.kb_name is None
    assert {c.kb_name for c in decision.candidates} == {"kb_a", "kb_b"}
    assert store.updated_with == []  # don't lock on ambiguous routings


# ---------- rerank tiebreak ----------


def test_resolve_rerank_tiebreak_invokes_resolver_and_returns_winner(monkeypatch):
    from core import kb_resolver

    router = _FakeRouter(
        _make_decision("rerank_tiebreak", kb="kb_a", top1=0.55, top2=("kb_b", 0.53))
    )

    captured = {}

    def fake_resolve_tiebreak(query, candidates, search_fn, rerank_fn, top_k=5):
        captured["called"] = True
        captured["candidates"] = list(candidates)
        return "kb_b"

    monkeypatch.setattr(router, "resolve_tiebreak", fake_resolve_tiebreak)
    decision = kb_resolver.resolve_kb(
        query="q",
        requested_kb="auto",
        session_id="s1",
        kb_router=router,
        chitchat_gate=_FakeChitchatGate(),
        session_kb_store=_FakeSessionStore(),
        embedding=_FakeEmbedding(),
        search_fn=lambda q, kb, k: [],
        rerank_fn=lambda q, ps, k: ps,
    )
    assert decision.mode == "rerank_tiebreak"
    assert decision.kb_name == "kb_b"
    assert captured["called"] is True


def test_resolve_rerank_tiebreak_falls_back_to_top1_without_search_fn():
    from core.kb_resolver import resolve_kb

    decision = resolve_kb(
        query="q",
        requested_kb="auto",
        session_id="s1",
        kb_router=_FakeRouter(
            _make_decision("rerank_tiebreak", kb="kb_a", top1=0.55, top2=("kb_b", 0.53))
        ),
        chitchat_gate=_FakeChitchatGate(),
        session_kb_store=_FakeSessionStore(),
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "rerank_tiebreak"
    assert decision.kb_name == "kb_a"


# ---------- empty router pool ----------


def test_resolve_when_no_live_kbs_returns_disambiguate():
    from core.kb_resolver import resolve_kb
    from core.kb_router import NoLiveKBCandidates

    class _RaisingRouter(_FakeRouter):
        def route(self, _query, query_embedding=None):
            raise NoLiveKBCandidates("no go_live")

    decision = resolve_kb(
        query="q",
        requested_kb="auto",
        session_id="s1",
        kb_router=_RaisingRouter(_make_decision("silent")),
        chitchat_gate=_FakeChitchatGate(),
        session_kb_store=_FakeSessionStore(),
        embedding=_FakeEmbedding(),
    )
    assert decision.mode == "disambiguate"
    assert decision.kb_name is None
    assert decision.candidates == []


# ---------- query embedding caching ----------


def test_resolve_passes_cached_query_embedding_to_chitchat_gate():
    from core.kb_resolver import resolve_kb

    captured = {}

    class _Embedding(_FakeEmbedding):
        def encode(self, text):
            captured.setdefault("encode_calls", 0)
            captured["encode_calls"] += 1
            return super().encode(text)

    class _Gate(_FakeChitchatGate):
        def is_chitchat(self, query, query_embedding=None):
            captured["query_emb_passed"] = query_embedding is not None
            return False

    resolve_kb(
        query="quy chế đào tạo",
        requested_kb="auto",
        session_id="s1",
        kb_router=_FakeRouter(_make_decision("silent")),
        chitchat_gate=_Gate(),
        session_kb_store=_FakeSessionStore(),
        embedding=_Embedding(),
    )
    assert captured["query_emb_passed"] is True
    assert captured["encode_calls"] == 1  # query embedding computed once total


# ---------- fallback when no router wired ----------


def test_resolve_without_router_returns_default_explicit():
    from core.kb_resolver import resolve_kb

    decision = resolve_kb(
        query="q",
        requested_kb="auto",
        session_id="s1",
        kb_router=None,
        chitchat_gate=None,
        session_kb_store=None,
        embedding=None,
    )
    assert decision.mode == "explicit"
    assert decision.kb_name == "default"
