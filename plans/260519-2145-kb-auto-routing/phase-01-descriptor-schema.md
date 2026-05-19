---
phase: 1
title: "Descriptor schema"
status: complete
priority: P1
effort: "1d"
dependencies: []
---

# Phase 1: Descriptor Schema

## Overview

Mở rộng `KBMetadata` (`core/kb_pkg/models.py`) để chứa descriptor data: sample_queries, tags, descriptor_vector, centroid_vector, embedding_model_hash, go_live, last_descriptor_update. Đây là foundation, unblock mọi phase khác.

## Requirements

**Functional:**
- KBMetadata chứa `sample_queries: list[str]`, `tags: list[str]`, `descriptor_vector: list[float] | None`, `embedding_model_hash: str | None`, `go_live: bool`, `last_descriptor_update: str | None`. <!-- Updated: Validation Session 1 — dropped centroid_vector (YAGNI: routing only consumes descriptor_vector) -->
- KBManager API: `set_sample_queries(kb, list)`, `get_descriptor(kb)`, `set_descriptor_vector(kb, vec)`, `set_go_live(kb, bool)`.
- Validation: `go_live` chỉ True khi `len(sample_queries) >= 8`.
- Backward compat: KB hiện có không có descriptor → `go_live=false` mặc định, vẫn load được.
- **Test fixture migration:** Add `test_default` fixture KB (in `tests/conftest.py`) with `go_live=true` + sample data. Update 5 test files using `kb='default'`: `test_refactor_rag_debugger_golden`, `test_analytics_sqlite_buffer`, `test_debug_pii_toggle`, `test_info_disclosure_endpoints`, `test_langchain_adapter` → use `kb='test_default'`.

**Non-functional:**
- Không break 500+ tests hiện tại.
- Persist trong cùng `kb_metadata.json` (không tạo file mới).

## Architecture

```
core/kb_pkg/models.py
  ├── KBMetadata (dataclass) — extend với 7 field mới
  └── (no schema versioning needed — None defaults handle legacy)

core/kb_pkg/crud.py
  └── KBCrudMixin — thêm 5 setter/getter methods

core/kb_descriptor.py (NEW)
  └── DescriptorBuilder — utility class:
       • compute_descriptor_text(kb_metadata) → str
       • validate_descriptor(kb_metadata) → tuple[bool, list[str]]  # errors
       • compute_embedding_model_hash(model_path) → str
```

## Related Code Files

- **Modify:** `core/kb_pkg/models.py` (extend KBMetadata)
- **Modify:** `core/kb_pkg/crud.py` (descriptor CRUD methods)
- **Create:** `core/kb_descriptor.py` (~80 LOC, builder utility)
- **Create:** `tests/test_kb_descriptor_schema.py`
- **Create:** `tests/test_kb_descriptor_builder.py`

## TDD Implementation Steps

### Step 1 — Write failing tests for KBMetadata extension
- `test_kb_descriptor_schema.py`:
  - `test_metadata_has_descriptor_fields_default_empty`
  - `test_metadata_serialization_roundtrip_with_descriptor`
  - `test_legacy_metadata_loads_without_descriptor_fields` (backward compat)
  - `test_go_live_validation_requires_min_8_samples`

### Step 2 — Extend KBMetadata
- Add 6 fields with safe defaults (`field(default_factory=list)` cho list, `None` cho optional). <!-- Updated: Validation Session 1 — was 7 fields, dropped centroid_vector -->
- Update `to_dict()` / `from_dict()` để handle missing keys (legacy KB).
- Run tests — pass.

### Step 3 — Write failing tests for KBManager descriptor CRUD
- `test_kb_descriptor_schema.py`:
  - `test_set_sample_queries_persists`
  - `test_set_descriptor_vector_persists`
  - `test_set_go_live_rejects_when_samples_insufficient`
  - `test_get_descriptor_returns_full_object`

### Step 4 — Implement KBCrudMixin methods
- 4 methods, each <15 LOC. <!-- Updated: Validation Session 1 — was 5 methods, dropped set_centroid_vector -->
- Run tests — pass.

### Step 5 — Write failing tests for DescriptorBuilder
- `test_kb_descriptor_builder.py`:
  - `test_compute_descriptor_text_concatenates_fields`
  - `test_validate_descriptor_flags_missing_samples`
  - `test_validate_descriptor_flags_missing_description`
  - `test_compute_embedding_model_hash_stable_across_runs`

### Step 6 — Implement DescriptorBuilder
- ~80 LOC standalone module.
- Run tests — pass.

### Step 7 — Migrate existing 2 KBs + Test fixtures
- Manual script `scripts/migrate-kb-add-descriptor-fields.py` (one-shot, runs once).
- Set `go_live=false` for existing KBs (need samples in Phase 2).
- Add `test_default` fixture KB to `tests/conftest.py` with sample data + `go_live=true`.
- Update 5 test files using `kb='default'` to `kb='test_default'`.
- Verify 1146 existing tests still pass: `pytest tests/ -v`.

<!-- Updated: Validation Session 1 — added test fixture migration; corrected baseline test count; dropped centroid -->

## Success Criteria

- [ ] All new tests pass (≥10 tests)
- [ ] All 1146 existing tests pass without modification
- [ ] Existing KBs load with `go_live=false`, no crash
- [ ] `kb_metadata.json` schema validates with new + legacy data
- [ ] Migration script idempotent (re-run safe)

<!-- Updated: Validation Session 1 — corrected baseline test count 500+ → 1146 (verified via pytest --collect-only) -->

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Break legacy KB metadata loading | `from_dict` uses `.get(key, default)` for all new fields |
| Vector field bloat metadata.json | OK — vectors are 1024 floats × 2 = ~16KB/KB, negligible |
| Hash mismatch on Windows vs Linux | Hash file content (sha256 of weights), not path |
