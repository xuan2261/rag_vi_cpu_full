---
phase: 1
title: "Docs Reconciliation + LangChain Demote"
status: pending
priority: P1
effort: "1h"
dependencies: []
---

# Phase 1: Docs Reconciliation + LangChain Demote

## Overview
Sửa documentation drift: docs mô tả `semantic_router.route() → pipeline selection` nhưng production chạy `_do_retrieval`. Hạ LangChain adapter khỏi "feature chính" → "tích hợp ngoài tùy chọn".

## Requirements
- Functional: CLAUDE.md, docs/MODULES.md, docs/MODULES-routes.md, docs/system-architecture.md, README.md mô tả ĐÚNG luồng `/ask` thật.
- Functional: ghi rõ `semantic_router`/`pipelines/` đang dead (sẽ xóa ở Phase 4); CRAG chỉ phục vụ KB-routing; `legal_graph` experimental.
- Non-functional: chỉ docs — KHÔNG đụng code. Không cần golden-set gate.

## Architecture
Docs-only. Nguồn sự thật = audit report §3 (luồng production từng tầng) + §2 (bảng docs-vs-thực-tế).

## Related Code Files
- Modify: `CLAUDE.md` (sửa "RAG Pipeline Flow" §1: bỏ semantic_router, mô tả `_do_retrieval` + `get_pipeline_config`)
- Modify: `docs/MODULES.md` (dòng ~630 `import get_semantic_router`), `docs/MODULES-routes.md` (dòng ~443-446 `router.route()`) — sửa ví dụ dùng semantic_router (red-team F12)
- Modify: `docs/system-architecture.md`, `docs/code-standards.md` (dòng ~45,215-216 `get_semantic_router`)
- Modify: `README.md` (dòng 24 + 124: LangChain Adapter → "optional external integration")

## Implementation Steps
1. Grep toàn docs: `semantic_router|router.route|pipeline selection` → liệt kê chỗ sai.
2. Viết lại mô tả luồng theo report §3 (8 bước thật).
3. Thêm note: per-intent routing được thực hiện trong `_do_retrieval` (sau Phase 3), không qua semantic_router.
4. Hạ LangChain xuống mục "Optional Integrations".
5. Đối chiếu lại: mọi mô tả khớp `routes/ask.py` + `routes/ask_pipeline.py`.

## Success Criteria
- [ ] Zero mô tả sai về semantic_router trong docs đang hoạt động (trừ plans/archive).
- [ ] Luồng production mô tả khớp code từng bước.
- [ ] LangChain đánh dấu optional + đúng vị trí.

## Risk Assessment
Rủi ro rất thấp (docs-only). Rủi ro duy nhất: mô tả sớm "đã xóa pipeline" trước khi Phase 4 chạy → dùng từ "deprecated, pending removal" thay vì "removed".
