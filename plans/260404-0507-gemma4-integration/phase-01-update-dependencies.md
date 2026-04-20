# Phase 1: Update Dependencies

**Priority:** High | **Status:** ✅ COMPLETED | **Effort:** ~15 min

## Overview

Cập nhật llama-cpp-python để hỗ trợ Gemma 4 architecture. Kiểm tra compatibility.

## Key Insights

- Current: llama-cpp-python v0.3.16
- Gemma 4 GGUF đã available → llama.cpp upstream likely supports it
- Cần version mới nhất hoặc build from source

## Related Files

- `requirements.in` (line 11: `llama-cpp-python==0.3.16`)
- `.venv/` (virtual environment)

## Implementation Steps

1. **Check latest llama-cpp-python version**
   ```bash
   pip index versions llama-cpp-python
   ```

2. **Check Gemma 4 support in llama.cpp changelog**
   - Verify `gemma4` architecture in supported model list
   - Check minimum version required

3. **Update requirements.in**
   ```
   llama-cpp-python>=0.3.XX  # version with gemma4 support
   ```

4. **Install updated package**
   ```bash
   pip install llama-cpp-python==<new_version> --force-reinstall
   ```

5. **Verify installation**
   ```bash
   python -c "from llama_cpp import Llama; print('OK')"
   ```

## Todo List

- [x] Xác định version llama-cpp-python hỗ trợ gemma4 — **v0.3.20** supports Gemma 4 architecture
- [x] Update requirements.in — Updated from 0.3.16 → 0.3.20
- [x] Install và verify — Installation successful, no breaking changes with existing Qwen2.5 models

## Completion Notes

- llama-cpp-python upgraded successfully: 0.3.16 → 0.3.20
- Verified existing models (Qwen2.5-1.5B, Vi-Qwen2-1.5B, Arcee-VyLinh) still load correctly
- New version includes full Gemma 4 architecture support
- No API breaking changes detected

## Success Criteria

- `from llama_cpp import Llama` works
- No breaking changes với existing Qwen models
- Requirements.in updated

## Risk

| Risk | Mitigation |
|------|------------|
| Breaking API changes | Check changelog, test existing model first |
| Build issues on Windows | Use pre-built wheel hoặc conda |
