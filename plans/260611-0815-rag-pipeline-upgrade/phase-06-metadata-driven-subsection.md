---
phase: 6
title: "Config-Driven Subsection Selection"
status: pending
priority: P2
effort: "0.5d"
dependencies: [2]
---

# Phase 6: Config-Driven Subsection Selection (corpus-robust)

## Overview
`core/search.py` chứa heuristic hard-code theo corpus HVHQ (`_select_relevant_subsection:165`, `_should_skip_for_query:220`, `_strip_pham_chat_section:47`) — match chuỗi tiếng Việt cứng. Vì corpus SẼ mở rộng (Q5), externalize bộ rule query→section ra config + flag rollback, để thêm domain không phải sửa code.

## Requirements
- Functional: chuyển bộ rule if-else (cntt/ngoại ngữ/giảng viên/trưởng khoa/thi lại...) ra `config/subsection_rules.yaml` (mapping query-pattern → section-pattern), `search.py` đọc rule từ config.
- Functional: flag config bật/tắt cơ chế mới (A/B + rollback tức thì) — KHÔNG sửa in-place không-flag (red-team F3: bộ chọn subsection in-place không flag sẽ trả sai âm thầm).
- Non-functional: accuracy HVHQ ≥ baseline; thêm domain mới chỉ cần thêm rule YAML, không sửa `search.py`.
- Constraint: **KHÔNG** đi hướng metadata-driven (a) — metadata index chỉ tới article-level (`core/chunking.py:329-348`), KHÔNG có section-marker dưới-điều mà heuristic cần (red-team F3/F4). Hướng (a) sẽ phải re-chunk toàn corpus → ngoài scope phase này.

## TDD: Tests First
1. Contract test: port mọi case hiện `_select_relevant_subsection`/`_should_skip_for_query` xử lý đúng → cơ chế config-driven cho kết quả TƯƠNG ĐƯƠNG (khóa hành vi).
2. Test robust: thêm rule cho 1 "domain" giả qua YAML → cơ chế chọn đúng mà không sửa code.
3. Test flag: flag TẮT → hành vi = heuristic cũ (rollback path).
4. Regression gate accuracy ≥ baseline (qua `_do_retrieval`).

## Architecture
`config/subsection_rules.yaml`: list rule `{query_match: [...], section_pattern: "...", action: keep|skip}`. `search.py` load rule (hot-reload tùy chọn theo `prompt_manager` pattern), thay if-else cứng bằng vòng lặp rule. Flag `SUBSECTION_RULES_ENABLED` trong `RAGConfig`; tắt → fallback hàm cũ giữ nguyên.

## Related Code Files
- Create: `config/subsection_rules.yaml`
- Modify: `core/search.py:47,165,220` (đọc rule từ config, sau flag)
- Modify: `core/config_values.py` (flag `SUBSECTION_RULES_ENABLED`)
- Read: `core/chunking.py:329-348` (xác nhận metadata article-level — biện minh hướng b), `tests/test_search*.py`, `tests/test_retrieval.py`

## Implementation Steps
1. Liệt kê toàn bộ rule cứng hiện tại trong `search.py` (cntt/ngoại ngữ/giảng viên/học viên/trưởng khoa/thi lại/exam-eligibility).
2. Port test hành vi cũ thành contract tests.
3. Thiết kế `subsection_rules.yaml`; cài loader + vòng lặp rule sau flag.
4. Thêm flag; flag TẮT = hàm cũ.
5. Test robust domain giả + regression gate.

## Success Criteria
- [ ] Rule externalize ra YAML; `search.py` đọc từ config sau flag.
- [ ] Accuracy HVHQ ≥ baseline (contract tests xanh).
- [ ] Thêm domain = thêm rule YAML, không sửa `search.py` (test robust xanh).
- [ ] Flag TẮT → hành vi cũ (rollback path xanh).

## Risk Assessment
- Externalize không giảm brittleness thật (vẫn match chuỗi, chỉ chuyển chỗ). Mitigation: chấp nhận — mục tiêu là "thêm domain không sửa code" + có flag, KHÔNG hứa robust hoàn toàn. Robust mức metadata cần re-chunk (phase riêng tương lai).
- Regress khi chuyển cơ chế. Mitigation: contract test khóa hành vi + flag rollback.
