from __future__ import annotations

import sys
from unittest.mock import MagicMock

# Mock faiss trước khi import bất kỳ cái gì khác
sys.modules['faiss'] = MagicMock()

import pytest
from pathlib import Path
import tempfile
from routes import models as models_route

TRAVERSAL_PATHS = [
    "../../../etc/passwd",
    "/etc/shadow",
    "C:\\Windows\\System32\\cmd.exe",
    "..\\..\\evil.bin",
    "../../data/evil.bin",
    "data/../../models/evil.bin",
]

@pytest.mark.parametrize("bad_path", TRAVERSAL_PATHS)
def test_models_change_rejects_traversal_for_reranker(auth_client_with_routers, bad_path):
    r = auth_client_with_routers.post(
        "/models/change",
        json={"model_type": "reranker", "model_path": bad_path},
    )
    assert r.status_code in (400, 422)

def test_models_change_accepts_path_inside_reranker_dir(auth_client_with_routers, monkeypatch):
    """Một đường dẫn an toàn dưới RERANKER_MODELS_DIR sẽ vượt qua validation."""
    with tempfile.TemporaryDirectory() as tmp:
        reranker_dir = Path(tmp) / "reranker"
        reranker_dir.mkdir()
        fake = reranker_dir / "fake-model.bin"
        fake.write_bytes(b"Reranker-fake")

        monkeypatch.setattr(models_route, "RERANKER_MODELS_DIR", reranker_dir)
        
        # Mock load_reranker trong state hoặc module_initializer để tránh load model thực tế
        mock_load = MagicMock()
        monkeypatch.setattr("core.model_initializer.load_reranker", mock_load)

        r = auth_client_with_routers.post(
            "/models/change",
            json={"model_type": "reranker", "model_path": str(fake)},
        )
        assert r.status_code == 200
        assert r.json()["ok"] is True
        assert r.json()["path"] == str(Path(fake).resolve())
        mock_load.assert_called_once_with(str(Path(fake).resolve()), raise_on_error=True)
