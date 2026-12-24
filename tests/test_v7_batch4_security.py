"""Focused verification tests for Batch 4 security & runtime hardening fixes."""
from __future__ import annotations

import json
import pickle
import sqlite3
import struct
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _import_index_and_run(monkeypatch):
    if "faiss" not in sys.modules:
        monkeypatch.setitem(sys.modules, "faiss", MagicMock())
    import index_and_run as app_mod

    return app_mod


class TestLegacyBm25PickleGate:
    def _write_fake_index(self, tmp_path: Path):
        fi = tmp_path / "regulations_testkb.faiss"
        mj = tmp_path / "meta_testkb.json"
        bm = tmp_path / "bm25_testkb.pkl"
        fi.write_bytes(b"FAKE_FAISS")
        mj.write_text(json.dumps({"chunks": [{"text": "Dieu 1", "meta": {"source": "a.txt"}}]}), encoding="utf-8")
        with open(bm, "wb") as f:
            pickle.dump({"bm25": "LEGACY_SENTINEL"}, f)
        return fi, mj, bm

    def test_pickle_load_refused_by_default_and_allowed_with_flag(self, tmp_path, monkeypatch):
        app_mod = _import_index_and_run(monkeypatch)

        fi, mj, bm = self._write_fake_index(tmp_path)
        monkeypatch.setattr(app_mod.faiss, "read_index", lambda path: "FAKE_INDEX")
        monkeypatch.setattr(app_mod, "kb_paths", lambda kb: (fi, mj, bm))
        monkeypatch.setattr(app_mod, "is_bm25s_available", lambda: False)
        monkeypatch.setattr(app_mod, "BM25Okapi", object)

        monkeypatch.delenv("ALLOW_LEGACY_BM25_PICKLE", raising=False)
        app_mod.clear_index_cache("testkb")
        _, _, bm25_default = app_mod.load_index("testkb")
        assert bm25_default is None

        monkeypatch.setenv("ALLOW_LEGACY_BM25_PICKLE", "0")
        app_mod.clear_index_cache("testkb")
        _, _, bm25_zero = app_mod.load_index("testkb")
        assert bm25_zero is None

        monkeypatch.setenv("ALLOW_LEGACY_BM25_PICKLE", "1")
        app_mod.clear_index_cache("testkb")
        _, _, bm25_allowed = app_mod.load_index("testkb")
        assert bm25_allowed == "LEGACY_SENTINEL"
        app_mod.clear_index_cache("testkb")


class TestPreloadLlamaServerAndReranker:
    def test_preload_llama_server_calls_load_llm_and_reranker(self, monkeypatch):
        app_mod = _import_index_and_run(monkeypatch)

        calls = {"llm": 0, "health": 0, "reranker": 0}

        class FakeLLMClient:
            def health_check(self):
                calls["health"] += 1
                return True

        class FakeEmb:
            def encode(self, texts, normalize_embeddings=True):
                return [[0.1, 0.2]]

        fake_cfg = SimpleNamespace(LLM_BACKEND="llama_server", LLAMA_SERVER_URL="http://127.0.0.1:8081")
        monkeypatch.setattr(app_mod, "_cfg", fake_cfg)
        monkeypatch.setattr(app_mod, "_current_llm_path", "http://127.0.0.1:8081")
        monkeypatch.setattr(app_mod, "load_emb", lambda: FakeEmb())
        monkeypatch.setattr(app_mod, "load_llm", lambda: (calls.__setitem__("llm", calls["llm"] + 1) or FakeLLMClient()))
        monkeypatch.setattr(app_mod, "load_reranker", lambda: (calls.__setitem__("reranker", calls["reranker"] + 1) or object()))
        monkeypatch.setenv("PRELOAD_RERANKER", "1")

        app_mod.preload_models()
        assert calls["llm"] == 1
        assert calls["health"] == 1
        assert calls["reranker"] == 1

    def test_preload_missing_local_gguf_still_preloads_reranker(self, monkeypatch, tmp_path):
        app_mod = _import_index_and_run(monkeypatch)

        calls = {"llm": 0, "reranker": 0}

        class FakeEmb:
            def encode(self, texts, normalize_embeddings=True):
                return [[0.1, 0.2]]

        missing_gguf = str(tmp_path / "does-not-exist.gguf")
        fake_cfg = SimpleNamespace(LLM_BACKEND="auto", LLAMA_SERVER_URL="")
        monkeypatch.setattr(app_mod, "_cfg", fake_cfg)
        monkeypatch.setattr(app_mod, "_current_llm_path", missing_gguf)
        monkeypatch.setattr(app_mod, "load_emb", lambda: FakeEmb())
        monkeypatch.setattr(app_mod, "load_llm", lambda: calls.__setitem__("llm", calls["llm"] + 1))
        monkeypatch.setattr(app_mod, "load_reranker", lambda: (calls.__setitem__("reranker", calls["reranker"] + 1) or object()))
        monkeypatch.setenv("PRELOAD_RERANKER", "1")

        app_mod.preload_models()
        assert calls["llm"] == 0
        assert calls["reranker"] == 1


