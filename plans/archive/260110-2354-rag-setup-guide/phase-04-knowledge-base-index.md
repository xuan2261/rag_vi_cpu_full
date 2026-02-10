# Phase 04: Knowledge Base & Index

## Context Links
- Parent: [plan.md](plan.md)
- Previous: [Phase 03](phase-03-configuration.md)
- Docs: [INSTALLATION.md](../../docs/INSTALLATION.md#5-chạy-ứng-dụng)

## Overview

| Field | Value |
|-------|-------|
| Date | 2026-01-10 |
| Priority | P1 - Required |
| Effort | 15 min |
| Implementation Status | ⬜ Pending |
| Review Status | ⬜ Pending |

Chuẩn bị Knowledge Base với tài liệu và build FAISS + BM25 index.

## Architecture

```
data/
├── default/              # KB mặc định
│   ├── document1.pdf
│   ├── document2.docx
│   └── document3.txt
├── quy_che/              # KB "quy_che" (optional)
└── huong_dan/            # KB "huong_dan" (optional)

index/
├── default/              # Index cho KB default
│   ├── faiss.index
│   ├── bm25.pkl
│   └── chunks.json
└── ...
```

## Implementation Steps

### Step 1: Create Data Directory
```bash
mkdir -p data/default
```

### Step 2: Add Documents

Copy tài liệu vào thư mục:
```bash
# Copy PDF files
cp /path/to/your/documents/*.pdf data/default/

# Copy Word files
cp /path/to/your/documents/*.docx data/default/

# Copy text files
cp /path/to/your/documents/*.txt data/default/
```

**Supported formats:**
| Format | Extension |
|--------|-----------|
| PDF | `.pdf` |
| Word | `.docx` |
| Text | `.txt` |
| Markdown | `.md` |

### Step 3: Build Index

```bash
# Build index cho KB mặc định
python index_and_run.py --build-index --kb default
```

**Expected output:**
```
[INFO] Loading documents from data/default...
[INFO] Found 15 documents
[INFO] Splitting into chunks (size=1200)...
[INFO] Created 234 chunks
[INFO] Building FAISS index...
[INFO] Building BM25 index...
[INFO] Index saved to index/default/
[INFO] Build complete in 45.2s
```

### Step 4: Verify Index

```bash
# Check index files exist
ls -la index/default/
```

**Expected files:**
- `faiss.index` - Vector index
- `bm25.pkl` - BM25 index
- `chunks.json` - Chunk metadata

### Step 5: (Optional) Build Additional KBs

```bash
# Create another KB
mkdir -p data/quy_che
cp /path/to/quy_che/*.pdf data/quy_che/

# Build its index
python index_and_run.py --build-index --kb quy_che
```

## Todo List

- [ ] Create data/default directory
- [ ] Copy documents into data/default
- [ ] Run build-index command
- [ ] Verify index files created
- [ ] (Optional) Create additional KBs

## Success Criteria

- [ ] At least 1 document in `data/default/`
- [ ] Index files exist in `index/default/`
- [ ] No errors during build process

## Risk Assessment

| Risk | Mitigation |
|------|------------|
| No documents | Add at least 1 PDF/DOCX/TXT file |
| Build fails OOM | Reduce CHUNK_SIZE in .env |
| PDF extraction fails | Ensure PDF has text (not scanned image) |

## Notes

- Build time: ~1-2 min per 100 docs (depends on hardware)
- Each KB needs rebuild after adding new documents
- Empty KB will cause errors at query time

## Next Steps

→ [Phase 05: Run & Verify](phase-05-run-verify.md)
