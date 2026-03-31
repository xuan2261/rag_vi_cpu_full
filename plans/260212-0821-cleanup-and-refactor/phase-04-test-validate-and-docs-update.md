# Phase 4: Test, Validate & Docs Update

## Overview
- **Priority:** P1
- **Status:** Pending
- **Effort:** 1h
- **Risk:** Low

## Context
- Sau Phase 1-3, cần validate toàn bộ hệ thống
- Update docs phản ánh cấu trúc mới

## Implementation Steps

### Step 1: Full test suite (15 phút)
```bash
pytest tests/ -v --tb=short
```
Kỳ vọng: 311+ tests pass.

### Step 2: Manual validation (15 phút)

1. **Server startup**
```bash
python index_and_run.py
```

2. **Health check**
```
GET /api/v1/health → 200 OK
GET /api/v1/health/ready → 200 OK
```

3. **Ask endpoint (sync)**
```
POST /ask {"question": "test", "kb": "default"}
→ response with answer + sources
```

4. **Ask endpoint (stream)**
```
POST /ask/stream {"question": "test", "kb": "default"}
→ SSE stream with tokens
```

5. **Other endpoints**
```
GET /kbs → list of KBs
GET /api/analytics/overview → analytics data
GET /prompts → prompt templates list
```

### Step 3: LOC verification (5 phút)

Verify file sizes sau refactor:
```bash
# Expected results:
wc -l index_and_run.py           # ≤ 300
wc -l core/app_factory.py        # ≤ 200
wc -l core/model_initializer.py  # ≤ 200
wc -l core/pipeline_executor.py  # ≤ 200
wc -l routes/ask.py              # ≤ 400
wc -l routes/ask_pipeline_handler.py   # ≤ 300
wc -l routes/ask_streaming_handler.py  # ≤ 200
```

### Step 4: Update docs (20 phút)

**Files to update:**

1. **docs/codebase-summary.md** — thêm 5 modules mới:
   - `core/app_factory.py`
   - `core/model_initializer.py`
   - `core/pipeline_executor.py`
   - `routes/ask_pipeline_handler.py`
   - `routes/ask_streaming_handler.py`
   - Xóa 9 dead files khỏi listing
   - Update LOC counts

2. **docs/system-architecture.md** — update component diagram:
   - Entry point section: reflect slim index_and_run.py
   - Thêm app_factory, model_initializer, pipeline_executor
   - Update routes section

3. **CLAUDE.md** (project root) — update architecture overview nếu cần

4. **README.md** — update cấu trúc dự án section

### Step 5: Verify dead code removal (5 phút)

```bash
# Confirm root is clean
ls *.py  # Should only show: index_and_run.py, app_config.py, kb_manager.py,
         # rag_debugger.py, rag_logger.py, model_performance_tracker.py

# Confirm archive
ls _archive/  # Should contain 9 archived files + previous archive files
```

## Todo List

- [ ] pytest tests/ -v → all 311+ pass
- [ ] Manual: server startup thành công
- [ ] Manual: /ask sync endpoint OK
- [ ] Manual: /ask/stream SSE endpoint OK
- [ ] Manual: /api/v1/health OK
- [ ] Verify LOC targets met
- [ ] Update docs/codebase-summary.md
- [ ] Update docs/system-architecture.md
- [ ] Update README.md cấu trúc dự án
- [ ] Verify root directory clean

## Success Criteria

- 311+ tests pass, 0 failures
- Server starts + all endpoints work
- All LOC targets met
- Docs reflect new structure
- Root directory clean (6 .py files only)
- No behavior changes from user perspective

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| Docs outdated | Low | Update immediately after code changes |
| Missed endpoint | Medium | Manual test each category |
