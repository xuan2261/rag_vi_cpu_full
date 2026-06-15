from pathlib import Path

from core.rag_eval import (
    filter_cases,
    run_retrieval_eval,
    sanitize_error,
    score_case,
    summarize_results,
    write_reports,
)
from scripts import run_rag_accuracy_eval
from scripts.run_rag_accuracy_eval import answer_case, main


def test_score_case_fails_when_expected_article_missing():
    case = {
        "id": "retake_conditions",
        "kb": "daotao",
        "answerable": True,
        "expected_sources": ["QuyCheDaoTaoDaiHoc_HVHQ.docx"],
        "expected_articles": ["Điều 9"],
        "must_contain": ["thi lại"],
        "must_not_contain": ["học bù"],
        "allowed_citations": ["Điều 9"],
    }
    items = [
        {
            "text": "Nội dung về học bù.",
            "meta": {
                "source": "data/daotao/QuyCheDaoTaoDaiHoc_HVHQ.docx",
                "article": "Điều 7. Học bù, học lại",
            },
        }
    ]

    metrics = score_case(case, items)

    assert metrics["top1_source_hit"] is True
    assert metrics["article_hit"] is False
    assert metrics["citation_valid"] is False
    assert metrics["must_contain_pass"] is False
    assert metrics["must_not_contain_pass"] is False


def test_score_case_passes_negative_when_no_retrieval_hits():
    case = {
        "id": "off_topic_weather",
        "kb": "daotao",
        "answerable": False,
        "expected_sources": [],
        "expected_articles": [],
        "must_contain": ["Không tìm thấy"],
        "must_not_contain": ["thi lại"],
        "allowed_citations": [],
    }

    metrics = score_case(case, [], answer="Không tìm thấy thông tin này.")

    assert metrics["not_found_pass"] is True
    assert metrics["citation_valid"] is True
    assert metrics["must_contain_pass"] is True


def test_filter_cases_by_tag_kb_and_id():
    catalog = [
        {"id": "a", "kb": "daotao", "tags": ["legal"]},
        {"id": "b", "kb": "chucdanh", "tags": ["role-rank"]},
    ]

    selected = filter_cases(catalog, tags=["legal"], case_ids=["a"], kb="daotao")

    assert selected == [catalog[0]]


def test_run_retrieval_eval_records_errors_without_stopping():
    case = {"id": "bad", "kb": "daotao", "answerable": True}

    results = run_retrieval_eval([case], retrieve=lambda _case: (_ for _ in ()).throw(RuntimeError("boom")))

    assert results[0]["error"] == "RuntimeError: boom"
    assert summarize_results(results)["errors"] == 1


def test_summarize_results_splits_answerable_and_negative_cases():
    answerable = {
        "case": {"id": "answerable", "kb": "daotao", "answerable": True},
        "metrics": {
            "answerable": True,
            "top1_source_hit": True,
            "top3_source_hit": True,
            "article_hit": True,
            "citation_valid": True,
            "must_contain_pass": True,
            "must_not_contain_pass": True,
            "not_found_pass": True,
            "retrieval_retry_count": 0,
            "query_expansion_count": 0,
            "validator_action": "keep",
        },
        "error": "",
    }
    negative = {
        "case": {"id": "negative", "kb": "daotao", "answerable": False},
        "metrics": {
            "answerable": False,
            "top1_source_hit": False,
            "top3_source_hit": False,
            "article_hit": False,
            "citation_valid": True,
            "must_contain_pass": True,
            "must_not_contain_pass": True,
            "not_found_pass": True,
            "retrieval_retry_count": 1,
            "query_expansion_count": 1,
            "validator_action": "fallback",
            "echo_response": True,
        },
        "error": "",
    }

    summary = summarize_results([answerable, negative])

    assert summary["answerable_cases"] == 1
    assert summary["negative_cases"] == 1
    assert summary["top3_source_hit"] == 1.0
    assert summary["article_hit"] == 1.0
    assert summary["not_found_pass"] == 1.0
    assert summary["retrieval_retry_count"] == 1
    assert summary["query_expansion_count"] == 1
    assert summary["validator_retry_count"] == 1
    assert summary["validator_fallback_count"] == 1
    assert summary["validator_fallback_rate"] == 0.5
    assert summary["echo_response_count"] == 1
    assert summary["echo_response_rate"] == 0.5


def test_score_case_marks_echo_response():
    case = {
        "id": "echo",
        "question": "Điều kiện thi lại?",
        "kb": "daotao",
        "answerable": True,
    }

    metrics = score_case(case, [], answer="Điều kiện thi lại?")

    assert metrics["echo_response"] is True


def test_sanitize_error_removes_absolute_paths():
    error = RuntimeError(r"failed reading C:\Users\name\secret\file.pkl")

    assert sanitize_error(error) == "RuntimeError: failed reading <path>"


