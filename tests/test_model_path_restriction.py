"""Cycle 13 — Model path restriction (Phase 01).

Closes:
  H7-sec / M7-sec — `/models/change` and `/embedding/models/validate` accept
                      arbitrary `model_path` strings and pass them straight
                      to `load_llm` / `load_emb`. Combined with a write
                      primitive (`/upload` arbitrary write) this is a clean
                      RCE chain. Restrict to files under the configured
                      LLM_MODELS_DIR / EMBEDDING_MODELS_DIR.
"""
from __future__ import annotations

import pytest


TRAVERSAL_PATHS = [
    "../../../etc/passwd",
    "/etc/shadow",
    "C:\\Windows\\System32\\cmd.exe",
    "..\\..\\evil.gguf",
    "../../data/evil.gguf",
    "data/../../models/evil.gguf",
]


@pytest.mark.parametrize("bad_path", TRAVERSAL_PATHS)
def test_models_change_rejects_traversal(auth_client_with_routers, bad_path):
    r = auth_client_with_routers.post(
        "/models/change",
        json={"model_type": "llm", "model_path": bad_path},
    )
    # Either 400 (validator rejected) or 422 (Pydantic). MUST NOT be 200.
    assert r.status_code in (400, 422), (
        f"/models/change accepted traversal path {bad_path!r}: {r.status_code} {r.text}"
    )


@pytest.mark.parametrize("bad_path", TRAVERSAL_PATHS)
def test_models_change_rejects_traversal_for_embedding(auth_client_with_routers, bad_path):
    r = auth_client_with_routers.post(
        "/models/change",
        json={"model_type": "embedding", "model_path": bad_path},
    )
    assert r.status_code in (400, 422)


@pytest.mark.parametrize("bad_path", TRAVERSAL_PATHS)
def test_embedding_validate_rejects_traversal(auth_client_with_routers, bad_path):
    r = auth_client_with_routers.post(
        "/embedding/models/validate",
        json={"path": bad_path},
    )
    # Endpoint accepts model_path/path/model in the body — try a few shapes.
    if r.status_code == 422:
        # Try alternate payload shape (some endpoints use query params)
        r = auth_client_with_routers.post(
            f"/embedding/models/validate?model_path={bad_path}",
        )
    assert r.status_code in (400, 422), (
        f"/embedding/models/validate accepted traversal path {bad_path!r}: "
        f"{r.status_code} {r.text}"
    )


def test_models_change_accepts_path_inside_models_dir(auth_client_with_routers, monkeypatch):
    """A path safely under LLM_MODELS_DIR passes validation (loader may still fail)."""
    from routes import models as models_route

    # Build a fake LLM_MODELS_DIR with a placeholder gguf file
    from pathlib import Path
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        llm_dir = Path(tmp) / "llm"
        llm_dir.mkdir()
        fake = llm_dir / "fake-model.gguf"
        fake.write_bytes(b"GGUF-fake")

        monkeypatch.setattr(models_route, "LLM_MODELS_DIR", llm_dir)

        r = auth_client_with_routers.post(
            "/models/change",
            json={"model_type": "llm", "model_path": str(fake)},
        )
        # Validation passes — actual loader may 500 but NOT 400/422.
        assert r.status_code != 400, (
            f"valid in-dir path was rejected as 400: {r.text}"
        )
        assert r.status_code != 422
