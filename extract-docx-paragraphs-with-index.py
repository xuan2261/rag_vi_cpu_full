import sys
sys.stdout.reconfigure(encoding='utf-8')
from docx import Document

doc = Document(r'D:\NCKH_2025\rag_vi_cpu_full\baocaothuyetminh\BaoCaoThuyetMinh_HVHQ_RAG_Xuan_NoiDung_2026.docx')
for i, para in enumerate(doc.paragraphs):
    if para.text.strip():
        print(f'[{i}] {para.text}')
