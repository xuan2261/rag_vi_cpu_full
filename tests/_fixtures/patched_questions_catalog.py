"""Phase 05 Sprint 1 - catalog of post-LLM answer patches per question.

Each entry pairs a patch function in core.text_processing with the
question variants it was written to fix, plus a structural rubric the
final answer must satisfy. Sprint 2 deletes one patch at a time and
re-runs the rubric for ALL questions (NxN matrix - H2-refac) to catch
cross-question regressions before the patch goes away.

`patch_function` strings refer to module-level helpers in
core.text_processing (current location). Phase 04 Sprint 1 will extract
them to core/answer_patches.py; tests will be updated then.

NOTE on diacritics: question_variants, must_mention_synonyms, and
must_NOT_mention use full Vietnamese diacritics. KB content + LLM
output are NFC-normalized Vietnamese; ASCII-stripped probes would (a)
hit different KB passages on retrieval and (b) miss real LLM output
during rubric matching.
"""
from __future__ import annotations

from typing import List, TypedDict


class PatchCatalogEntry(TypedDict, total=False):
    id: str
    kb: str
    patch_function: str
    question_variants: List[str]
    must_mention_synonyms: List[List[str]]
    must_NOT_mention: List[str]
    must_cite_article_numbers: List
    structural: str
    no_repeated_phrase_within_chars: int


PATCHED_QUESTIONS: List[PatchCatalogEntry] = [
    {
        "id": "starter_lecturer_time",
        "kb": "chucdanh",
        "patch_function": "_rewrite_starter_lecturer_answer",
        "question_variants": [
            "Thời gian tập sự cho giảng viên mới là bao lâu?",
            "Giảng viên mới phải tập sự bao nhiêu năm?",
            "Quy định thời gian thử việc giảng viên",
        ],
        "must_mention_synonyms": [
            ["TRƯỜNG SQ", "trường sĩ quan", "TRƯỜNG SQ/ĐH"],
            ["HV CHUYÊN NGÀNH", "học viện chuyên ngành"],
            ["TRƯỜNG CĐ", "trường cao đẳng"],
        ],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [],
        "structural": "3 sections (one per institution type)",
    },
    {
        "id": "exam_eligibility",
        "kb": "daotao",
        "patch_function": "_rewrite_exam_eligibility_answer",
        "question_variants": [
            "Điều kiện tham dự thi học phần là gì?",
            "Khi nào học viên được thi?",
            "Yêu cầu để được dự thi?",
        ],
        "must_mention_synonyms": [
            ["Điều 9", "điều 9", "Đ9"],
            ["đủ điều kiện", "đủ tiêu chuẩn"],
        ],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [9, "9.3a", "9.3"],
        "structural": "enumeration list",
    },
    {
        "id": "retake_conditions",
        "kb": "daotao",
        "patch_function": "_rewrite_retake_answer",
        "question_variants": [
            "Điều kiện học viên thi lại là gì?",
            "Khi nào học viên được thi lại?",
            "Quy định thi lại học phần",
        ],
        "must_mention_synonyms": [
            ["Điều 9", "điều 9"],
            ["thi lại", "tái thi"],
        ],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [9, "9.3"],
        "structural": "enumeration list",
    },
    {
        "id": "truong_khoa_scope",
        "kb": "chucdanh",
        "patch_function": "_correct_truong_khoa_scope",
        "question_variants": [
            "Trưởng khoa có nhiệm vụ gì?",
            "Quyền hạn của trưởng khoa?",
            "Trách nhiệm trưởng khoa trong việc quản lý",
        ],
        "must_mention_synonyms": [
            ["khoa", "Khoa"],
            ["chuyên môn", "công tác giảng dạy"],
        ],
        "must_NOT_mention": ["bộ môn", "trưởng bộ môn"],
        "must_cite_article_numbers": [],
        "structural": "scope = khoa, NOT bộ môn",
    },
    {
        "id": "lecturer_object_filter",
        "kb": "chucdanh",
        "patch_function": "_drop_irrelevant_object_lines",
        "question_variants": [
            "Giảng viên có nghĩa vụ gì khi dạy?",
            "Trách nhiệm của giảng viên là gì?",
        ],
        "must_mention_synonyms": [
            ["giảng viên"],
        ],
        "must_NOT_mention": ["học viên", "sinh viên"],
        "must_cite_article_numbers": [],
        "structural": "object = giảng viên, NOT học viên",
    },
    {
        "id": "starter_lecturer_alt_phrasing",
        "kb": "chucdanh",
        "patch_function": "_fix_starter_lecturer_time_alternative",
        "question_variants": [
            "Bao lâu thì giảng viên mới tập sự xong?",
            "Tập sự giảng viên kéo dài mấy năm?",
        ],
        "must_mention_synonyms": [
            ["TRƯỜNG SQ", "trường sĩ quan"],
            ["12 tháng", "1 năm", "một năm", "2 năm", "24 tháng"],
        ],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [],
        "structural": "time-duration mention",
    },
    {
        "id": "repeated_condition_dedup",
        "kb": "daotao",
        "patch_function": "_fix_repeated_condition_phrase",
        "question_variants": [
            "Điều kiện cụ thể là gì?",
        ],
        "must_mention_synonyms": [],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [],
        "no_repeated_phrase_within_chars": 200,
        "structural": "no immediate repetition",
    },
]


PATCH_FUNCTIONS_MODULE = "core.text_processing"
"""Module where `patch_function` names currently live. Phase 04 Sprint 1
moves them to core.answer_patches; update this constant in lockstep."""
