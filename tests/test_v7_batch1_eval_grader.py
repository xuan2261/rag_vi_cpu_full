from __future__ import annotations

import json
import math
import re
from pathlib import Path

from core.rag_eval import (
    _citation_valid,
    _contains_all,
    _contains_any,
    _has_any_match,
    _has_source_match,
    _normalize,
    _not_found_pass,
    _term_matches,
    load_catalog,
    score_case,
    summarize_results,
)
from tests.test_rag_accuracy_golden_schema import (
    CATALOG_PATH,
    GOLDEN_DIR,
    ID_PATTERN,
    SCHEMA_PATH,
    load_json,
    validate_case,
)

EXTENDED_CATALOG_PATH = GOLDEN_DIR / "catalog_v7_extended.json"


# --- Boundary-aware matching ---


def test_term_matches_article_and_year_boundaries():
    assert _term_matches(_normalize("Điều 10. Quy định khác"), _normalize("Điều 1")) is False
    assert _term_matches(_normalize("Điều 1. Quy định chung"), _normalize("Điều 1")) is True
    assert _term_matches(_normalize("Điều 1a. Phụ lục"), _normalize("Điều 1")) is False

    assert _term_matches(_normalize("tối thiểu 16 năm công tác"), _normalize("6 năm")) is False
    assert _term_matches(_normalize("ít nhất 6 năm."), _normalize("6 năm")) is True

    assert _term_matches(_normalize("bất kỳ nội dung nào"), "") is False
    assert _term_matches(_normalize("bất kỳ nội dung nào"), "   ") is False


def test_has_any_match_and_contains_helpers_respect_boundaries():
    assert _has_any_match(["Điều 10. Ngân hàng đề"], ["Điều 1"]) is False
    assert _has_any_match(["Điều 1. Phạm vi điều chỉnh"], ["Điều 1"]) is True
    assert _has_any_match(["Điều", "1"], ["Điều 1"]) is False

    assert _contains_all("Thời gian công tác ít nhất 16 năm.", ["6 năm"]) is False
    assert _contains_all("Thời gian công tác ít nhất 6 năm.", ["6 năm"]) is True

    assert _contains_any("Xem Điều 10 để biết thêm.", ["Điều 1"]) is False
    assert _contains_any("Xem Điều 1, khoản 2.", ["Điều 1"]) is True


def test_source_match_requires_exact_basename_and_handles_windows_paths():
    expected = ["QuyCheDaoTaoDaiHoc_HVHQ.docx"]
    assert _has_source_match(["QuyCheDaoTaoDaiHoc_HVHQ.docx"], expected) is True
    assert _has_source_match(["data/daotao/QuyCheDaoTaoDaiHoc_HVHQ.docx"], expected) is True
    assert _has_source_match(
        [r"C:\Work\rag_vi_cpu_full\data\daotao\QuyCheDaoTaoDaiHoc_HVHQ.docx"],
        expected,
    ) is True
    assert _has_source_match(["other_QuyCheDaoTaoDaiHoc_HVHQ.docx"], expected) is False
    assert _has_source_match(["QuyCheDaoTaoDaiHoc_HVHQ.docx.bak"], expected) is False

    case = {
        "id": "src_win",
        "kb": "daotao",
        "answerable": True,
        "expected_sources": expected,
        "expected_articles": ["Điều 9"],
        "allowed_citations": ["Điều 9"],
    }
    items = [
        {
            "text": "Nội dung thi lại.",
            "meta": {
                "source": r"C:\Work\rag_vi_cpu_full\data\daotao\QuyCheDaoTaoDaiHoc_HVHQ.docx",
                "article": "Điều 9. Thi kết thúc học phần",
            },
        }
    ]
    metrics = score_case(case, items)
    assert metrics["top1_source_hit"] is True
    assert metrics["top3_source_hit"] is True


# --- Citation validation ---


def test_citation_valid_rejects_empty_articles_even_when_prose_mentions_article():
    case = {
        "id": "unsourced",
        "kb": "daotao",
        "answerable": True,
        "allowed_citations": ["Điều 10"],
    }
    assert _citation_valid(case, [], "Theo Điều 10 quy định rõ.") is False
    assert _citation_valid(case, ["", "   "], "Theo Điều 10 quy định rõ.") is False
    assert _citation_valid(case, ["Điều 1. Quy định chung"], "Theo Điều 10.") is False
    assert _citation_valid(case, ["Điều 10. Ngân hàng đề thi"], "") is True


