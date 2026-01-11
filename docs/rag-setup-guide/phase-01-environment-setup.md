# Phase 01: Environment Setup

## Context Links
- Parent: [plan.md](plan.md)
- Docs: [INSTALLATION.md](../../docs/INSTALLATION.md#2-cài-đặt-cơ-bản)

## Overview

| Field | Value |
|-------|-------|
| Date | 2026-01-10 |
| Priority | P1 - Required |
| Effort | 15 min |
| Implementation Status | ⬜ Pending |
| Review Status | ⬜ Pending |

Setup môi trường Python với virtual environment và cài đặt dependencies.

## Requirements

- Python 3.10 hoặc 3.11 (KHÔNG dùng 3.12+)
- pip 22.0+
- Git 2.30+
- Git LFS 3.0+
- RAM 16GB+ recommended

## Implementation Steps

### Step 1: Verify Python Version
```bash
python --version
# Phải là 3.10.x hoặc 3.11.x
```

### Step 2: Clone Repository
```bash
git clone <repository-url>
cd rag_vi_cpu_full
```

### Step 3: Create Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Nếu lỗi ExecutionPolicy:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**Windows (CMD):**
```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

**Linux/macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 4: Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 5: Verify Installation
```bash
python -c "import fastapi; print(f'FastAPI: {fastapi.__version__}')"
python -c "import llama_cpp; print('llama-cpp-python: OK')"
python -c "import faiss; print('FAISS: OK')"
python -c "from sentence_transformers import SentenceTransformer; print('SentenceTransformers: OK')"
```

## Todo List

- [ ] Verify Python version 3.10-3.11
- [ ] Clone repository
- [ ] Create virtual environment
- [ ] Activate venv
- [ ] Install dependencies
- [ ] Verify all packages installed

## Success Criteria

- [ ] Virtual environment activated (prompt shows `.venv`)
- [ ] All 4 verify commands pass without errors
- [ ] No import errors

## Risk Assessment

| Risk | Mitigation |
|------|------------|
| Wrong Python version | Install Python 3.11 from python.org |
| pip install fails | Try `pip install --no-cache-dir -r requirements.txt` |
| llama-cpp build fails | Install cmake: `pip install cmake` |

## Next Steps

→ [Phase 02: Models Download](phase-02-models-download.md)
