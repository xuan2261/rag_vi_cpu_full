"""Phase 09 — LOW-severity hardening batch.

Covers:
- KB delete success message must NOT reflect the raw ``file_path`` (info reflection).
- chitchat ``early_response`` on the auto-routing path must pass through
  ``sanitize_answer`` (parity with the streaming + sync answer paths).

NOT covered (explicitly cut / out of scope):
- sync /ask concurrency-cap semaphore (cut, red-team F4 — threadpool is the cap).
- gating /ask/sessions/stats (sanctioned public allowlist entry — left untouched).
"""
from __future__ import annotations

import os


def _auth():
    return {"Authorization": "Bearer " + os.environ["HVHQ_ADMIN_TOKEN"]}


class TestKBMessageNoPathReflection:
    def test_kb_message_does_not_reflect_file_path(self, client_with_routers, tmp_path):
        # client_with_routers wires DATA_DIR = tmp_path/"data" for the "default" KB.
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        doc = data_dir / "reflectme.txt"
        doc.write_text("content", encoding="utf-8")

        r = client_with_routers.request(
            "DELETE",
            "/kbs/default/documents",
            params={"file_path": str(doc)},
            headers=_auth(),
        )
        assert r.status_code == 200, r.text
        # The success message must not echo the caller-supplied path back.
        assert str(doc) not in r.text
        assert "reflectme.txt" not in r.text


class TestChitchatSanitized:
    def test_chitchat_early_response_is_sanitized(self, monkeypatch):
        import routes.ask_routing as ar
        from core.kb_resolver import ResolverDecision

        vector = '<img src=x onerror=alert(1)>hi there'

        def fake_resolve_kb(**kwargs):
            return ResolverDecision(
                mode="chitchat", kb_name=None, chitchat_response=vector
            )

        # maybe_resolve_auto_kb does `from core.kb_resolver import resolve_kb`.
        monkeypatch.setattr("core.kb_resolver.resolve_kb", fake_resolve_kb)

        class FakeState:
            kb_router = None
            chitchat_gate = None
            session_kb_store = None

            def get_emb(self):
                return None

        class FakeReq:
            kb = "auto"
            question = "hi"
            session_id = None

        outcome = ar.maybe_resolve_auto_kb(FakeReq(), FakeState())
        assert outcome.early_response is not None
        answer = outcome.early_response["answer"]
        assert "onerror" not in answer
        # Sanitized output should still preserve the benign text.
        assert "hi there" in answer