def test_cli_dry_run_validates_catalog_and_writes_no_report(tmp_path, capsys):
    output_dir = tmp_path / "reports"

    exit_code = main([
        "--dry-run",
        "--case-id",
        "retake_conditions",
        "--output-dir",
        str(output_dir),
    ])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Selected 1 case(s). No report written." in captured.out
    assert not output_dir.exists()


def test_report_writer_is_not_triggered_by_dry_run(tmp_path):
    output_dir = tmp_path / "reports"

    main(["--dry-run", "--tag", "legal", "--output-dir", str(output_dir)])

    assert list(Path(tmp_path).glob("**/*")) == []


def test_answer_case_posts_to_ask_endpoint(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return (
                b'{"answer":"Khong tim thay","citations":[{"source":"doc.docx",'
                b'"article":"Dieu 9","title":"Doc"}]}'
            )

    captured = {}

    def fake_urlopen(req, timeout):
        captured["url"] = req.full_url
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(run_rag_accuracy_eval.request, "urlopen", fake_urlopen)

    items = answer_case(
        {"question": "Điều kiện thi lại?", "kb": "daotao"},
        "http://127.0.0.1:8000/",
        30,
    )

    assert captured == {"url": "http://127.0.0.1:8000/ask", "timeout": 30}
    assert items[0]["text"] == "Khong tim thay"
    assert items[0]["meta"]["source"] == "doc.docx"


def test_answer_case_output_scores_like_ask_contract(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return (
                '{"answer":"Câu trả lời có Điều 9 và thi lại.",'
                '"citations":[{"source":"data/daotao/QuyCheDaoTaoDaiHoc_HVHQ.docx",'
                '"article":"Điều 9. Thi kết thúc học phần","title":"Quy chế"}]}'
            ).encode("utf-8")

    monkeypatch.setattr(run_rag_accuracy_eval.request, "urlopen", lambda *_args, **_kwargs: FakeResponse())
    case = {
        "id": "retake",
        "question": "Điều kiện thi lại?",
        "kb": "daotao",
        "answerable": True,
        "expected_sources": ["QuyCheDaoTaoDaiHoc_HVHQ.docx"],
        "expected_articles": ["Điều 9"],
        "must_contain": ["thi lại"],
        "must_not_contain": ["học bù"],
        "allowed_citations": ["Điều 9"],
    }

    items = answer_case(case, "http://127.0.0.1:8000", 30)
    metrics = score_case(case, items)

    assert metrics["top1_source_hit"] is True
    assert metrics["article_hit"] is True
    assert metrics["must_contain_pass"] is True


def test_answer_case_records_retrieval_retry_metadata(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return (
                '{"answer":"Không tìm thấy",'
                '"retrieval_retry":{"attempted":true,"reason":"low_score"},'
                '"query_expansion":{"used":true,"variant_count":2},'
                '"validation":{"final_action":"fallback"},'
                '"citations":[]}'
            ).encode("utf-8")

    monkeypatch.setattr(run_rag_accuracy_eval.request, "urlopen", lambda *_args, **_kwargs: FakeResponse())

    items = answer_case({"question": "x", "kb": "daotao"}, "http://127.0.0.1:8000", 30)
    metrics = score_case({"id": "x", "kb": "daotao", "answerable": False}, items)

    assert items[0]["meta"]["_retrieval_retry"]["attempted"] is True
    assert items[0]["meta"]["_query_expansion"]["used"] is True
    assert metrics["retrieval_retry_count"] == 1
    assert metrics["query_expansion_count"] == 1
    assert metrics["validator_action"] == "fallback"


def test_answer_case_retries_http_503(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"answer":"OK","citations":[]}'

    calls = {"count": 0}

    def fake_urlopen(_req, timeout):
        calls["count"] += 1
        if calls["count"] == 1:
            raise run_rag_accuracy_eval.error.HTTPError(
                url="http://127.0.0.1:8000/ask",
                code=503,
                msg="busy",
                hdrs=None,
                fp=None,
            )
        return FakeResponse()

    monkeypatch.setattr(run_rag_accuracy_eval.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(run_rag_accuracy_eval.time, "sleep", lambda _seconds: None)

    items = answer_case({"question": "x", "kb": "daotao"}, "http://127.0.0.1:8000", 30, 1)

    assert calls["count"] == 2
    assert items[0]["text"] == "OK"


def test_write_reports_persists_summary_and_markdown(tmp_path):
    result = {
        "case": {"id": "case_a", "kb": "daotao", "answerable": True},
        "metrics": {
            "answerable": True,
            "top1_source_hit": True,
            "top3_source_hit": True,
            "article_hit": True,
            "citation_valid": True,
            "must_contain_pass": True,
            "must_not_contain_pass": True,
            "not_found_pass": True,
            "latency_seconds": 0.01,
        },
        "error": "",
    }

    json_path, md_path = write_reports([result], tmp_path, "260531-test")

    assert json_path.exists()
    assert md_path.exists()
    assert "answerable_cases" in json_path.read_text(encoding="utf-8")
    assert "case_a" in md_path.read_text(encoding="utf-8")
