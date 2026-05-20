"""Phase 2 - KB auto-routing sample generator tests.

Plan: plans/260519-2145-kb-auto-routing/phase-02-sample-generator.md
"""
from __future__ import annotations

import subprocess
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient


def _docs(n: int):
    return [
        {
            "path": f"doc-{i}.txt",
            "text": ("Nội dung quy chế đào tạo và quản lý học viên. " * (i + 1)).strip(),
        }
        for i in range(n)
    ]


def test_sample_chunks_returns_k_chunks():
    from core.kb_sample_generator import sample_representative_chunks

    chunks = sample_representative_chunks(_docs(12), k=5)
    assert len(chunks) == 5
    assert all("text" in chunk for chunk in chunks)


def test_sample_chunks_handles_short_kb():
    from core.kb_sample_generator import sample_representative_chunks

    chunks = sample_representative_chunks(_docs(3), k=10)
    assert len(chunks) == 3


def test_sample_chunks_deterministic_with_seed():
    from core.kb_sample_generator import sample_representative_chunks

    first = sample_representative_chunks(_docs(20), k=6, seed=7)
    second = sample_representative_chunks(_docs(20), k=6, seed=7)
    assert [c["path"] for c in first] == [c["path"] for c in second]


def test_build_sample_generation_prompt_includes_chunks():
    from core.kb_sample_generator import build_sample_generation_prompt

    prompt = build_sample_generation_prompt(_docs(2), "Quy chế đào tạo", n=15)
    assert "Quy chế đào tạo" in prompt
    assert "Nội dung quy chế đào tạo" in prompt


def test_build_sample_generation_prompt_requests_vietnamese():
    from core.kb_sample_generator import build_sample_generation_prompt

    prompt = build_sample_generation_prompt(_docs(1), "KB", n=15)
    assert "tiếng Việt" in prompt


def test_build_sample_generation_prompt_requests_n_diverse_queries():
    from core.kb_sample_generator import build_sample_generation_prompt

    prompt = build_sample_generation_prompt(_docs(1), "KB", n=15)
    assert "15" in prompt
    assert "đa dạng" in prompt


def test_parse_llm_output_extracts_numbered_list():
    from core.kb_sample_generator import parse_llm_output

    text = "\n".join(f"{i}. Câu hỏi mẫu số {i}?" for i in range(1, 16))
    queries = parse_llm_output(text, limit=15)
    assert len(queries) == 15
    assert queries[0] == "Câu hỏi mẫu số 1?"


def test_parse_llm_output_dedupes_similar_queries():
    from core.kb_sample_generator import parse_llm_output

    text = """
    1. Quy chế thi tốt nghiệp là gì?
    2. Quy chế thi tốt nghiệp là gì?
    3. quy chế thi tốt nghiệp là gì
    4. Điều kiện xét tốt nghiệp ra sao?
    """
    queries = parse_llm_output(text)
    assert queries == [
        "Quy chế thi tốt nghiệp là gì?",
        "Điều kiện xét tốt nghiệp ra sao?",
    ]


def test_parse_llm_output_handles_malformed():
    from core.kb_sample_generator import parse_llm_output

    assert parse_llm_output("", limit=15) == []
    assert parse_llm_output("Không có danh sách rõ ràng", limit=15) == [
        "Không có danh sách rõ ràng"
    ]


def test_generate_samples_end_to_end_with_mock_llm():
    from core.kb_sample_generator import generate_sample_queries

    class MockLLM:
        def create_chat_completion(self, **_kwargs):
            content = "\n".join(f"{i}. Câu hỏi kiểm thử số {i}?" for i in range(1, 16))
            return {"choices": [{"message": {"content": content}}]}

    result = generate_sample_queries(
        kb_name="kb_test",
        kb_display_name="KB Test",
        docs=_docs(8),
        llm=MockLLM(),
        existing_samples=["Câu hỏi kiểm thử số 1?"],
    )
    assert result["kb"] == "kb_test"
    assert len(result["candidates"]) == 15
    assert result["candidates"][0] == "Câu hỏi kiểm thử số 1?"


def test_post_generate_samples_requires_admin(monkeypatch, tmp_path):
    from routes.knowledge_base import init_kb_dependencies, router
    from routes.state import init_app_state
    from core.kb_manager import KBManager

    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", "x" * 48)
    app = FastAPI()
    app.include_router(router)
    mgr = KBManager(tmp_path, tmp_path / "data", tmp_path / "index")
    mgr.create_kb("kb_test", "KB Test", "desc")
    init_app_state(kb_manager=mgr, llm_loader=lambda _path=None: lambda prompt: "1. A?")
    init_kb_dependencies(tmp_path / "data", lambda: ["kb_test"], lambda _kb: _docs(2), lambda _kb: 0)

    response = TestClient(app, raise_server_exceptions=False).post(
        "/kbs/kb_test/generate-samples"
    )
    assert response.status_code == 401


