---
phase: 01
title: "Golden Eval Dataset and Schema"
status: complete
priority: P1
effort: 1d
dependencies: []
---

# Golden Eval Dataset and Schema

## Context Links

- Existing baseline: `tests/_golden/answer_baseline/README.md`
- Existing fixtures: `tests/_fixtures/patched_questions_catalog.py`
- Related tests: `tests/test_rag_accuracy_phase3.py`, `tests/test_retrieval.py`

## Overview

Create the source-of-truth golden eval catalog for RAG accuracy. No pipeline
change yet. This phase must fail first on missing schema/catalog validation.

## Key Insights

- Accuracy cannot improve safely without stable questions and expected evidence.
- Golden entries must test retrieval and answer quality separately.
- Dataset should cover legal exact match, role/rank, multi-institution,
  comparison, no-answer, typo/paraphrase, and multi-hop.

## Requirements

- Functional:
  - Add JSON schema for golden RAG eval cases.
  - Add initial catalog with 20-30 high-value questions from current fixtures/live history.
  - Each case includes expected KB/source/article/facts/citation policy.
  - Include negative expectations: `must_not_contain`.
- Non-functional:
  - Deterministic, offline, no model call required for schema tests.
  - Easy for non-dev to add cases.

## Architecture

```text
tests/_golden/rag_accuracy/
  schema.json
  catalog.json
  README.md
```

Case shape:

```json
{
  "id": "retake_conditions",
  "question": "Điều kiện thi lại học phần là gì?",
  "kb": "daotao",
  "expected_sources": ["QuyCheDaoTaoDaiHoc_HVHQ.docx"],
  "expected_articles": ["Điều 26"],
  "must_contain": ["thi lần thứ hai", "dưới 5,0"],
  "must_not_contain": ["học bù", "tự nguyện"],
  "answerable": true,
  "tags": ["legal", "exact-article", "education"]
}
```

## Related Code Files

- Create: `tests/_golden/rag_accuracy/schema.json`
- Create: `tests/_golden/rag_accuracy/catalog.json`
- Create: `tests/_golden/rag_accuracy/README.md`
- Create: `tests/test_rag_accuracy_golden_schema.py`
- Read: `tests/_fixtures/patched_questions_catalog.py`

## Implementation Steps

1. Write failing test for catalog path existence and JSON schema validation.
2. Define minimal schema fields: id, question, kb, answerable, tags.
3. Add retrieval fields: expected_sources, expected_articles.
4. Add answer fields: must_contain, must_not_contain, allowed_citations.
5. Seed catalog from known hard cases: thi lại, giảng viên chính/cao cấp,
   CNTT/ngoại ngữ exemption, trưởng khoa, dự thi học phần, wrong KB.
6. Add README explaining how to add cases.

## Todo List

- [x] Red test: missing schema/catalog fails.
- [x] Red test: invalid case fails with clear message.
- [x] Add schema and seed catalog.
- [x] Add test for unique IDs and non-empty tags.
- [x] Add test for `answerable=false` cases requiring no expected articles.

## Tests

```bash
pytest tests/test_rag_accuracy_golden_schema.py -v
```

Expected before implementation: fail. Expected after: pass.

## Success Criteria

- Catalog has 20+ cases.
- Schema catches missing/unknown fields.
- All catalog IDs kebab-case or snake_case consistently.

## Risk Assessment

- Bad golden labels lock in wrong behavior. Mitigation: require source/article
  review before Phase 2 baseline becomes official.

## Security Considerations

- Do not include confidential document content beyond short expected phrases.
- No `.env`, tokens, absolute private paths in catalog.

## Next Steps

Phase 2 uses this catalog to run retrieval/answer metrics.
