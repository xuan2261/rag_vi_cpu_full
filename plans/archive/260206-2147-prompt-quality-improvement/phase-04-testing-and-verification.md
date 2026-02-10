# Phase 4: Testing and Verification

**Status:** pending | **Effort:** 0.5 day | **Priority:** High

---

## Overview

Kiểm tra toàn diện các thay đổi:
- Unit tests cho templates
- Manual testing với sample queries
- Verify hot-reload functionality
- Compare output quality before/after

---

## Test Queries

### General Queries (qa_default)

```
1. "Điều kiện nghỉ phép của sĩ quan là gì?"
2. "Học viện Hải quân được thành lập năm nào?"
3. "Quy trình đăng ký học tập như thế nào?"
```

### Legal Queries (qa_legal)

```
1. "Điều 15 Luật Sĩ quan quy định gì?"
2. "Hình phạt cho vi phạm kỷ luật là gì?"
3. "Nghị định nào quy định về chế độ phụ cấp?"
```

### Technical Queries (qa_technical)

```
1. "Quy trình bảo trì động cơ tàu như thế nào?"
2. "Thông số kỹ thuật của radar hàng hải?"
3. "Cách vận hành hệ thống neo tàu?"
```

### Comparison Queries (qa_comparison)

```
1. "So sánh quyền lợi của sĩ quan cấp úy và cấp tá?"
2. "Khác nhau giữa Điều 10 và Điều 11?"
```

### Edge Cases

```
1. "Thời tiết hôm nay thế nào?" (ngoài phạm vi → expect "không tìm thấy")
2. "ABC XYZ ??? !!!" (query vô nghĩa)
3. "" (empty query → validation error)
```

---

## Verification Checklist

### 1. YAML Validation

```bash
# Check syntax
python -c "import yaml; yaml.safe_load(open('prompts/templates.yaml'))"
```

### 2. Hot-Reload Test

```bash
# Reload templates
curl -X POST http://localhost:8686/prompts/reload

# Expected: {"status": "reloaded", "current_count": 8, ...}
```

### 3. Template List

```bash
curl http://localhost:8686/prompts

# Verify all 8 templates present with new descriptions
```

### 4. Functional Tests

```bash
# Run existing tests
pytest tests/ -v -k "prompt"

# Run new validator tests
pytest tests/test_response_validator.py -v
```

### 5. Manual Testing

For each test query:
1. Send request via UI or curl
2. Check response has structured format
3. Check citations present
4. Check no hallucination indicators
5. Record quality score (1-5)

---

## Quality Comparison Template

| Query | Before (v1) | After (v2) | Improvement |
|-------|-------------|------------|-------------|
| Query 1 | Has citations: ❌ | Has citations: ✅ | +1 |
| Query 2 | Format: Poor | Format: Good | +2 |
| ... | ... | ... | ... |

---

## Todo Checklist

- [ ] Verify YAML syntax valid
- [ ] Test hot-reload works
- [ ] Run all unit tests
- [ ] Manual test qa_default (3 queries)
- [ ] Manual test qa_legal (3 queries)
- [ ] Manual test qa_technical (3 queries)
- [ ] Manual test qa_comparison (2 queries)
- [ ] Test edge cases (3 queries)
- [ ] Document quality improvements

---

## Success Criteria

- [ ] All YAML syntax valid
- [ ] Hot-reload functional
- [ ] All unit tests pass
- [ ] Manual tests show improvement in:
  - Citation presence
  - Format consistency
  - Hallucination reduction
- [ ] No regressions in existing functionality

---

## Rollback Procedure

If issues found:

```bash
# 1. Restore backup
cp prompts/templates.yaml.backup prompts/templates.yaml

# 2. Reload
curl -X POST http://localhost:8686/prompts/reload

# 3. Verify
curl http://localhost:8686/prompts
```

---

## Sign-Off

After successful testing:

- [ ] All phases complete
- [ ] Quality metrics improved
- [ ] No regressions
- [ ] Ready for production use
