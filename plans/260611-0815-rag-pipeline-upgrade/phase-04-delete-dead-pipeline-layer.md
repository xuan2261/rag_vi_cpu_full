---
phase: 4
title: "Delete Dead Pipeline Layer"
status: pending
priority: P2
effort: "2h"
dependencies: [3]
---

# Phase 4: Delete Dead Pipeline Layer

## Overview
Sau Phase 3, lớp `semantic_router` + `pipelines/*.py` hoàn toàn thừa. Xóa chúng + dọn `intents.yaml` + dọn ref còn sót. GIỮ `intent_classifier` và `kb_router` (module khác).

## Requirements
- Functional: xóa `core/semantic_router.py` + `pipelines/{base,general,legal,technical,comparison,definition}_pipeline.py`.
- Functional: dọn `intents.yaml` — GIỮ `keywords` + `search_config` (Phase 3 dùng), bỏ field `pipeline:`. ĐỒNG THỜI bỏ `pipeline` khỏi `ClassificationResult` + response payload `ask.py:748-754` (red-team F13 — nếu không, mọi intent rò `pipeline="general"` trỏ module đã xóa → contract drift im lặng).
- Functional: dọn `tests/conftest.py:43` (`("core.semantic_router", None, "_router")`) + docs refs `docs/code-standards.md:45`, `MODULES.md:630`, `MODULES-routes.md:443` (F12).
- Constraint: KHÔNG đụng `kb_router`, `kb_router_crag`, `crag_evaluation`.

## TDD: Tests First
1. Test "no-dead-import": grep toàn repo đảm bảo zero import `semantic_router`/`pipelines` (gồm conftest + docs).
2. **An toàn — vá lỗ hổng coverage TRƯỚC khi xóa (red-team F8+F10):** leak-on-exception invariant KHÔNG nằm ở router/`_do_retrieval` mà ở **global handler** `core/error_handlers.py:33-36,70` + SSE except `ask_streaming_handler.py:408-426`. `/ask` SYNC hiện KHÔNG có test phủ leak-on-exception (`test_error_output_no_internal_leak.py:44-150` chỉ phủ SSE/upload/api_v1). → Viết `test_ask_sync_internal_error_no_leak`: monkeypatch `_do_retrieval`/`get_llm` ném `RuntimeError("crash at C:\\Users\\secret\\x.gguf")`, gọi `/ask` qua TestClient (có handler đăng ký), assert status 500 + body KHÔNG chứa `C:\\`/`.gguf`/`RuntimeError`/`secret` + có `correlation_id` (UUID4, KHÔNG phải 12-char hex của router cũ). Test này PHẢI xanh trước khi xóa router test.
3. Xóa router test (`test_semantic_router*.py` + attack test) là test object CHẾT — KHÔNG "port string router cũ" vào production.

## Architecture
Pure deletion + config/payload trim. `RAGContext`/`app_factory` không mount router. Bất biến leak đã được global handler + SSE except phủ — chỉ cần xác nhận coverage còn xanh, KHÔNG thêm try/except vào `_do_retrieval` (YAGNI).

## Related Code Files
- Delete: `core/semantic_router.py`; `pipelines/{base,general,legal,technical,comparison,definition}_pipeline.py`; `pipelines/__init__.py` (nếu rỗng → xóa dir)
- Delete (atomic CÙNG commit với xóa module — F11, tránh ImportError lúc collection): `tests/test_semantic_router*.py`, `tests/test_semantic_router_exception_does_not_leak_to_response.py`, `tests/attacks/test_attack_semantic_router_failure_no_internal_leak.py`, test pipelines
- Create: `tests/test_ask_sync_internal_error_no_leak.py` (TDD bước 2, TRƯỚC khi xóa)
- Modify: `config/intents.yaml` (bỏ `pipeline:`), `core/intent_classifier.py` (bỏ `pipeline` khỏi `Intent`/`ClassificationResult`), `routes/ask.py:748-754` (bỏ khỏi payload)
- Modify: `tests/conftest.py:43`; `docs/code-standards.md:45`, `docs/MODULES.md:630`, `docs/MODULES-routes.md:443`
- Read: `core/error_handlers.py:33-36,70`, `routes/ask_streaming_handler.py:408-426`, `core/rag_context.py`, `core/app_factory.py`

## Implementation Steps
1. Grep xác nhận zero production import.
2. Viết + chạy `test_ask_sync_internal_error_no_leak` (xanh trên code hiện tại — global handler phủ sẵn).
3. Xóa module + 3 router test trong CÙNG commit (không chạy suite ở trạng thái trung gian module-deleted/test-còn-sống — F11).
4. Trim `intents.yaml` + `ClassificationResult.pipeline` + payload + conftest:43 + docs.
5. Full suite + no-dead-import + regression gate xanh.
6. Cập nhật docs Phase 1 "deprecated, pending removal" → "removed".

## Success Criteria
- [ ] Module + 6 pipeline files đã xóa; full suite xanh (không ImportError collection — F11).
- [ ] `test_ask_sync_internal_error_no_leak` xanh (vá F8); no-dead-import xanh (gồm conftest+docs — F12).
- [ ] `intents.yaml` còn keywords+search_config; `pipeline` không còn trong response payload (F13).
- [ ] `intent_classifier` + `kb_router` không bị ảnh hưởng.

## Risk Assessment
- ImportError lúc collection làm hỏng cả suite (F11). Mitigation: xóa module+test atomic cùng commit.
- Mất coverage leak sync (F8). Mitigation: test sync-leak xanh trước khi xóa.
- Hiểu sai tầng → thêm try/except thừa vào `_do_retrieval` (F10). Mitigation: chỉ xác nhận global-handler coverage, không sửa `_do_retrieval`.
- Field `pipeline` rò ra API (F13). Mitigation: bỏ khỏi payload cùng lúc trim yaml; grep frontend `static/`+analytics xem có consumer.
