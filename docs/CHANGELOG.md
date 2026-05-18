# Changelog - Lịch Sử Thay Đổi

Tất cả các thay đổi đáng chú ý của dự án được ghi lại trong file này.

---

## [Unreleased]

### Added (May 2026)
- Token budget coefficient unified to 3 chars/token end-to-end; per-passage floor reduced 2000→1000 chars (context-starvation fix).
- Relaxed system prompt for hybrid RAG; fixed frontend regex breaking list rendering (hybrid-rag-fix).
- Institution group `=== HEADER ===` separation in retrieved context for multi-institution answers.
- Condition-line list rendering; DOM-safe term highlighting; citation card preservation with original citation numbers.
- Expanded sparse `thi lại`/`trưởng khoa` queries with negated retake guard and trưởng khoa duty expansion.
- Improved legal reference cleanup from context evidence; `data-citation-ref` inline ref exposure.
- `raw_to_clean_changed` and `clean_to_final_changed` observability flags in streaming debug trace.
- `time_to_first_token` metric with ttft_bucket classification (fast/normal/slow/critical).

### Planned
- Code review audit fixes (TTFT optimization, max_tokens reset, `<think>` stripping, Vietnamese token estimation, dead code removal) — tracked in `plans/260420-0745-code-review-fixes/`.

---

## [2.5.2] - 2026-04-29

### Fixed
- Fixed semantic completeness regression for `khi nào bị thi lại?`: final normalization now restores both Điều 9 retake score conditions when the LLM omits the second one.
- Closed dangling condition intro lines such as `đáp ứng các điều kiện sau [1].` so final answers do not imply a missing child list.
- Fixed starter lecturer answer hallucination where Qwen replaced `hoặc có bằng thạc sĩ trở lên` with vague `hoặc có bản chất tương đương`.
- Stabilized `giảng viên ngạch khởi đầu cần điều kiện gì?` final answers so CNTT, pedagogy certificate, and thạc sĩ alternative conditions are not dropped.
- Tightened `trưởng khoa có nhiệm vụ gì?` scope so answers sourced from `Các khoa giảng viên` no longer repeat personal `Trưởng khoa...` wording in every bullet.
- Fixed web answer display where LLM-copied context source headers appeared as answer bullets; frontend now hides source-only citation lines and renders institution group labels as headings.
- Removed copyable context-compression ellipsis markers from backend prompts so final answers no longer leak `[...]`.
- Fixed streaming final render regression where backend normalization collapsed good streamed multi-level condition answers into semicolon-heavy bullets; frontend now rejects worse final replacements.
- Added very-low-confidence retrieval guard so wrong-KB queries return a not-found response instead of hallucinated answers.
- Hardened Qwen3 RAG answer quality: removed placeholder citations `[n]`/`[n1]`/`[n][1]`/`n [1]`; tightened noisy retrieval for CNTT/ngoại ngữ/thi lại/dự thi queries; preserved streamed answer structure.
- Fixed compact frontend citation/source rendering.

### Validation
- Full pytest: 500 passed, 3 skipped → 495 passed, 2 skipped.
- 10/10 live `/ask/stream` E2E queries passed.
- Browser DOM render and live streaming UI checks passed with 0 render flags.

---

## [2.5.1] - 2025-02-13

### Gemma-4-E2B Model Integration

#### Added

##### Model Support
- **Gemma-4-E2B GGUF** (Q4_K_M format, 2.9GB)
  - Added to `models/model/` directory
  - Inference optimized for Vietnamese legal domain
  - Compatible with existing pipeline (no code changes)

##### Dependency Update
- `llama-cpp-python`: 0.3.16 → 0.3.20
  - Better GGUF format support
  - Improved quantization handling
  - Updated in `requirements.in`

##### Benchmark Script
- **`scripts/benchmark_models.py`** - Added Gemma 4 to MODELS list

#### Technical Details

##### Model Configuration
```python
GGUF_PATH=models/model/gemma-4-E2B-it-Q4_K_M.gguf
CTX_LEN=16384  # Context window size
N_THREADS=8    # CPU threads
```

##### Performance Characteristics
| Aspect | Note |
|--------|------|
| Model Size | 2.9GB (GGUF Q4_K_M) |
| Context | 8192 tokens (fits 16384 window) |
| Inference | CPU-optimized, ~1-2s per query |
| Memory | ~3-4GB runtime with embeddings |

#### Backward Compatibility
- ✅ Default model still Qwen2.5-3B
- ✅ No API changes - model swap is pure configuration
- ✅ Existing queries work with any configured model

---

## [2.5.0-patch1] - 2025-02-09

### Config Unification Refactor & Response Validator

#### Changed

##### `core/config_values.py` - Config Unification
- **Refactor**: Hợp nhất 5 nguồn config thành RAGConfig singleton duy nhất
- Helper functions tách riêng sang `core/config_helpers.py` (DRY)
- Cập nhật config defaults cho production (80GB RAM server)

##### `core/config_helpers.py` (New)
- Extracted DRY helper functions: `safe_int`, `safe_float`, `safe_float_range`, `safe_bool`, `safe_str`, `load_text_file`
- Supports inline comment stripping

#### Added

##### `core/response_validator.py` (New - 175 LOC)
- **`ValidationResult` dataclass** - Kết quả validation
- **`ResponseValidator` class** - Validate LLM responses for quality
  - Citation checking (regex `[N]` pattern)
  - Structured format checking (Vietnamese headers)
  - Hallucination risk assessment
  - "Not found" response detection

##### `tests/test_response_validator.py` (New)
- Unit tests for ResponseValidator

---

## [2.5.0] - 2025-01-14

### RAG v2.5 Release - Major Feature Update

**Version 2.5.0** la ban phat hanh chinh thuc voi 4 tinh nang moi:

| Phase | Feature | Status |
|-------|---------|--------|
| Phase 1 | Prompt Templates | ✅ Done |
| Phase 2 | Conversation Memory | ✅ Done |
| Phase 3 | LangChain Adapter | ✅ Done |
| Phase 4 | Semantic Router | ✅ Done |

**Test Results:** 292 passed, 2 skipped

---

## Migration Guide

### Từ 1.x lên 2.0

#### 1. Import Changes

```python
# Cũ
from index_and_run import format_context_with_token_limit

# Mới
from core.search import format_context_with_token_limit
```

#### 2. Configuration Access

```python
# Cũ
import os
ctx_len = int(os.getenv("CTX_LEN", 16384))

# Mới
from core import get_config
config = get_config()
ctx_len = config.CTX_LEN
```

#### 3. Dependency Access

```python
# Cũ
from index_and_run import hybrid_search, rag_logger

# Mới
from core import get_rag_context
ctx = get_rag_context()
hybrid_search = ctx.hybrid_search
rag_logger = ctx.rag_logger
```

#### 4. Testing

```python
# Thêm reset trong setup
def setup_method(self):
    from core.config_values import RAGConfig
    from core.rag_context import RAGContext
    RAGConfig.reset()
    RAGContext.reset()
```

---

## Tài Liệu Liên Quan

- [CHANGELOG-history.md](./CHANGELOG-history.md) - Lịch sử các phiên bản cũ (v2.5.0-rc2 đến v1.0.0)