def test_citation_valid_respects_boundary_and_negative_cases():
    answerable = {"answerable": True, "allowed_citations": ["Điều 1"]}
    assert _citation_valid(answerable, ["Điều 10. Khác"], "Điều 1") is False
    assert _citation_valid(answerable, ["Điều 1. Phạm vi"], "") is True

    negative = {"answerable": False, "allowed_citations": []}
    assert _citation_valid(negative, [], "Không tìm thấy thông tin.") is True

    missing_allowed = {"answerable": True, "allowed_citations": []}
    assert _citation_valid(missing_allowed, ["Điều 1. Phạm vi"], "ok") is False


# --- Refusal phrases ---


def test_not_found_pass_accepts_canonical_vietnamese_refusals():
    neg = {"answerable": False}
    assert _not_found_pass(neg, [], "Không tìm thấy thông tin liên quan.", False, False) is True
    assert _not_found_pass(neg, [], "Không có thông tin trong tài liệu hiện tại.", False, False) is True
    assert _not_found_pass(neg, [], "Không đủ căn cứ để trả lời câu hỏi này.", False, False) is True
    assert _not_found_pass(neg, [], "Theo Điều 9, học viên được thi lại.", True, True) is False

    pos = {"answerable": True}
    assert _not_found_pass(pos, [], "Không tìm thấy.", False, False) is True


# --- MRR and validator_retry_skipped_count ---


def test_score_case_and_summarize_results_compute_mrr_and_retry_skipped():
    base_case = {
        "kb": "daotao",
        "answerable": True,
        "expected_sources": ["QuyCheDaoTaoDaiHoc_HVHQ.docx"],
        "expected_articles": ["Điều 1"],
        "allowed_citations": ["Điều 1"],
    }
    # Rank 1 hit (note: Điều 10 at rank 1 for case 2 must NOT match Điều 1!)
    c1 = {**base_case, "id": "c1"}
    m1 = score_case(
        c1,
        [
            {"text": "a", "meta": {"source": "QuyCheDaoTaoDaiHoc_HVHQ.docx", "article": "Điều 1. Chung"}},
        ],
    )
    assert m1["reciprocal_rank"] == 1.0

    # Rank 2 hit (rank 1 is Điều 10 -> must NOT be counted as rank 1!)
    c2 = {**base_case, "id": "c2"}
    m2 = score_case(
        c2,
        [
            {"text": "wrong", "meta": {"source": "QuyCheDaoTaoDaiHoc_HVHQ.docx", "article": "Điều 10. Đề thi"}},
            {
                "text": "right",
                "meta": {
                    "source": "QuyCheDaoTaoDaiHoc_HVHQ.docx",
                    "article": "Điều 1. Phạm vi",
                    "_validation": {"final_action": "fallback", "retry_skipped": True},
                },
            },
        ],
    )
    assert m2["reciprocal_rank"] == 0.5
    assert m2["validator_action"] == "fallback"
    assert m2["validator_retry_skipped"] == 1

    # Miss -> RR = 0.0; fallback WITHOUT retry_skipped -> not counted in skipped count
    c3 = {**base_case, "id": "c3"}
    m3 = score_case(
        c3,
        [
            {
                "text": "miss",
                "meta": {
                    "source": "QuyCheDaoTaoDaiHoc_HVHQ.docx",
                    "article": "Điều 12. Điểm",
                    "_validation": {"final_action": "fallback", "retry_skipped": False},
                },
            },
        ],
    )
    assert m3["reciprocal_rank"] == 0.0
    assert m3["validator_retry_skipped"] == 0

    # Negative case with keep + retry_skipped=True -> excluded from MRR & skipped count
    c4 = {"id": "c4", "kb": "daotao", "answerable": False}
    m4 = score_case(
        c4,
        [
            {
                "text": "Không tìm thấy",
                "meta": {"_validation": {"final_action": "keep", "retry_skipped": True}},
            }
        ],
        answer="Không tìm thấy",
    )

    results = [
        {"case": c1, "metrics": m1, "error": ""},
        {"case": c2, "metrics": m2, "error": ""},
        {"case": c3, "metrics": m3, "error": ""},
        {"case": c4, "metrics": m4, "error": ""},
    ]
    summary = summarize_results(results)

    assert summary["cases"] == 4
    assert summary["answerable_cases"] == 3
    assert summary["negative_cases"] == 1
    assert math.isclose(summary["mrr"], round((1.0 + 0.5 + 0.0) / 3, 4))
    assert summary["validator_retry_count"] == 2
    assert summary["validator_fallback_count"] == 2
    assert summary["validator_retry_skipped_count"] == 1


