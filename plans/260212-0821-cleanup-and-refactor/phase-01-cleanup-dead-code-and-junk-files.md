# Phase 1: Cleanup Dead Code & Junk Files

## Overview
- **Priority:** P1
- **Status:** Pending
- **Effort:** 1h
- **Risk:** Low — chỉ xóa/di chuyển file không ai import

## Context
- [Brainstorm Analysis](../reports/brainstormer-260212-0813-comprehensive-project-analysis.md)
- Import graph xác nhận 8 root files KHÔNG được import bởi bất kỳ module nào

## Key Insights

Import grep kết quả:
- `analytics.py` (root) — 0 imports
- `batch_processor.py` — 0 imports
- `conversation_memory.py` (root) — 0 imports (trùng `core/conversation_memory.py`)
- `deduplication.py` — 0 imports
- `enhanced_features.py` — 0 imports
- `metadata_enhancer.py` — 0 imports
- `server_integration.py` — 0 imports
- `streaming_handler.py` — 0 imports
- `streaming_llama.py` — tự import chính nó (circular bug)

5 root files **ĐANG DÙNG** (giữ nguyên):
- `app_config.py` → imported by `index_and_run.py`
- `kb_manager.py` → imported by `index_and_run.py`
- `rag_debugger.py` → imported by `index_and_run.py`
- `rag_logger.py` → imported by `index_and_run.py`, `app_config.py`, `kb_manager.py`
- `model_performance_tracker.py` → imported by `index_and_run.py`, `routes/ask.py`

## Related Code Files

### Files to DELETE (junk/stubs)
| File | Reason |
|------|--------|
| `nul` | File rỗng 0 byte, lỗi Windows |
| `" - Copy.env"` | Bản sao .env với khoảng trắng |
| `tools/pdf_to_txt.py` | Stub 1 dòng |
| `tools/ocr_stub.txt` | Stub text |
| `debug/` | Thư mục rỗng |

### Files to MOVE → `_archive/`
| File | LOC | Reason |
|------|-----|--------|
| `analytics.py` | 463 | Dead code, trùng `routes/analytics.py` |
| `batch_processor.py` | 404 | Dead code |
| `conversation_memory.py` | 486 | Dead code, trùng `core/conversation_memory.py` |
| `deduplication.py` | 414 | Dead code |
| `enhanced_features.py` | 530 | Dead code |
| `metadata_enhancer.py` | 387 | Dead code |
| `server_integration.py` | 407 | Dead code |
| `streaming_handler.py` | 261 | Dead code |
| `streaming_llama.py` | 233 | Dead code + circular import bug |

### Files to ADD to .gitignore
| Pattern | Reason |
|---------|--------|
| `.coverage` | pytest coverage artifact |
| `*.backup` | Backup files |
| `node_modules/` | Kiểm tra nếu chưa có |
| `model_performance.json` | Runtime data 1.6MB |

## Implementation Steps

### Step 1: Xác nhận dynamic imports (2 phút)
```bash
# Kiểm tra exec/importlib/eval patterns cho dead files
grep -rn "importlib\|exec\|__import__\|eval" *.py | grep -i "analytics\|batch_processor\|conversation_memory\|deduplication\|enhanced_features\|metadata_enhancer\|server_integration\|streaming"
```
Nếu tìm thấy dynamic import → KHÔNG archive file đó.

### Step 2: Xóa file rác (2 phút)
```bash
rm -f nul
rm -f " - Copy.env"
rm -f tools/pdf_to_txt.py
rm -f tools/ocr_stub.txt
rmdir debug/     # chỉ nếu rỗng
rmdir tools/     # chỉ nếu rỗng sau khi xóa stubs
```

### Step 3: Archive dead code (5 phút)
```bash
# Di chuyển 9 dead files vào _archive/
mv analytics.py _archive/
mv batch_processor.py _archive/
mv conversation_memory.py _archive/
mv deduplication.py _archive/
mv enhanced_features.py _archive/
mv metadata_enhancer.py _archive/
mv server_integration.py _archive/
mv streaming_handler.py _archive/
mv streaming_llama.py _archive/
```

### Step 4: Update .gitignore (3 phút)
Thêm patterns nếu chưa có:
```
.coverage
*.backup
node_modules/
model_performance.json
```

### Step 5: Xóa backup file (1 phút)
```bash
rm -f prompts/templates.yaml.backup
```

### Step 6: Chạy tests (10 phút)
```bash
pytest tests/ -v
```
Kỳ vọng: 311+ tests pass, 0 failures.

## Todo List

- [ ] Grep dynamic imports (exec/importlib) cho 8 dead files
- [ ] Xóa file rác: nul, copy.env, tools stubs
- [ ] Di chuyển 9 dead files vào _archive/
- [ ] Update .gitignore
- [ ] Xóa templates.yaml.backup
- [ ] Chạy pytest — xác nhận all pass

## Success Criteria

- 0 dead .py files ở root (chỉ còn 5 active files + index_and_run.py)
- Không có file rác (nul, copy.env, stubs)
- .gitignore updated
- `pytest tests/ -v` → 100% pass
- Root directory sạch sẽ

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| File bị xóa nhầm (vẫn cần) | Medium | Grep dynamic imports trước. File đã archive vẫn khôi phục được từ git history hoặc _archive/ |
| Tests fail | Low | Chỉ di chuyển file không ai import — không ảnh hưởng |

## Next Steps

- Phase 2: Tách `index_and_run.py` god file
