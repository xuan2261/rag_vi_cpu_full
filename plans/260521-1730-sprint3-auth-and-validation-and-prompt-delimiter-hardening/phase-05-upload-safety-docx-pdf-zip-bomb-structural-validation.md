# Sprint 3 Phase 05 — Upload Safety: DOCX/PDF Zip-Bomb Structural Validation

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (admin-gated worker OOM)
**Closes:** Upload-bomb finding
**TDD:** Yes

<!-- red-team 2026-05-21: nesting cut; cleanup branch specified; fixtures generated inline -->

## Context Links

- Defect: `core/upload_safety.py:24-104` — magic-byte check passes DOCX (PK header) without validating decompression bounds; PDF stream-objects unbounded.
- Existing raw-byte cap: 50 MiB cap already in `core/upload_safety.py` (primary defence vs PDF complexity bombs).
- Admin-gated, so attacker = admin-token compromise OR malicious admin.

## Overview

DOCX is a ZIP container. A 30 KB DOCX with `document.xml` decompressing to ~4 GiB triggers OOM in python-docx/docx2txt downstream. PDF complexity bombs are bounded primarily by the existing 50 MiB raw-byte cap; page-count is added as a secondary cheap check.

## Key Insights

- For ZIP-based formats: walk entries, refuse if any entry's uncompressed size > N MB OR aggregate ratio > 100x.
- For PDF: page-count cap is a cheap secondary check. Object-stream nesting is **NOT** a requirement (pypdf doesn't expose it cheaply); the 50 MiB raw-byte cap is the real defence.
- Apply structural validators AFTER magic-byte sniff, AFTER temp file fully written, AND WITHIN the same try/finally that owns the temp file (so a failed validation deletes the bytes from disk).

## Requirements

### Functional
- DOCX/XLSX/PPTX uploads: max uncompressed size per entry = 50 MB, total = 200 MB, ratio < 100x.
- PDF uploads: max page count = **2000** (sized for VN legal corpus — Bộ luật Dân sự ~689pp, hợp nhất thông tư có thể ~1500-1800pp; raw 50 MiB cap remains the primary defence vs complexity bombs).
- Failures return 400 with generic "Invalid file structure".
- Logs include actual sizes/ratios for forensics.
- On validation failure, the temp file is **unlinked** before raising — no disk-fill leak.

### Non-functional
- Validation completes < 500ms for typical files.
- No new dependencies (use stdlib `zipfile`, `pypdf` already required).

## Architecture — Validator Placement & Cleanup

```
save_upload_safely(upload, ...)
    ├─ existing: filename safe, extension allow, content-length cap, magic byte
    ├─ existing: os.fdopen(temp_fd, "wb") writes bytes, file closed
    ├─ NEW: structural-validation block runs AFTER fdopen() close,
    │       BEFORE return-success
    │
    │       try:
    │           if ext in {".docx", ".xlsx", ".pptx"}:
    │               _validate_zip_structure(dest_path)
    │           elif ext == ".pdf":
    │               _validate_pdf_structure(dest_path)
    │       except (ValueError, zipfile.BadZipFile, pypdf.errors.PdfReadError):
    │           dest_path.unlink(missing_ok=True)        # cleanup branch
    │           raise HTTPException(400, "Invalid file structure")
    │
    └─ existing: return success metadata
```

```
_validate_zip_structure(path)
    with zipfile.ZipFile(path) as zf:
        total_uncompressed = 0
        for info in zf.infolist():
            if info.file_size > MAX_ENTRY_SIZE:
                raise ValueError("entry too large")
            if info.file_size and info.compress_size:
                if info.file_size / info.compress_size > MAX_RATIO:
                    raise ValueError("compression ratio too high")
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_TOTAL_SIZE:
                raise ValueError("aggregate too large")

_validate_pdf_structure(path)
    reader = pypdf.PdfReader(str(path))
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ValueError("page count exceeds limit")
```

## Related Code Files

**Modify:**
- `core/upload_safety.py` (add `_validate_zip_structure`, `_validate_pdf_structure`, dispatch + cleanup branch).

**Tests (NEW):**
- `tests/test_upload_safety_rejects_zip_bomb_high_ratio.py`
- `tests/test_upload_safety_rejects_zip_bomb_oversized_entry.py`
- `tests/test_upload_safety_rejects_zip_bomb_aggregate_oversized.py`
- `tests/test_upload_safety_rejects_pdf_with_excessive_pages.py`
- `tests/test_upload_safety_accepts_normal_docx_pdf.py`
- `tests/test_upload_safety_logs_violation_size_metrics.py`
- `tests/test_upload_safety_failed_validation_unlinks_temp_file.py` (regression for disk-fill DoS)

**Test fixtures:**
All generated **inline** at test time using stdlib `zipfile` + `python-docx` + `pypdf`:
- "Normal" DOCX: built inline from `python-docx` (a few paragraphs, ~5 KB).
- "Normal" PDF: built inline from `pypdf` writer (one or two pages, ~10 KB).
- Zip-bomb DOCX (high-ratio / oversized-entry / aggregate): inline `zipfile` writes with computed payload sizes.
- 2001-page PDF: inline `pypdf` writer loop adding blank pages.

No `tests/fixtures/upload/` directory created. No binary fixtures committed.

## Implementation Steps (TDD)

### Step 1 — Failing tests
1. Write all 7 tests; generate bomb fixtures programmatically.
2. Run → MUST fail (current code accepts).

### Step 2 — Implement `_validate_zip_structure`
1. Constants: `MAX_ENTRY_SIZE = 50 * 1024 * 1024`, `MAX_TOTAL_SIZE = 200 * 1024 * 1024`, `MAX_RATIO = 100`.
2. Walk entries; check each.
3. Run zip tests → MUST pass.

### Step 3 — Implement `_validate_pdf_structure`
1. Use `pypdf.PdfReader`, count pages, check max (`MAX_PDF_PAGES = 2000`).
2. Object-stream nesting is **out of scope**; acknowledged in Security Considerations below.
3. Run pdf tests → MUST pass.

### Step 4 — Dispatch + cleanup branch in `save_upload_safely`
1. After `os.fdopen` writes complete and file is closed:
   ```python
   try:
       ext = Path(filename).suffix.lower()
       if ext in {".docx", ".xlsx", ".pptx"}:
           _validate_zip_structure(dest_path)
       elif ext == ".pdf":
           _validate_pdf_structure(dest_path)
   except (ValueError, zipfile.BadZipFile, pypdf.errors.PdfReadError):
       dest_path.unlink(missing_ok=True)
       raise HTTPException(400, "Invalid file structure")
   ```
2. Run end-to-end test (`save_upload_safely` integration) → MUST pass.

### Step 5 — Disk-fill DoS regression test
1. `test_upload_safety_failed_validation_unlinks_temp_file`:
   - Post 10 zip-bombs in sequence.
   - After loop, assert `disk usage delta of upload dir == 0`.
2. Run → MUST pass (proves cleanup branch runs).

### Step 6 — Logging
1. Each rejection logs structured fields: filename, extension, ratio, size, reason.
2. Test asserts log captured.

### Step 7 — Negative test
1. `test_upload_safety_accepts_normal_docx_pdf` — accepts standard files (built inline from `python-docx` / `pypdf`).

## Todo List

- [ ] All 7 tests written, fixtures generated inline (no committed binaries)
- [ ] `_validate_zip_structure` impl
- [ ] `_validate_pdf_structure` impl (page-count only)
- [ ] Dispatch wired AFTER `os.fdopen` close, BEFORE return-success
- [ ] Cleanup branch (`dest_path.unlink(missing_ok=True)`) inside the try/except
- [ ] Disk-fill regression test asserts zero delta after 10 bombs
- [ ] Logging added
- [ ] All tests pass

## Success Criteria

- 7 tests pass.
- Hand-run: zip-bomb DOCX upload → 400; worker memory steady (no OOM); upload dir contains no leftover temp file.
- Hand-run: 2001-page PDF → 400.

## Risk Assessment

<!-- Validation Session 1 (2026-05-21) — Q4: bumped MAX_PDF_PAGES 1000 → 2000 -->

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Legit very-large DOCX (academic) rejected | Medium | Medium | 200MB total cap is generous; documented overrideable |
| Legit very-large VN legal PDF rejected at 2000-page cap | Low | Medium | 2000 covers Bộ luật Dân sự (~689pp), hợp nhất thông tư (~1500-1800pp). KB has no document > 2000pp today; if a future corpus needs more, raise the constant |
| pypdf can't compute deeper structure cheaply | High | Medium | Out of scope; existing 50 MiB raw-byte cap is the real defence; page-count is secondary cheap check |
| Bomb gen helpers fail in CI | Low | Low | Inline gen using stdlib `zipfile` only; `python-docx` and `pypdf` already required |
| Failed-validation leaves temp file → disk-fill DoS | Medium | Medium | Cleanup branch in try/except + dedicated regression test asserting zero disk delta |

## Security Considerations

- Pre-parse validation prevents OOM from reaching downstream parsers.
- **PDF defence acknowledgement**: `pypdf.PdfReader.__init__` parses xref/trailer eagerly, so the page-count cap is **partial mitigation** for complexity bombs. The pre-existing 50 MiB raw-byte cap in `core/upload_safety.py` is the primary defence; page-count adds a cheap secondary signal.
- Logs help operators detect attempted bombs.
- Cleanup branch eliminates "submit 1000 zip-bombs to fill disk" DoS surface.

## Next Steps

- Phase 06, 07 in sequence.
