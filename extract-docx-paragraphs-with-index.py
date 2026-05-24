import sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
from docx import Document

DOCX_PATH = Path(__file__).resolve().parent / 'baocaothuyetminh' / 'BaoCaoThuyetMinh_HVHQ_RAG_Xuan_NoiDung_2026.docx'
doc = Document(str(DOCX_PATH))
for i, para in enumerate(doc.paragraphs):
    if para.text.strip():
        print(f'[{i}] {para.text}')