class TestStreamingSanitizer:
    def test_preserves_comparisons_and_data_prefix(self):
        from routes.ask_streaming_handler import _StreamingSanitizer

        san = _StreamingSanitizer()
        out = san.feed("x < 5 và Điểm < 4,0; data: value") + san.flush()
        assert out == "x < 5 và Điểm < 4,0; data: value"

    def test_strips_cross_chunk_split_script_tag(self):
        from routes.ask_streaming_handler import _StreamingSanitizer

        san = _StreamingSanitizer()
        pieces = ["Hello ", "<scr", "ipt>alert(1)</scr", "ipt>", " world"]
        out = "".join(san.feed(p) for p in pieces) + san.flush()
        assert "script" not in out.lower()
        assert "alert(1)" not in out
        assert out == "Hello  world"

    def test_strips_cross_chunk_style_and_preserves_trailing_lt(self):
        from routes.ask_streaming_handler import _StreamingSanitizer

        san = _StreamingSanitizer()
        out = san.feed("a <") + san.feed(" 5 ") + san.feed("<STY") + san.feed("LE>body{}</STYLE>ok") + san.flush()
        assert out == "a < 5 ok"


class TestZipBombValidation:
    def test_rejects_too_many_entries(self, tmp_path):
        from core.upload_safety import MAX_ZIP_ENTRIES, _validate_zip_structure

        zpath = tmp_path / "many.docx"
        with zipfile.ZipFile(zpath, "w") as zf:
            for i in range(MAX_ZIP_ENTRIES + 1):
                zf.writestr(f"e{i}.xml", b"x")
        with pytest.raises(ValueError, match="entry count"):
            _validate_zip_structure(zpath)

    def test_rejects_zero_compress_size_with_nonzero_file_size(self, tmp_path):
        from core.upload_safety import _validate_zip_structure

        zpath = tmp_path / "zero_comp.docx"
        with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_STORED) as zf:
            zf.writestr("a.xml", b"hello")

        raw = bytearray(zpath.read_bytes())
        cd_idx = raw.index(b"PK\x01\x02")
        # Central directory compressed size is at offset +20 (uint32 LE)
        struct.pack_into("<I", raw, cd_idx + 20, 0)
        zpath.write_bytes(raw)

        with pytest.raises(ValueError, match="compressed size"):
            _validate_zip_structure(zpath)

    def test_rejects_spoofed_header_oversized_real_decompression(self, tmp_path, monkeypatch):
        import io
        import core.upload_safety as us

        monkeypatch.setattr(us, "MAX_ENTRY_SIZE", 32 * 1024)
        monkeypatch.setattr(us, "MAX_TOTAL_SIZE", 48 * 1024)

        zpath = tmp_path / "spoofed.docx"
        # Real payload compressed with ZIP_DEFLATED while central-directory file_size is spoofed to 10 bytes.
        payload = b"A" * (128 * 1024)
        with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("big.xml", payload)

        raw = bytearray(zpath.read_bytes())
        cd_idx = raw.index(b"PK\x01\x02")
        struct.pack_into("<I", raw, cd_idx + 24, 10)
        zpath.write_bytes(raw)

        # Rejected either by CRC mismatch from truncated ZipExtFile read or by real byte cap.
        with pytest.raises(ValueError, match="too large|Invalid zip structure"):
            us._validate_zip_structure(zpath)

        # Also prove the chunked byte counter itself rejects an oversized stream despite a tiny header.
        valid_zip = tmp_path / "small_hdr.docx"
        with zipfile.ZipFile(valid_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("doc.xml", b"tiny")

        orig_open = zipfile.ZipFile.open
        monkeypatch.setattr(
            zipfile.ZipFile,
            "open",
            lambda self, name, mode="r", *a, **kw: io.BytesIO(b"B" * (128 * 1024)),
        )
        try:
            with pytest.raises(ValueError, match="too large"):
                us._validate_zip_structure(valid_zip)
        finally:
            monkeypatch.setattr(zipfile.ZipFile, "open", orig_open)


class TestRateLimitAndAuthAndHeaders:
    def test_rate_limit_returns_false_on_sqlite_operational_error(self, tmp_path, monkeypatch):
        import core.rate_limit as rl

        def _locked(*args, **kwargs):
            raise sqlite3.OperationalError("database is locked")

        monkeypatch.setattr(rl, "open_telemetry_connection", _locked)
        assert rl.try_acquire_rate_limit(tmp_path / "rl.db", "k", now=1.0, window=10.0) is False

    def test_security_headers_present_on_health_live(self, monkeypatch):
        from core.app_factory import create_app, register_routers

        monkeypatch.delenv("HVHQ_ADMIN_TOKEN", raising=False)
        app = create_app(test_mode=True)
        register_routers(app, Path("/tmp"))
        client = TestClient(app)

        resp = client.get("/api/v1/health/live")
        assert resp.status_code == 200
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Referrer-Policy") == "no-referrer"

    def test_constant_time_equal_distinguishes_past_256_chars(self):
        from core.auth import constant_time_equal

        prefix = "a" * 300
        assert constant_time_equal(prefix + "X", prefix + "X") is True
        assert constant_time_equal(prefix + "X", prefix + "Y") is False


class TestKnowledgeBaseRoutingAndValidation:
    def test_kbs_statistics_routed_before_kb_name(self, monkeypatch):
        import routes.knowledge_base as kb_mod
        from core.auth import require_admin

        paths = [r.path for r in kb_mod.router.routes if getattr(r, "methods", None) and "GET" in r.methods]
        assert paths.index("/kbs/statistics") < paths.index("/kbs/{kb_name}")

        class FakeKBMgr:
            def get_statistics(self):
                return {"total_kbs": 2}

            def get_kb_info(self, name):
                raise AssertionError(f"shadowed by /kbs/{{kb_name}} for {name}")

        monkeypatch.setattr(kb_mod, "get_app_state", lambda: SimpleNamespace(kb_manager=FakeKBMgr()))
        app = FastAPI()
        app.dependency_overrides[require_admin] = lambda: None
        app.include_router(kb_mod.router)
        client = TestClient(app)

        resp = client.get("/kbs/statistics")
        assert resp.status_code == 200
        assert resp.json() == {"ok": True, "statistics": {"total_kbs": 2}}

    @pytest.mark.parametrize("bad_kb", ["BAD_UPPER", "bad.name", "a" * 65])
    def test_kb_name_validator_rejects_invalid_names(self, bad_kb):
        import routes.knowledge_base as kb_mod
        from core.auth import require_admin

        app = FastAPI()
        app.dependency_overrides[require_admin] = lambda: None
        app.include_router(kb_mod.router)
        client = TestClient(app)

        assert client.get(f"/kbs/{bad_kb}/documents").status_code == 400
        assert client.get(f"/kbs/{bad_kb}/documents/analyze").status_code == 400
        assert client.post(
            f"/kbs/{bad_kb}/upload",
            files={"file": ("ok.txt", b"hello", "text/plain")},
        ).status_code == 400


class TestDockerHardening:
    def test_dockerfile_uses_zero_torch_without_extra_index(self):
        text = Path("Dockerfile").read_text(encoding="utf-8")
        assert "requirements-zero-torch.txt" in text
        assert "--extra-index-url" not in text
        assert "build-essential" not in text
        assert "cmake" not in text
        assert "appuser" in text
        assert "HEALTHCHECK" in text

    def test_dockerignore_excludes_sensitive_and_runtime_paths(self):
        lines = {ln.strip() for ln in Path(".dockerignore").read_text(encoding="utf-8").splitlines()}
        for required in (".env.*", "*.key", "*.pem", "*.p12", "secrets.json", "credentials.json", "debug/", "models/", "index/", "data/"):
            assert required in lines

    def test_docker_compose_no_default_grafana_password(self):
        text = Path("docker-compose.yml").read_text(encoding="utf-8")
        assert "GF_SECURITY_ADMIN_PASSWORD=admin" not in text
        assert "${GF_SECURITY_ADMIN_PASSWORD:?set in .env}" in text
