# Tester Agent Memory

## Project: rag_vi_cpu_full

### Test Environment
- Python: 3.11.5, pytest 9.0.2
- Venv: `d:\NCKH_2025\rag_vi_cpu_full\.venv\Scripts\python.exe`
- Test dir: `d:\NCKH_2025\rag_vi_cpu_full\tests\`
- Run cmd (Windows): `powershell -Command "& 'd:\NCKH_2025\rag_vi_cpu_full\.venv\Scripts\python.exe' -m pytest 'd:\NCKH_2025\rag_vi_cpu_full\tests\' -v --tb=short 2>&1 | Out-String"`
- Direct bash path invocation fails on this Windows env; must use `powershell -Command` wrapper

### Test Suite Stats (2026-02-08)
- 16 test files, 308 collected, 306 passed, 2 skipped, 0 failed
- Execution time: ~2.5s
- Skipped: 2 LangChain integration tests (optional dependency not installed)

### Key Modules Covered
- ask_validation, compliance, config_values, conversation_memory
- crag_evaluation, intent_classifier, langchain_adapter, legal_graph
- prompt_manager, rag_context, response_validator, retrieval
- role_rank, rrf_fusion, search, semantic_router

### Windows Bash Gotcha
- Direct `d:\...\python.exe -m pytest` fails with "command not found" in bash
- Must wrap with `powershell -Command "& '...' ..."` or `cmd /c` (cmd sometimes swallows output)
- PowerShell wrapper with `Out-String` is most reliable for capturing output
