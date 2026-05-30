"""Phase 01 (C1) — public read endpoints + /models path redaction contract.

Locks the PUBLIC + REDACT decision:
  * GET /kbs and GET /models are reachable WITHOUT an Authorization header.
  * GET /models body carries NO absolute filesystem path and none of the
    path-bearing keys (current_llm/current_embedding/*_models_dir/per-model path).
  * Every sensitive GET + every mutation stays admin-gated (401/503 unauth).

The redaction markers mirror tests/test_info_disclosure_endpoints.py so a
future PR cannot re-introduce a path leak on the public /models read.
"""
from __future__ import annotations

import json

import pytest


# Same sensitive markers the info-disclosure suite uses.
SENSITIVE_MARKERS = ("/home/", "C:\\", ".gguf")

# Keys that, if present in the /models body, mean a path leaked through.
FORBIDDEN_MODEL_KEYS = (
    "current_llm",
    "current_embedding",
    "llm_models_dir",
    "embedding_models_dir",
)


class TestPublicReads:
    def test_public_can_list_kbs_without_token(self, client_with_routers):
        r = client_with_routers.get("/kbs")
        assert r.status_code == 200, (
            f"GET /kbs must be public (got {r.status_code})"
        )

    def test_public_can_list_models_without_token(self, client_with_routers):
        r = client_with_routers.get("/models")
        assert r.status_code == 200, (
            f"GET /models must be public (got {r.status_code})"
        )


class TestModelsRedaction:
    def test_models_response_has_no_absolute_path(self, client_with_routers):
        r = client_with_routers.get("/models")
        assert r.status_code == 200
        body = r.text
        for marker in SENSITIVE_MARKERS:
            assert marker not in body, (
                f"GET /models leaks sensitive marker {marker!r}: {body!r}"
            )
        data = r.json()
        # No top-level path-bearing keys.
        for key in FORBIDDEN_MODEL_KEYS:
            assert key not in data, (
                f"GET /models still exposes path-bearing key {key!r}"
            )
        # No per-model `path` key.
        for model in data.get("llm_models", []) + data.get("embedding_models", []):
            assert "path" not in model, (
                f"per-model entry still exposes a path: {model!r}"
            )

    def test_models_keeps_safe_fields(self, client_with_routers):
        """Redaction must NOT strip the fields the UI needs."""
        r = client_with_routers.get("/models")
        assert r.status_code == 200
        data = r.json()
        assert "llm_models" in data
        assert "embedding_models" in data


class TestSensitiveGetsStillGated:
    def test_kb_documents_endpoint_requires_admin(self, client_with_routers):
        r = client_with_routers.get("/kbs/default/documents")
        assert r.status_code in (401, 503), (
            f"GET /kbs/{{kb}}/documents must stay admin-gated (got {r.status_code})"
        )

    def test_kb_info_endpoint_requires_admin(self, client_with_routers):
        r = client_with_routers.get("/kbs/default")
        assert r.status_code in (401, 503), (
            f"GET /kbs/{{kb}} must stay admin-gated (got {r.status_code})"
        )

    def test_kb_documents_analyze_requires_admin(self, client_with_routers):
        r = client_with_routers.get("/kbs/default/documents/analyze")
        assert r.status_code in (401, 503)

    def test_kb_descriptor_status_requires_admin(self, client_with_routers):
        r = client_with_routers.get("/kbs/descriptor-status")
        assert r.status_code in (401, 503)

    def test_kb_statistics_requires_admin(self, client_with_routers):
        r = client_with_routers.get("/kbs/statistics")
        assert r.status_code in (401, 503)


class TestMutationsStillGated:
    def test_kb_mutation_requires_admin(self, client_with_routers):
        r = client_with_routers.post("/kbs", json={"name": "x"})
        assert r.status_code in (401, 503), (
            f"POST /kbs must stay admin-gated (got {r.status_code})"
        )

    def test_model_mutation_requires_admin(self, client_with_routers):
        r = client_with_routers.post(
            "/models/change", json={"model_type": "llm", "model_path": "x"}
        )
        assert r.status_code in (401, 503), (
            f"POST /models/change must stay admin-gated (got {r.status_code})"
        )

    def test_build_index_requires_admin(self, client_with_routers):
        r = client_with_routers.post("/build-index", json={"kb_name": "default"})
        assert r.status_code in (401, 503)