# --- Extended 60+ golden catalog ---


def test_extended_catalog_schema_coverage_and_original_ids():
    assert EXTENDED_CATALOG_PATH.exists()
    schema = load_json(SCHEMA_PATH)
    base_catalog = load_catalog(CATALOG_PATH)
    ext_catalog = load_catalog(EXTENDED_CATALOG_PATH)

    assert len(ext_catalog) >= 60

    ids = [case["id"] for case in ext_catalog]
    assert len(ids) == len(set(ids))

    base_ids = {case["id"] for case in base_catalog}
    assert base_ids.issubset(set(ids))

    for case in ext_catalog:
        errors = validate_case(case, schema)
        assert errors == [], f"{case.get('id')}: {errors}"
        assert ID_PATTERN.match(case["id"])
        assert case["question"].strip()
        assert case["tags"]
        if not case["answerable"]:
            assert case.get("expected_articles", []) == []
            assert case.get("expected_sources", []) == []
            assert case.get("allowed_citations", []) == []

    all_tags = {tag for case in ext_catalog for tag in case["tags"]}
    assert {"formula", "table", "gpa", "multi-hop", "accentless", "negative"}.issubset(all_tags)
    assert {case["kb"] for case in ext_catalog} == {"daotao", "chucdanh"}
    assert sum(1 for c in ext_catalog if not c["answerable"]) >= 6


def test_extended_catalog_matches_live_intent_classifier():
    from core.intent_classifier import get_intent_classifier

    classifier = get_intent_classifier()
    ext_catalog = load_catalog(EXTENDED_CATALOG_PATH)
    drift = []
    for case in ext_catalog:
        live = classifier.classify(case["question"]).intent
        if live != case["intent"]:
            drift.append((case["id"], case["intent"], live))
    assert not drift, f"extended catalog intent drifted from live classifier: {drift}"


def test_extended_catalog_new_cases_grounded_in_docx():
    from docx import Document
    from lxml import etree

    w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    m_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"

    def clean(el) -> str:
        return "".join(
            n.text for n in el.iter() if n.tag in (w_ns + "t", m_ns + "t") and n.text
        ).strip()

    def extract_articles(path: Path) -> dict[str, str]:
        doc = Document(str(path))
        articles: dict[str, list[str]] = {}
        current = None
        for child in doc.element.body:
            tag = etree.QName(child).localname
            if tag == "p":
                txt = clean(child)
                if not txt:
                    continue
                match = re.match(r"^(Điều\s+\d+)\.", txt)
                if match:
                    current = match.group(1)
                    articles.setdefault(current, []).append(txt)
                elif current:
                    articles[current].append(txt)
            elif tag == "tbl" and current:
                for tr in child.findall(w_ns + "tr"):
                    articles[current].append(
                        " | ".join(clean(tc) for tc in tr.findall(w_ns + "tc"))
                    )
        return {key: "\n".join(lines) for key, lines in articles.items()}

    root = Path(__file__).resolve().parent.parent
    kb_docs = {
        "daotao": extract_articles(root / "data/daotao/QuyCheDaoTaoDaiHoc_HVHQ.docx"),
        "chucdanh": extract_articles(root / "data/chucdanh/TieuChuanChucDanhSQKT.docx"),
    }
    base_ids = {c["id"] for c in load_catalog(CATALOG_PATH)}
    ext_catalog = load_catalog(EXTENDED_CATALOG_PATH)

    missing = []
    for case in ext_catalog:
        if not case["answerable"] or case["id"] in base_ids:
            continue
        doc_articles = kb_docs[case["kb"]]
        combined = _normalize("\n".join(doc_articles[a] for a in case["expected_articles"]))
        for term in case.get("must_contain", []):
            if not _term_matches(combined, _normalize(term)):
                missing.append((case["id"], term))
    assert not missing, f"Ungrounded must_contain terms: {missing}"
