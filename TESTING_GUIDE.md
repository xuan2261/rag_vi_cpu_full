# Testing Guide - RAG Vietnamese System

## Tổng quan

Hệ thống có **66 unit tests** covering 3 areas chính:
- Role-Rank Detection (24 tests)
- Prompt Compliance (22 tests)  
- Retrieval & Filtering (20 tests)

---

## Chạy Tests

### Cài đặt pytest

```bash
# Activate virtual environment
source .venv/bin/activate  # Linux/macOS
.venv\Scripts\activate      # Windows

# Cài pytest
pip install pytest
```

### Chạy tất cả tests

```bash
python -m pytest tests/ -v
```

### Chạy từng test suite

```bash
# Role-rank detection
python -m pytest tests/test_role_rank.py -v

# Prompt compliance
python -m pytest tests/test_compliance.py -v

# Retrieval/filtering
python -m pytest tests/test_retrieval.py -v
```

### Chạy với output ngắn gọn

```bash
python -m pytest tests/ --tb=short
```

### Chạy test cụ thể

```bash
# Chạy 1 test class
python -m pytest tests/test_role_rank.py::TestRoleRankDetection -v

# Chạy 1 test function
python -m pytest tests/test_role_rank.py::TestRoleRankDetection::test_no_confusion_cao_cap_vs_chinh -v
```

---

## Test Suites

### 1. test_role_rank.py (24 tests)

**Mục đích**: Đảm bảo phân biệt chính xác giữa các chức danh

**Critical Tests**:
- `test_no_confusion_cao_cap_vs_chinh`: QUAN TRỌNG - đảm bảo "cao cấp" không bị nhầm với "chính"
- `test_article_title_takes_precedence`: Title điều khoản được ưu tiên

**Test Classes**:
```
TestRoleRankDetection
├── test_detect_giang_vien_cao_cap_explicit
├── test_detect_giang_vien_cao_cap_lowercase
├── test_detect_giang_vien_cao_cap_hang_1
├── test_detect_giao_vien_cao_cap
├── test_detect_giang_vien_chinh_explicit
├── test_detect_giang_vien_chinh_lowercase
├── test_detect_giang_vien_chinh_hang_2
├── test_detect_giao_vien_chinh
├── test_no_confusion_cao_cap_vs_chinh      # CRITICAL
├── test_no_confusion_in_mixed_document
├── test_article_title_takes_precedence
├── test_detect_nghien_cuu_vien_cao_cap
├── test_detect_nghien_cuu_vien_chinh
├── test_detect_ky_su_cao_cap
├── test_detect_ky_su_chinh
├── test_fallback_to_khac_when_no_match
├── test_empty_text
└── test_only_role_no_rank

TestRoleDetection
├── test_detect_giang_vien_role
├── test_detect_nghien_cuu_role
├── test_detect_ky_su_role
└── test_phu_luc_iii_is_giang_vien

TestExactPatterns
├── test_patterns_exist_for_all_role_ranks
└── test_cao_cap_patterns_before_chinh
```

---

### 2. test_compliance.py (22 tests)

**Mục đích**: Đảm bảo response tuân thủ prompt guidelines

**Critical Tests**:
- `test_preserve_bullet_point_newlines`: Bullet points phải xuống dòng
- `test_remove_toi_se_prefix`: Loại bỏ meta-text

**Test Classes**:
```
TestMetaTextRemoval
├── test_remove_toi_se_prefix
├── test_remove_toi_co_the_prefix
├── test_remove_duoi_day_la_prefix
├── test_remove_hy_vong_suffix
├── test_remove_neu_ban_can_suffix
└── test_keep_actual_content

TestCodeBlockRemoval
├── test_remove_fenced_code_block
└── test_remove_inline_code

TestWordLimit
├── test_long_response_truncated
└── test_short_response_unchanged

TestTermCorrections
├── test_correct_thoi_gach_dau_dong
├── test_correct_kinh_nghiem_gach_dau_dong
└── test_correct_bang_gach_dau_dong

TestNewlinePreservation                    # CRITICAL
├── test_preserve_bullet_point_newlines
├── test_force_newline_before_bullet
├── test_preserve_paragraph_breaks
└── test_collapse_excessive_newlines

TestWhitespaceNormalization
├── test_collapse_multiple_spaces
└── test_strip_line_whitespace

TestEmptyInput
├── test_empty_string
└── test_whitespace_only

TestExcessiveFormatting
└── test_reduce_excessive_asterisks
```

---

### 3. test_retrieval.py (20 tests)

**Mục đích**: Đảm bảo retrieval và filtering hoạt động đúng

**Critical Tests**:
- `test_filter_keeps_matching_role_rank`: Chỉ giữ context đúng role-rank
- `test_filter_removes_wrong_rank`: Loại bỏ context sai rank

**Test Classes**:
```
TestQueryIntentDetection
├── test_detect_giang_vien_chinh_query
├── test_detect_giang_vien_cao_cap_query
└── test_detect_nghien_cuu_vien_query

TestContextFiltering
├── test_filter_keeps_matching_role_rank
├── test_filter_removes_wrong_rank
└── test_filter_uses_article_title_fallback

TestScoreAdjustment
├── test_perfect_match_gets_boost
├── test_wrong_rank_gets_penalty
└── test_role_match_partial_boost

TestFetch2xOptimization
├── test_fetch_2x_allows_filtering
└── test_minimum_results_after_filter

TestHybridSearchScoring
├── test_faiss_bm25_combination
└── test_reranker_override

TestArticleTitleExtraction
├── test_extract_from_article_title_field
├── test_fallback_to_article_full
├── test_fallback_to_text_first_line
└── test_article_number_only_is_not_title

TestEdgeCases
├── test_empty_context_list
├── test_all_items_filtered_out
└── test_missing_metadata
```

---

## Thêm Tests Mới

### Template

```python
# tests/test_new_feature.py
"""
Test description
"""
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.legal_utils import some_function


class TestNewFeature:
    """Test suite for new feature"""

    def test_basic_case(self):
        """Test basic functionality"""
        result = some_function("input")
        assert result == "expected"

    def test_edge_case(self):
        """Test edge case"""
        result = some_function("")
        assert result is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
```

### Best Practices

1. **Naming**: `test_<what>_<expected_behavior>`
2. **Docstrings**: Mô tả ngắn gọn mục đích test
3. **Assertions**: Sử dụng message rõ ràng
   ```python
   assert role == "giang_vien", f"Expected giang_vien, got {role}"
   ```
4. **Independence**: Mỗi test phải độc lập
5. **Critical tests**: Đánh dấu với comment `# CRITICAL`

---

## CI/CD Integration

### GitHub Actions (example)

```yaml
# .github/workflows/test.yml
name: Tests
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - run: pip install pytest
      - run: python -m pytest tests/ -v
```

---

## Troubleshooting Tests

### Import Errors

```bash
# Đảm bảo đang ở thư mục gốc
cd rag_vi_cpu_full
python -m pytest tests/ -v
```

### Test Failures

1. Check test output để xem assertion failed
2. Run với `-v --tb=long` để xem full traceback
3. Kiểm tra code đã được update chưa

### Slow Tests

```bash
# Chạy parallel (cần pytest-xdist)
pip install pytest-xdist
python -m pytest tests/ -n auto
```
