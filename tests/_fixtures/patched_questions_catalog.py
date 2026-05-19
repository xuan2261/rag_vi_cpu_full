"""Phase 05 Sprint 1 - catalog of post-LLM answer patches per question.

Each entry pairs a patch function in core.text_processing with the
question variants it was written to fix, plus a structural rubric the
final answer must satisfy. Sprint 2 deletes one patch at a time and
re-runs the rubric for ALL questions (NxN matrix - H2-refac) to catch
cross-question regressions before the patch goes away.

`patch_function` strings refer to module-level helpers in
core.text_processing (current location). Phase 04 Sprint 1 will extract
them to core/answer_patches.py; tests will be updated then.
"""
from __future__ import annotations

from typing import List, TypedDict


class PatchCatalogEntry(TypedDict, total=False):
    id: str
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
        "patch_function": "_rewrite_starter_lecturer_answer",
        "question_variants": [
            "Thoi gian tap su cho giang vien moi la bao lau?",
            "Giang vien moi phai tap su bao nhieu nam?",
            "Quy dinh thoi gian thu viec giang vien",
        ],
        "must_mention_synonyms": [
            ["TRUONG SQ", "truong si quan", "TRUONG SQ/DH"],
            ["HV CHUYEN NGANH", "hoc vien chuyen nganh"],
            ["TRUONG CD", "truong cao dang"],
        ],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [],
        "structural": "3 sections (one per institution type)",
    },
    {
        "id": "exam_eligibility",
        "patch_function": "_rewrite_exam_eligibility_answer",
        "question_variants": [
            "Dieu kien tham du thi hoc phan la gi?",
            "Khi nao hoc vien duoc thi?",
            "Yeu cau de duoc du thi?",
        ],
        "must_mention_synonyms": [
            ["Dieu 9", "dieu 9", "D9"],
            ["du dieu kien", "du tieu chuan"],
        ],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [9, "9.3a", "9.3"],
        "structural": "enumeration list",
    },
    {
        "id": "retake_conditions",
        "patch_function": "_rewrite_retake_answer",
        "question_variants": [
            "Dieu kien hoc vien thi lai la gi?",
            "Khi nao hoc vien duoc thi lai?",
            "Quy dinh thi lai hoc phan",
        ],
        "must_mention_synonyms": [
            ["Dieu 9", "dieu 9"],
            ["thi lai", "tai thi"],
        ],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [9, "9.3"],
        "structural": "enumeration list",
    },
    {
        "id": "truong_khoa_scope",
        "patch_function": "_correct_truong_khoa_scope",
        "question_variants": [
            "Truong khoa co nhiem vu gi?",
            "Quyen han cua truong khoa?",
            "Trach nhiem truong khoa trong viec quan ly",
        ],
        "must_mention_synonyms": [
            ["khoa", "Khoa"],
            ["chuyen mon", "cong tac giang day"],
        ],
        "must_NOT_mention": ["bo mon", "truong bo mon"],
        "must_cite_article_numbers": [],
        "structural": "scope = khoa, NOT bo mon",
    },
    {
        "id": "lecturer_object_filter",
        "patch_function": "_drop_irrelevant_object_lines",
        "question_variants": [
            "Giang vien co nghia vu gi khi day?",
            "Trach nhiem cua giang vien la gi?",
        ],
        "must_mention_synonyms": [
            ["giang vien"],
        ],
        "must_NOT_mention": ["hoc vien", "sinh vien"],
        "must_cite_article_numbers": [],
        "structural": "object = giang vien, NOT hoc vien",
    },
    {
        "id": "starter_lecturer_alt_phrasing",
        "patch_function": "_fix_starter_lecturer_time_alternative",
        "question_variants": [
            "Bao lau thi giang vien moi tap su xong?",
            "Tap su giang vien keo dai may nam?",
        ],
        "must_mention_synonyms": [
            ["TRUONG SQ", "truong si quan"],
            ["12 thang", "1 nam", "mot nam", "2 nam", "24 thang"],
        ],
        "must_NOT_mention": [],
        "must_cite_article_numbers": [],
        "structural": "time-duration mention",
    },
    {
        "id": "repeated_condition_dedup",
        "patch_function": "_fix_repeated_condition_phrase",
        "question_variants": [
            "Dieu kien cu the la gi?",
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
