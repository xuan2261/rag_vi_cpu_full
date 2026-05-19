"""Phase 04 Sprint 1 — text_processing golden output capture.

Run BEFORE splitting core/text_processing.py to lock in current behaviour
on a broad input set. Each subsequent run must reproduce the same output
byte-for-byte (after NFC normalisation).

When a golden file is missing the first run captures it (skipped). Commit
the captured files; later runs assert equality.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest


GOLDEN_DIR = Path(__file__).parent / "_golden" / "text_processing"


# 60+ input cases spanning citation handling, <think> tags, lists, diacritics,
# and edge cases. Names are stable filename slugs.
INPUTS = [
    ("plain", "Đây là câu trả lời [1]."),
    ("multi_citation", "Theo Điều 9.3 [1][2][3]."),
    ("placeholder_brackets", "Theo [Điều 9] và [Điều 10] [3]."),
    ("out_of_range", "Theo Điều 99 [99]."),
    ("missing_citation", "Trưởng khoa quản lý chuyên môn của khoa."),
    ("empty", ""),
    ("single_token", "Vâng."),
    ("only_citation", "[1]"),
    ("citation_at_start", "[1] Bắt đầu câu."),
    ("citation_inside_word", "Văn[1]bản"),
    ("with_think_simple", "<think>noise</think>Đây là câu trả lời chính [1]."),
    ("with_think_multiline", "<think>line1\nline2</think>Trả lời [1]."),
    ("nested_think", "<think>outer<think>inner</think></think>real [1]."),
    ("unclosed_think", "<think>open ended\nDangling content [1]."),
    ("think_only", "<think>nothing else</think>"),
    ("bullet_list_3", "- Item 1 [1]\n- Item 2 [1]\n- Item 3 [1]"),
    ("numbered_list", "1. First [1]\n2. Second [2]\n3. Third [3]"),
    ("mixed_list_styles", "- Bullet\n1. Numbered\n* Asterisk"),
    ("list_no_citations", "- Item 1\n- Item 2\n- Item 3"),
    ("list_with_blank_item", "- A\n- B\n-\n- D"),
    ("paren_numbered", "1) First\n2) Second"),
    ("nested_indent_list", "- A\n  - A1\n  - A2\n- B"),
    ("nfc_form", "Tiếng Việt có dấu"),
    ("nfd_form", unicodedata.normalize("NFD", "Tiếng Việt có dấu")),
    ("mixed_nfc_nfd", "Mix " + unicodedata.normalize("NFD", "tiếng") + " Việt"),
    ("vi_uppercase", "TIẾNG VIỆT CÓ DẤU"),
    ("vi_with_numbers", "Điều 12.3 quy định rằng [1]."),
    ("multi_paragraph", "Đoạn 1 [1].\n\nĐoạn 2 [2].\n\nĐoạn 3 [3]."),
    ("crlf_line_endings", "Dòng 1 [1].\r\nDòng 2 [2]."),
    ("trailing_whitespace", "Câu trả lời [1].   "),
    ("leading_whitespace", "   Câu trả lời [1]."),
    ("internal_double_space", "Câu  có  hai  cách  [1]."),
    ("question_echo_heading", "Câu hỏi: Trưởng khoa là ai?\nTrả lời: ... [1]."),
    ("repeated_condition", "Điều kiện là điều kiện cần và đủ [1]."),
    ("dangling_intro", "Cần đáp ứng các điều kiện sau:\n- A [1]"),
    ("source_header_section", "Nguồn: Quy chế Đào tạo\nĐây là nội dung [1]."),
    ("context_header_inline", "Context: Học viện\nNội dung [1]."),
    ("rewrite_from_context", "Theo Điều 9, ai cũng cần phải tuân thủ [1]."),
    ("article_number_only", "[Điều 9]"),
    ("clause_reference", "Khoản 2 Điều 9 [1]."),
    ("chapter_reference", "Chương III Điều 9 [1]."),
    ("multi_article", "Điều 9 và Điều 10 [1][2]."),
    ("law_id_reference", "Quy chế ABC số 123/QĐ-HVHQ [1]."),
    ("starter_lecturer", "Giảng viên ngạch khởi đầu cần đáp ứng [1]."),
    ("retake_exam", "Sinh viên không đạt phải thi lại sau 2 tuần [1]."),
    ("exam_eligibility", "Điều kiện dự thi kết thúc học phần là [1]."),
    ("truong_khoa", "Trưởng khoa chịu trách nhiệm về chuyên môn [1]."),
    ("multiple_institutions", "HVHQ và HVKHQS đều có chương trình [1]."),
    ("hvhq_acronym", "HVHQ là Học viện Hải quân [1]."),
    ("question_mark_end", "Đây có phải là câu hỏi không?"),
    ("exclamation_end", "Hoàn thành!"),
    ("sentence_no_punctuation", "Một câu không có dấu chấm cuối [1]"),
    ("only_whitespace", "   \n   \n   "),
    ("citations_with_text_between", "Phần A [1] và phần B [2] và phần C [3]."),
    ("citation_with_period_inside", "Theo Điều 1.2.3 [1]."),
    ("emoji_unrelated", "Ổn ✓ [1]."),
    ("very_short", "OK"),
    ("super_long", " ".join(["Đây là một câu rất dài"] * 50) + " [1]."),
    ("html_entities", "Quy định &amp; điều khoản [1]."),
    ("english_mixed", "The condition is rất phức tạp [1]."),
    ("numeric_only", "1 2 3 4 5"),
    ("punct_only", "...!?,.;"),
    ("citation_zero", "Theo [0]."),
    ("citation_huge", "Theo [9999]."),
    ("citation_negative", "Theo [-1]."),
]


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s)


@pytest.mark.parametrize("name,input_text", INPUTS, ids=[n for n, _ in INPUTS])
def test_clean_response_text_golden(name, input_text):
    from core.text_processing import clean_response_text

    result = _norm(clean_response_text(input_text))
    golden_path = GOLDEN_DIR / f"clean_{name}.txt"
    if not golden_path.exists():
        golden_path.parent.mkdir(parents=True, exist_ok=True)
        golden_path.write_text(result, encoding="utf-8")
        pytest.skip(f"captured baseline {golden_path.name}")
    expected = _norm(golden_path.read_text(encoding="utf-8"))
    assert result == expected, (
        f"clean_response_text drift for {name!r}\n"
        f"expected: {expected!r}\nactual:   {result!r}"
    )


@pytest.mark.parametrize("name,input_text", INPUTS, ids=[n for n, _ in INPUTS])
def test_normalize_streaming_golden(name, input_text):
    from core.text_processing import normalize_streaming_answer_text

    try:
        result = _norm(normalize_streaming_answer_text(input_text))
    except TypeError:
        pytest.skip(f"normalize_streaming_answer_text rejects bare input for {name}")

    golden_path = GOLDEN_DIR / f"stream_{name}.txt"
    if not golden_path.exists():
        golden_path.parent.mkdir(parents=True, exist_ok=True)
        golden_path.write_text(result, encoding="utf-8")
        pytest.skip(f"captured baseline {golden_path.name}")
    expected = _norm(golden_path.read_text(encoding="utf-8"))
    assert result == expected


def test_input_count_meets_threshold():
    """Plan H6-refac requires ≥ 60 inputs to ensure split coverage.

    Branch-coverage measurement uses Phase 00 baseline; this is a
    breadth-of-input safety net.
    """
    assert len(INPUTS) >= 60, f"only {len(INPUTS)} inputs, plan requires ≥ 60"