def test_post_generate_samples_returns_candidates_with_mock_llm(monkeypatch, tmp_path, admin_token):
    from routes.knowledge_base import init_kb_dependencies, router
    from routes.state import init_app_state
    from core.kb_manager import KBManager

    class MockLLM:
        def create_chat_completion(self, **_kwargs):
            content = "\n".join(f"{i}. Câu hỏi endpoint số {i}?" for i in range(1, 16))
            return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    app = FastAPI()
    app.include_router(router)
    mgr = KBManager(tmp_path, tmp_path / "data", tmp_path / "index")
    mgr.create_kb("kb_test", "KB Test", "desc")
    init_app_state(kb_manager=mgr, llm_loader=lambda _path=None: MockLLM())
    init_kb_dependencies(tmp_path / "data", lambda: ["kb_test"], lambda _kb: _docs(4), lambda _kb: 0)

    response = TestClient(app, raise_server_exceptions=False).post(
        "/kbs/kb_test/generate-samples",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["kb"] == "kb_test"
    assert len(data["candidates"]) == 15


def test_post_sample_queries_validates_min_count(auth_client_with_routers):
    response = auth_client_with_routers.post(
        "/kbs/missing/sample-queries",
        json={"sample_queries": []},
    )
    assert response.status_code == 400


def test_post_sample_queries_triggers_go_live_when_threshold_met(monkeypatch, tmp_path, admin_token):
    from routes.knowledge_base import init_kb_dependencies, router
    from routes.state import init_app_state
    from core.kb_manager import KBManager

    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    app = FastAPI()
    app.include_router(router)
    mgr = KBManager(tmp_path, tmp_path / "data", tmp_path / "index")
    mgr.create_kb("kb_test", "KB Test", "desc")
    init_app_state(kb_manager=mgr)
    init_kb_dependencies(tmp_path / "data", lambda: ["kb_test"], lambda _kb: _docs(2), lambda _kb: 0)

    client = TestClient(app, raise_server_exceptions=False)
    response = client.post(
        "/kbs/kb_test/sample-queries",
        json={"sample_queries": [f"Câu hỏi {i}?" for i in range(8)]},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert response.json()["go_live"] is True
    assert mgr.get_descriptor("kb_test")["go_live"] is True


def test_post_sample_queries_can_disable_existing_go_live(monkeypatch, tmp_path, admin_token):
    from routes.knowledge_base import init_kb_dependencies, router
    from routes.state import init_app_state
    from core.kb_manager import KBManager

    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    app = FastAPI()
    app.include_router(router)
    mgr = KBManager(tmp_path, tmp_path / "data", tmp_path / "index")
    mgr.create_kb("kb_test", "KB Test", "desc")
    assert mgr.set_sample_queries_and_go_live("kb_test", [f"Câu hỏi {i}?" for i in range(8)], True)
    init_app_state(kb_manager=mgr)
    init_kb_dependencies(tmp_path / "data", lambda: ["kb_test"], lambda _kb: _docs(2), lambda _kb: 0)

    response = TestClient(app, raise_server_exceptions=False).post(
        "/kbs/kb_test/sample-queries",
        json={"sample_queries": ["Chỉ còn một câu hỏi?"]},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert response.json()["go_live"] is False
    descriptor = mgr.get_descriptor("kb_test")
    assert descriptor["sample_queries"] == ["Chỉ còn một câu hỏi?"]
    assert descriptor["go_live"] is False


def test_post_sample_queries_rejects_large_payload(monkeypatch, tmp_path, admin_token):
    from routes.knowledge_base import init_kb_dependencies, router
    from routes.state import init_app_state
    from core.kb_manager import KBManager

    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    app = FastAPI()
    app.include_router(router)
    mgr = KBManager(tmp_path, tmp_path / "data", tmp_path / "index")
    mgr.create_kb("kb_test", "KB Test", "desc")
    init_app_state(kb_manager=mgr)
    init_kb_dependencies(tmp_path / "data", lambda: ["kb_test"], lambda _kb: _docs(2), lambda _kb: 0)

    response = TestClient(app, raise_server_exceptions=False).post(
        "/kbs/kb_test/sample-queries",
        json={"sample_queries": [f"Câu hỏi {i}?" for i in range(51)]},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 422


def test_generate_kb_samples_script_help_runs_from_repo_root():
    result = subprocess.run(
        [sys.executable, "scripts/generate-kb-samples.py", "--help"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0
    assert "--kb" in result.stdout
