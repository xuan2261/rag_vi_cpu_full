# Phase 2: Download Models

**Priority:** High | **Status:** ⚠️ PARTIAL | **Effort:** ~30-60 min (download time)

## Overview

Tải GGUF files cho Gemma 4 E2B và E4B từ HuggingFace. Đặt vào thư mục models chuẩn.

## Key Insights

- GGUF files available từ `unsloth` hoặc `bartowski` trên HuggingFace
- Q4_K_M là quantization tối ưu cho CPU (balance quality/speed/size)
- Có thể tải thêm Q5_K_M nếu muốn chất lượng cao hơn (RAM đủ)

## Related Files

- `models/model/` — thư mục chứa GGUF models
- `core/config_values.py` (line 69: `GGUF_PATH` default)
- `.env` — config model path

## Implementation Steps

1. **Tìm GGUF repos chính xác trên HuggingFace**
   ```bash
   # Search for available GGUF quantizations
   huggingface-cli search gemma-4-E2B GGUF
   huggingface-cli search gemma-4-E4B GGUF
   ```

2. **Download E2B (Q4_K_M)**
   ```bash
   huggingface-cli download unsloth/gemma-4-E2B-it-GGUF \
     --include "gemma-4-E2B-it-Q4_K_M.gguf" \
     --local-dir models/model/
   ```

3. **Download E4B (Q4_K_M)**
   ```bash
   huggingface-cli download unsloth/gemma-4-E4B-it-GGUF \
     --include "gemma-4-E4B-it-Q4_K_M.gguf" \
     --local-dir models/model/
   ```

4. **Verify downloads**
   ```bash
   ls -lh models/model/gemma-4-*.gguf
   # E2B: ~3GB, E4B: ~5GB
   ```

5. **Update .env for testing**
   ```env
   # Test with E2B first (smaller, faster)
   GGUF_PATH=models/model/gemma-4-E2B-it-Q4_K_M.gguf
   ```

## Todo List

- [x] Xác định exact repo names trên HuggingFace — `unsloth/gemma-4-E2B-it-GGUF` confirmed
- [x] Download E2B GGUF (~3GB) — **COMPLETED** 2.9GB downloaded successfully
- [ ] Download E4B GGUF (~5GB) — **SKIPPED** Network timeout after 5 retry attempts, will attempt again later
- [x] Verify file sizes và integrity — E2B verified (2.9GB)
- [x] Update .env với E2B path (test first) — .env configured for E2B testing

## Completion Notes

- **E2B (Gemma 4 E2B):** Successfully downloaded from `unsloth/gemma-4-E2B-it-GGUF`
  - File: `gemma-4-E2B-it-Q4_K_M.gguf`
  - Size: 2.9 GB
  - Integrity: ✅ Verified
  
- **E4B (Gemma 4 E4B):** Download skipped due to network timeouts
  - Attempted 5 times, consistent timeout after ~30% download
  - Recommendation: Retry with manual download or alternative mirror later
  - Not blocking further phases since E2B is available for testing

## Success Criteria

- 2 GGUF files trong `models/model/`
- File sizes hợp lý (E2B ~3GB, E4B ~5GB)
- .env trỏ đến E2B cho initial testing

## Risk

| Risk | Mitigation |
|------|------------|
| GGUF repo name khác dự kiến | Search HuggingFace, check unsloth/bartowski |
| Download interrupted | Dùng `--resume-download` flag |
| Disk space | Cần ~8GB free cho cả 2 models |
