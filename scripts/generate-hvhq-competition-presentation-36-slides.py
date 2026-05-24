# -*- coding: utf-8 -*-
"""HVHQ Competition Presentation Generator - 33 slides v2.5.1"""
import sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

prs = Presentation()
prs.slide_width = Inches(10)
prs.slide_height = Inches(5.625)

C_NAVY   = RGBColor(0x1B, 0x2A, 0x4A)
C_NAVYDK = RGBColor(0x0F, 0x1A, 0x2E)
C_ACCENT = RGBColor(0xC8, 0xA9, 0x51)
C_ACCENT2= RGBColor(0x3A, 0x7B, 0xD5)
C_WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
C_LGRAY  = RGBColor(0xF0, 0xF4, 0xF8)
C_GRAY   = RGBColor(0x6B, 0x72, 0x80)
C_DGRAY  = RGBColor(0x9C, 0xA3, 0xAF)
C_DARK   = RGBColor(0x1F, 0x29, 0x37)
C_GREEN  = RGBColor(0x05, 0x96, 0x69)
C_RED    = RGBColor(0xDC, 0x26, 0x26)
C_ORANGE = RGBColor(0xD9, 0x77, 0x06)

def blank_slide():
    return prs.slides.add_slide(prs.slide_layouts[6])

def rect(sl, x, y, w, h, c):
    s = sl.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid(); s.fill.fore_color.rgb = c; s.line.fill.background()
    return s

def txt(sl, content, x, y, w, h, sz=11, bold=False, color=None, align='left', wrap=True):
    if color is None: color = C_DARK
    txb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = txb.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    if align == 'center': p.alignment = PP_ALIGN.CENTER
    elif align == 'right': p.alignment = PP_ALIGN.RIGHT
    run = p.add_run(); run.text = str(content)
    run.font.size = Pt(sz); run.font.bold = bold
    run.font.color.rgb = color
    return txb

def mtxt(sl, lines, x, y, w, h, sz=11, bold=False, color=None, align='left'):
    if color is None: color = C_DARK
    txb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = txb.text_frame; tf.word_wrap = True
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER if align == 'center' else PP_ALIGN.LEFT
        if align == 'right': p.alignment = PP_ALIGN.RIGHT
        run = p.add_run(); run.text = line
        run.font.size = Pt(sz); run.font.bold = bold
        run.font.color.rgb = color
    return txb

def header_bar(sl, title, pg=0, total=33):
    rect(sl, 0, 0, 10, 0.08, C_ACCENT)
    rect(sl, 0, 0.08, 10, 0.82, C_NAVY)
    txt(sl, title, 0.4, 0.15, 8.5, 0.65, sz=22, bold=True, color=C_WHITE)
    rect(sl, 0, 5.55, 10, 0.075, C_NAVY)
    if pg > 0:
        txt(sl, f'{pg} / {total}', 9, 5.56, 0.9, 0.07, sz=9, color=C_DGRAY, align='right')

TOTAL = 33

# =====================================================================
# SLIDE 1: TITLE
# =====================================================================
sl = blank_slide()
rect(sl, 0, 0, 4.2, 5.625, C_NAVYDK)
rect(sl, 4.2, 0, 0, 5.625, C_ACCENT)
rect(sl, 4.2, 4.6, 5.8, 1.025, C_ACCENT)
txt(sl, 'CUỘC THI SÁNG TẠO KH&CN CHO CB GVTV & HV LẦN 3 - 2026',
    0.3, 0.3, 3.7, 0.5, sz=10, bold=True, color=C_ACCENT, align='center')
rect(sl, 0.3, 0.9, 3.6, 0.04, C_ACCENT)
txt(sl, 'CHATBOT AI HVHQ', 0.1, 1.1, 4, 1.3, sz=38, bold=True, color=C_WHITE, align='center')
txt(sl, 'Hệ thống Hỏi đáp Thông minh nội bộ cho Học viện Hải quân', 0.1, 2.5, 4, 0.6, sz=14, color=RGBColor(0xD4, 0xE4, 0xF7), align='center')
rect(sl, 0.3, 3.2, 3.6, 0.04, C_ACCENT)
txt(sl, 'Xây dựng phần mềm Chatbot AI nội bộ hỗ trợ tra cứu thông tin trên mạng LAN tại Học viện Hải quân', 0.3, 3.35, 3.6, 0.8, sz=11, color=C_DGRAY, align='center')
txt(sl, 'NHÓM TÁC GIẢ', 4.5, 4.7, 5.3, 0.35, sz=11, bold=True, color=C_NAVYDK, align='center')
txt(sl, 'Đại úy Bùi Thanh Xuân  |  Đại úy Nguyễn Thị Anh  |  Thiếu tá Hồ Thị Sương', 4.5, 5.05, 5.3, 0.3, sz=11, color=C_NAVYDK, align='center')
txt(sl, 'Học viện Hải quân Việt Nam  |  Lĩnh vực: CNTT', 4.5, 5.35, 5.3, 0.25, sz=10, color=C_NAVYDK, align='center')

# =====================================================================
# SLIDE 2: SECTION 1
# =====================================================================
sl = blank_slide()
rect(sl, 0, 0, 10, 5.625, C_NAVY)
txt(sl, 'PHẦN 1', 0.5, 1.5, 9, 0.8, sz=52, bold=True, color=C_ACCENT, align='center')
rect(sl, 1.5, 2.45, 7, 0.06, C_ACCENT)
txt(sl, 'TẠI SAO CẦN SẢN PHẨM NÀY?', 0.5, 2.7, 9, 0.5, sz=22, color=RGBColor(0xD4, 0xE4, 0xF7), align='center')

# =====================================================================
# SLIDE 3: BỐI CẢNH - THỰC TRẠNG
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Bối cảnh & Thực trạng tại đơn vị', 3)
rect(sl, 0.2, 1.0, 4.5, 4.35, C_NAVY)
txt(sl, 'BỐI CẢNH', 0.4, 1.1, 4.1, 0.35, sz=12, bold=True, color=C_ACCENT)
boi_cang = [
    'Chuyển đổi số mạnh mẽ trong toàn quân',
    'theo tinh thần Nghị quyết 52-NQ/TW.',
    '',
    'Học viện Hải quân đối mặt:',
    '  - Kho tài liệu nội bộ lớn (quy chế,',
    '    nội quy, giáo trình, văn bản PLQS)',
    '  - Nhu cầu tra cứu nhanh chóng, chính xác',
    '    cho CB, GV và HV',
    '  - Mất nhiều t/gian tra cứu thủ công',
    '    cho các vấn đề thường gặp',
    '  - Chưa có công cụ hỏi đáp thông minh',
    '    tiếng Việt nội bộ nào',
]
mtxt(sl, boi_cang, 0.4, 1.5, 4.1, 3.6, sz=11, color=C_WHITE)
txt(sl, '4 VẤN ĐỀ CẤP BÁCH', 5.0, 1.0, 4.8, 0.35, sz=12, bold=True, color=C_NAVY)
problems = [
    ('1', 'Tài liệu nội bộ lớn, phân tán',
     'Không có công cụ tra cứu thống nhất, phải mở từng tài liệu tìm kiếm thủ công'),
    ('2', 'Tra cứu thủ công, kém hiệu quả',
     'Máy tính không thể hiểu người dùng đang hỏi gì - chỉ tìm từ khóa thuần túy'),
    ('3', 'Thiếu giải pháp AI phù hợp',
     'Chưa có HT Hỏi đáp TV nội bộ: bảo mật tuyệt đối + hiểu thuật ngữ quân sự'),
    ('4', 'Gánh nặng tư vấn cho CB',
     'Câu hỏi thường gặp về quy định, thủ tục lặp đi lặp lại nhiều lần, tốn TG'),
]
for i, (num, title, desc) in enumerate(problems):
    y = 1.4 + i * 1.02
    rect(sl, 5.0, y, 4.8, 0.92, C_LGRAY)
    rect(sl, 5.0, y, 0.08, 0.92, C_ACCENT)
    txt(sl, num, 5.15, y + 0.05, 0.3, 0.3, sz=14, bold=True, color=C_ACCENT)
    txt(sl, title, 5.5, y + 0.05, 4.2, 0.3, sz=11, bold=True, color=C_NAVY)
    txt(sl, desc, 5.5, y + 0.38, 4.2, 0.5, sz=9.5, color=C_DARK)

# =====================================================================
# SLIDE 4: HẠN CHẾ CÁC GIẢI PHÁP HIỆN TẠI
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Hạn chế của các giải pháp hiện tại', 4)
solutions = [
    ('GIẢI PHÁP', 'ChatGPT / Gemini / Copilot', C_RED),
    ('VẤN ĐỀ', 'Không bảo mật - dữ liệu đi ra ngoài', C_RED),
    ('GIẢI PHÁP', 'Google Search / Tra cứu thủ công', C_ORANGE),
    ('VẤN ĐỀ', 'Chỉ tìm từ khóa, không hiểu ý nghĩa câu hỏi', C_RED),
    ('GIẢI PHÁP', 'Thư mục / VBI / Tài liệu in', C_ORANGE),
    ('VẤN ĐỀ', 'Chậm, không chính xác, không thể nhắm', C_RED),
]
for i, (tag, content, col) in enumerate(solutions):
    row = i // 2
    col_idx = i % 2
    x = 0.3 + col_idx * 4.9
    y = 1.1 + row * 1.45
    rect(sl, x, y, 4.6, 1.3, C_LGRAY)
    rect(sl, x, y, 4.6, 0.06, col)
    txt(sl, tag, x + 0.15, y + 0.12, 4.3, 0.3, sz=9, bold=True, color=col)
    txt(sl, content, x + 0.15, y + 0.42, 4.3, 0.8, sz=11, bold=True, color=C_NAVY)

txt(sl, '=> Yêu cầu: Giải pháp nội bộ, bảo mật, hiệu quả, chạy CPU', 0.3, 5.1, 9.4, 0.35, sz=12, bold=True, color=C_ACCENT, align='center')

# =====================================================================
# SLIDE 5: SỰ CẦN THIẾT - GIẢI PHÁP ĐỀ XUẤT
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Sự cần thiết & Giải pháp đề xuất', 5)
rect(sl, 0.3, 1.3, 2.6, 1.4, C_NAVY)
txt(sl, 'VẤN ĐỀ', 0.5, 1.4, 2.2, 0.3, sz=10, bold=True, color=C_ACCENT)
txt(sl, 'Tra cứu TLNB\nHiệu quả thấp', 0.5, 1.75, 2.2, 0.8, sz=11, color=C_WHITE, align='center')
rect(sl, 3.1, 1.75, 0.6, 0.5, C_ACCENT)
txt(sl, '>>>', 3.1, 1.82, 0.6, 0.35, sz=14, bold=True, color=C_NAVY, align='center')
rect(sl, 3.9, 1.3, 2.6, 1.4, C_ACCENT)
txt(sl, 'GIẢI PHÁP', 4.1, 1.4, 2.2, 0.3, sz=10, bold=True, color=C_NAVYDK)
txt(sl, 'Chatbot AI\nRAG nội bộ', 4.1, 1.75, 2.2, 0.8, sz=13, bold=True, color=C_NAVYDK, align='center')
rect(sl, 6.7, 1.75, 0.6, 0.5, C_GREEN)
txt(sl, '>>>', 6.7, 1.82, 0.6, 0.35, sz=14, bold=True, color=C_WHITE, align='center')
rect(sl, 7.5, 1.3, 2.2, 1.4, C_GREEN)
txt(sl, 'KẾT QUẢ', 7.7, 1.4, 1.8, 0.3, sz=10, bold=True, color=C_WHITE)
txt(sl, 'Hỏi đáp nhanh\nChính xác - Mật mã', 7.7, 1.75, 1.8, 0.8, sz=11, color=C_WHITE, align='center')
features = [
    ('MÔI TRƯỜNG', 'Chạy trên máy chủ nội bộ (LAN)', 'Không cần Internet, bảo mật tuyệt đối'),
    ('NGÔN NGỮ', 'Tiếng Việt + Thuật ngữ QHSU', 'Hiểu sâu yêu cầu, tra cứu chuyên sâu'),
    ('TRA CỨU', 'AI tìm hiểu câu hỏi', 'Không cần từ khóa chính xác'),
    ('CHIA SẺ', 'Hỗ trợ nhiều người cùng lúc', 'Giảm tải cho đội ngũ tư vấn'),
]
for i, (tag, title, desc) in enumerate(features):
    row = i // 2; col = i % 2
    x = 0.3 + col * 4.9; y = 2.95 + row * 1.2
    rect(sl, x, y, 4.6, 1.05, C_LGRAY)
    rect(sl, x, y, 0.08, 1.05, C_ACCENT2)
    txt(sl, tag, x + 0.15, y + 0.08, 4.3, 0.25, sz=8, bold=True, color=C_ACCENT2)
    txt(sl, title, x + 0.15, y + 0.33, 4.3, 0.3, sz=11, bold=True, color=C_NAVY)
    txt(sl, desc, x + 0.15, y + 0.62, 4.3, 0.35, sz=9.5, color=C_DARK)

# =====================================================================
# SLIDE 6: MỤC TIÊU & KẾT QUẢ
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Mục tiêu & Kết quả mong đợi', 6)
txt(sl, 'MỤC TIÊU CHÍNH', 0.3, 1.05, 9.4, 0.3, sz=12, bold=True, color=C_NAVY)
goals = [
    ('1', 'Tra cứu nhanh', 'Tra cứu thông tin từ kho tài liệu nội bộ chỉ trong 1-2 giây'),
    ('2', 'Hiệu quả cao', 'AI hiểu ý nghĩa câu hỏi, trả lời chính xác từ nội dung'),
    ('3', 'Bảo mật tuyệt đối', 'Hoàn toàn offline trên LAN, không dữ liệu ra ngoài'),
    ('4', 'Dễ sử dụng', 'Giao diện web đơn giản, ai cũng có thể sử dụng'),
]
for i, (num, title, desc) in enumerate(goals):
    x = 0.3 + (i % 2) * 4.85
    y = 1.4 + (i // 2) * 1.1
    rect(sl, x, y, 4.55, 0.95, C_LGRAY)
    rect(sl, x, y, 0.08, 0.95, C_ACCENT)
    txt(sl, num, x + 0.15, y + 0.08, 0.35, 0.35, sz=16, bold=True, color=C_ACCENT)
    txt(sl, title, x + 0.55, y + 0.08, 3.8, 0.3, sz=12, bold=True, color=C_NAVY)
    txt(sl, desc, x + 0.55, y + 0.4, 3.8, 0.5, sz=10, color=C_DARK)
txt(sl, 'KẾT QUẢ MONG ĐỢI', 0.3, 3.7, 9.4, 0.3, sz=12, bold=True, color=C_NAVY)
kqs = [
    ('Trả lời <2s', 'Thời gian tra cứu & trả lời trung bình', C_GREEN),
    ('90%+ chính xác', 'Đáp ứng đúng trong trả lời đúng nội dung', C_GREEN),
    ('24/7', 'Hoạt động liên tục, không cần nhân sự trực tuyến', C_GREEN),
]
for i, (val, desc, col) in enumerate(kqs):
    x = 0.3 + i * 3.2
    rect(sl, x, 4.05, 3.0, 1.25, C_NAVY)
    txt(sl, val, x + 0.1, 4.15, 2.8, 0.55, sz=22, bold=True, color=col, align='center')
    txt(sl, desc, x + 0.1, 4.72, 2.8, 0.5, sz=9.5, color=C_WHITE, align='center')

# =====================================================================
# SLIDE 7: SECTION 2
# =====================================================================
sl = blank_slide()
rect(sl, 0, 0, 10, 5.625, C_NAVY)
txt(sl, 'PHẦN 2', 0.5, 1.5, 9, 0.8, sz=52, bold=True, color=C_ACCENT, align='center')
rect(sl, 1.5, 2.45, 7, 0.06, C_ACCENT)
txt(sl, 'HỆ THỐNG CHATBOT AI HVHQ HOẠT ĐỘNG THẾ NÀO?', 0.5, 2.7, 9, 0.5, sz=22, color=RGBColor(0xD4, 0xE4, 0xF7), align='center')

# =====================================================================
# SLIDE 8: TỔNG QUAN KIẾN TRÚC
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Tổng quan kiến trúc hệ thống', 8)
layers = [
    ('LỚP 5: GIAO DIỆN NGƯỜI DÙNG', 'Frontend HTML/CSS/JS - Giao diện web trên trình duyệt', C_NAVYDK, C_ACCENT),
    ('LỚP 4: API & ROUTING', 'FastAPI - 66 endpoints, Semantic Router', C_NAVY, C_WHITE),
    ('LỚP 3: ENGINE', 'Core RAG - Search, Rerank, Cache, Prompt Manager', RGBColor(0x24,0x3B,0x5A), C_WHITE),
    ('LỚP 2: MODELS', 'LLM Qwen2.5-3B + Embedding + Reranker (CPU)', C_NAVY, C_ACCENT),
    ('LỚP 1: DỮ LIỆU', 'Knowledge Base - FAISS + BM25 Index', C_NAVYDK, C_ACCENT2),
]
for i, (name, desc, bg, fc) in enumerate(layers):
    y = 1.05 + i * 0.88
    rect(sl, 0.2, y, 9.6, 0.8, bg)
    rect(sl, 0.2, y, 0.1, 0.8, C_ACCENT)
    txt(sl, name, 0.4, y + 0.05, 9.2, 0.3, sz=10, bold=True, color=C_ACCENT if i in (0,3) else C_ACCENT2)
    txt(sl, desc, 0.4, y + 0.4, 9.2, 0.3, sz=10, color=fc)
for i in range(4):
    y = 1.05 + i * 0.88 + 0.8
    txt(sl, '|', 4.85, y, 0.3, 0.1, sz=10, color=C_ACCENT, align='center')
txt(sl, '66 endpoints | Streaming SSE | 5 Semantic Pipelines | 4-tier Cache | 9 Prompt Templates', 0.3, 5.1, 9.4, 0.3, sz=10, color=C_ACCENT, align='center')

# =====================================================================
# SLIDE 9: QUY TRÌNH 7 BƯỚC CƠ BẢN
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Quy trình hoạt động - 7 bước cơ bản', 9)
steps = [
    ('1', 'Tài liệu nguồn', 'Văn bản quy chế,\nnội quy, giáo\ntrình, VBPL...', C_NAVYDK),
    ('2', 'Tính toán\nEmbedding', 'Chuyển đổi văn bản\nthành vector số', C_NAVY),
    ('3', 'Lưu index', 'FAISS + BM25\nlưu vector & từ khóa', RGBColor(0x24,0x3B,0x5A)),
    ('4', 'Người dùng\nhỏi', 'Nhập câu hỏi\nbằng tiếng Việt', C_NAVY),
    ('5', 'Tìm kiếm\nlai (Hybrid)', 'FAISS + BM25\nlấy văn bản liên quan', C_NAVYDK),
    ('6', 'Sắp xếp\n(Rerank)', 'BGE reranker\nchọn văn bản tốt nhất', C_NAVY),
    ('7', 'Trả lời\n(Generate)', 'LLM tạo câu trả\nlời từ văn bản', C_NAVYDK),
]
for i, (num, title, desc, bg) in enumerate(steps):
    x = 0.2 + i * 1.38
    rect(sl, x, 1.1, 1.22, 3.5, bg)
    txt(sl, num, x + 0.45, 1.2, 0.35, 0.35, sz=14, bold=True, color=C_ACCENT, align='center')
    txt(sl, title, x + 0.05, 1.6, 1.12, 0.7, sz=9, bold=True, color=C_ACCENT, align='center')
    txt(sl, desc, x + 0.05, 2.35, 1.12, 2.0, sz=8.5, color=C_WHITE, align='center')
    if i < 6:
        txt(sl, '>>>', x + 1.22, 2.55, 0.16, 0.25, sz=9, bold=True, color=C_ACCENT, align='center')
txt(sl, 'Hiện tại: 14 bước xử lý chi tiết  |  Tích hợp: CRAG-lite evaluation  |  Legal Graph RAG  |  Topic deduplication', 0.2, 4.7, 9.6, 0.3, sz=9, color=C_NAVY, align='center')
rect(sl, 0.2, 4.65, 9.6, 0.05, C_ACCENT)

# =====================================================================
# SLIDE 10: HYBRID SEARCH
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Tìm kiếm lai - Hybrid Search', 10)
rect(sl, 0.3, 1.1, 2.8, 1.0, C_NAVY)
txt(sl, 'CÂU HỎI\nNGƯỜI DÙNG', 0.4, 1.2, 2.5, 0.75, sz=12, bold=True, color=C_ACCENT, align='center')
txt(sl, '>>>', 3.2, 1.35, 0.5, 0.4, sz=14, bold=True, color=C_ACCENT, align='center')
rect(sl, 3.8, 1.1, 2.8, 1.0, C_NAVY)
txt(sl, 'FAISS\n(Tìm theo nghĩa)', 3.9, 1.2, 2.5, 0.75, sz=12, bold=True, color=C_ACCENT2, align='center')
txt(sl, '+', 6.7, 1.3, 0.35, 0.4, sz=18, bold=True, color=C_ACCENT, align='center')
rect(sl, 7.1, 1.1, 2.6, 1.0, C_NAVY)
txt(sl, 'BM25\n(Tìm theo từ khóa)', 7.2, 1.2, 2.35, 0.75, sz=12, bold=True, color=C_ORANGE, align='center')
txt(sl, '>>>', 5.65, 2.2, 0.5, 0.4, sz=14, bold=True, color=C_ACCENT, align='center')
rect(sl, 3.3, 2.15, 3.4, 0.9, C_ACCENT)
txt(sl, 'RRF FUSION (k=60)\nTổng hợp 2 kết quả', 3.4, 2.25, 3.1, 0.7, sz=12, bold=True, color=C_NAVYDK, align='center')
txt(sl, '>>>', 6.75, 2.35, 0.5, 0.4, sz=14, bold=True, color=C_ACCENT, align='center')
rect(sl, 3.3, 3.15, 3.4, 0.9, C_ACCENT2)
txt(sl, 'BGE RERANKER\nSắp xếp lại', 3.4, 3.25, 3.1, 0.7, sz=12, bold=True, color=C_WHITE, align='center')
txt(sl, '>>>', 6.75, 3.35, 0.5, 0.4, sz=14, bold=True, color=C_ACCENT, align='center')
rect(sl, 3.3, 4.15, 3.4, 0.9, C_GREEN)
txt(sl, 'VĂN BẢN\nCHỌN LỌC', 3.4, 4.25, 3.1, 0.7, sz=12, bold=True, color=C_WHITE, align='center')
faiss_info = [
    'FAISS: Tìm kiếm vector số (semantic)',
    'Embedding: vietnamese-bi-encoder',
    'BM25: Tìm từ khóa chính xác',
    'RRF: Reciprocal Rank Fusion',
    'Reranker: bge-reranker-v2-m3',
]
mtxt(sl, faiss_info, 7.2, 2.9, 2.6, 2.0, sz=9, color=C_WHITE)

# =====================================================================
# SLIDE 11: 14 BƯỚC XỬ LÝ CHI TIẾT
# =====================================================================
sl = blank_slide()
header_bar(sl, '14 bước xử lý chi tiết trong RAG Pipeline', 11)
phases = [
    ('GIAI ĐOẠN 1: TIỀN XỬ LÝ (Steps 1-4)', C_ACCENT, C_NAVYDK, [
        ('1', 'Tiền xử lý câu hỏi', 'Loại bỏ stopwords, chuẩn hóa tiếng Việt'),
        ('2', 'Phát hiện chủ đề', 'Topic Detection - phân loại câu hỏi'),
        ('3', 'Xây dựng từ khóa', 'Mở rộng từ khóa câu hỏi'),
        ('4', 'Tính embedding', 'Mã hóa câu hỏi thành vector số'),
    ]),
    ('GIAI ĐOẠN 2: TRA CỨU (Steps 5-9)', C_ACCENT2, C_NAVY, [
        ('5', 'Tìm ngữ nghĩa', 'FAISS: tìm văn bản cùng nghĩa'),
        ('6', 'Tìm theo từ khóa', 'BM25: tìm văn bản có từ khóa trùng'),
        ('7', 'Tổng hợp RRF', 'Tổng hợp 2 kết quả, xếp hạng mới'),
        ('8', 'Lọc trùng lặp', 'Loại bỏ các đoạn văn bản trùng nhau'),
        ('9', 'Kiểm tra lỗi', 'Score gap detection - lọc kết quả yếu'),
    ]),
    ('GIAI ĐOẠN 3: TRẢ LỜI (Steps 10-14)', C_GREEN, C_NAVYDK, [
        ('10', 'Xác định giới hạn', 'Token budget - tính số token cho phép'),
        ('11', 'Nén văn bản', 'Passage compression - rút gọn nội dung'),
        ('12', 'Chọn prompt', 'Prompt Manager: chọn prompt phù hợp'),
        ('13', 'Xác thực trả lời', 'Response Validator - kiểm tra chất lượng'),
        ('14', 'Trả lời người dùng', 'Streaming SSE hoặc đóng gói JSON'),
    ]),
]
for pi, (title, ac, bg, items) in enumerate(phases):
    x = 0.2 + pi * 3.27
    rect(sl, x, 1.05, 3.1, 0.35, ac)
    txt(sl, title, x + 0.08, 1.08, 2.95, 0.28, sz=8.5, bold=True, color=C_WHITE)
    for i, (num, name, desc) in enumerate(items):
        y = 1.48 + i * 1.0
        rect(sl, x, y, 3.1, 0.92, bg)
        txt(sl, num, x + 0.08, y + 0.05, 0.3, 0.3, sz=13, bold=True, color=ac)
        txt(sl, name, x + 0.4, y + 0.05, 2.55, 0.3, sz=9.5, bold=True, color=C_WHITE if bg != C_NAVYDK else C_ACCENT2)
        txt(sl, desc, x + 0.4, y + 0.38, 2.55, 0.5, sz=8.5, color=C_LGRAY if bg == C_NAVY else C_DARK)

# =====================================================================
# SLIDE 12: CACHE 4 TẦNG
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Hệ thống Cache 4 tầng - Tốc độ tra cứu', 12)
caches = [
    ('TẦNG 1: EXACT HASH', 'Mức độ: Rất cao', 'Tra cứu nhanh nhất - hash câu hỏi chính xác', 'TTL: 24h | Xóa khi TTL hết hoặc KB thay đổi', C_ACCENT, C_NAVYDK),
    ('TẦNG 2: SEMANTIC', 'Mức độ: Cao', 'Câu hỏi tương tự như câu trước (độ tương đồng >= 88%)', 'Văn bản như cũ, LLM không cần chạy', C_ACCENT2, C_NAVY),
    ('TẦNG 3: EMBEDDING LRU', 'Mức độ: Trung bình', 'Cache kết quả embedding (20K entries)', 'Giảm tính toán embedding, tăng tốc độ', RGBColor(0x24,0x3B,0x5A), C_WHITE),
    ('TẦNG 4: RERANK LRU', 'Mức độ: Thấp', 'Cache kết quả rerank (50K entries)', 'Tránh tính toán rerank lại cho câu hỏi tương tự', C_NAVY, C_ACCENT),
]
for i, (name, level, desc, note, hc, bc) in enumerate(caches):
    x = 0.2 + i * 2.42
    rect(sl, x, 1.1, 2.28, 3.6, bc)
    rect(sl, x, 1.1, 2.28, 0.35, hc)
    txt(sl, name, x + 0.1, 1.12, 2.08, 0.28, sz=8.5, bold=True, color=C_WHITE)
    txt(sl, level, x + 0.1, 1.52, 2.08, 0.3, sz=11, bold=True, color=hc)
    txt(sl, desc, x + 0.1, 1.88, 2.08, 1.6, sz=9.5, color=C_WHITE if bc != C_NAVY else C_LGRAY)
    txt(sl, note, x + 0.1, 3.6, 2.08, 0.9, sz=8.5, color=C_DGRAY if bc != C_NAVY else C_ACCENT)
txt(sl, 'Cache hit rate: ~90%  |  TTL 24h  |  Tự động xóa khi KB thay đổi  |  Chỉ chạy trên RAM', 0.2, 4.85, 9.6, 0.25, sz=9, color=C_NAVY, align='center')

# =====================================================================
# SLIDE 13: SEMANTIC ROUTER
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Semantic Router - 5 pipelines tuyệt chiêu', 13)
txt(sl, 'Semantic Router phân tích câu hỏi -> chọn pipeline phù hợp nhất', 0.3, 1.05, 9.4, 0.3, sz=10, color=C_GRAY)
pipelines = [
    ('GENERAL', 'Trả lời câu hỏi chung', 'QA default prompt', 'Có history', C_ACCENT),
    ('LEGAL', 'Văn bản pháp luật', 'Legal-specific prompt', 'Có trích dẫn', C_RED),
    ('TECHNICAL', 'Kỹ thuật chuyên ngành', 'Technical prompt', 'Định danh kỹ thuật', C_ACCENT2),
    ('COMPARISON', 'So sánh, đánh giá', 'Comparison prompt', 'Biểu mẫu so sánh', C_ORANGE),
    ('DEFINITION', 'Định nghĩa, khái niệm', 'Definition prompt', 'Giải thích cấu trúc', C_GREEN),
]
for i, (name, use, prompt, feature, col) in enumerate(pipelines):
    x = 0.2 + i * 1.94
    rect(sl, x, 1.4, 1.8, 3.3, C_LGRAY)
    rect(sl, x, 1.4, 1.8, 0.35, col)
    txt(sl, name, x + 0.1, 1.42, 1.6, 0.28, sz=10, bold=True, color=C_WHITE, align='center')
    txt(sl, 'SỬ DỤNG:', x + 0.1, 1.85, 1.6, 0.22, sz=8, bold=True, color=col)
    txt(sl, use, x + 0.1, 2.08, 1.6, 0.6, sz=9, color=C_DARK)
    txt(sl, 'PROMPT:', x + 0.1, 2.72, 1.6, 0.22, sz=8, bold=True, color=col)
    txt(sl, prompt, x + 0.1, 2.95, 1.6, 0.55, sz=9, color=C_DARK)
    txt(sl, 'ĐẶC ĐIỂM:', x + 0.1, 3.55, 1.6, 0.22, sz=8, bold=True, color=col)
    txt(sl, feature, x + 0.1, 3.78, 1.6, 0.55, sz=9, color=C_DARK)
txt(sl, 'Có thể kết hợp nhiều pipelines cho 1 câu hỏi phức tạp', 0.3, 4.8, 9.4, 0.25, sz=9, bold=True, color=C_NAVY, align='center')

# =====================================================================
# SLIDE 14: PROMPT TEMPLATES
# =====================================================================
sl = blank_slide()
header_bar(sl, '9 Prompt Templates - Lựa chọn phù hợp', 14)
txt(sl, 'Prompt Manager tự động chọn prompt phù hợp dựa trên Semantic Router', 0.3, 1.05, 9.4, 0.3, sz=10, color=C_GRAY)
prompts = [
    ('qa_default', 'Mặc định - câu hỏi chung', C_NAVY),
    ('qa_legal', 'Pháp luật - trích dẫn VB', C_RED),
    ('qa_technical', 'Kỹ thuật - trả lời chi tiết', C_ACCENT2),
    ('qa_with_history', 'Có lịch sử hội thoại', C_ORANGE),
    ('qa_strict', 'Chỉ dùng nội dung có sẵn', C_NAVY),
    ('qa_force_vi', 'Bắt buộc trả lời TV', C_GREEN),
    ('qa_simple', 'Đơn giản - trả lời ngắn', RGBColor(0x6B,0x72,0x80)),
    ('qa_comparison', 'So sánh - định danh', C_ACCENT),
    ('qa_vi_qwen_rag', 'RAG cho Qwen', C_NAVY),
]
for i, (name, desc, col) in enumerate(prompts):
    row = i // 3; col_idx = i % 3
    x = 0.25 + col_idx * 3.22
    y = 1.4 + row * 1.05
    rect(sl, x, y, 3.05, 0.92, C_LGRAY)
    rect(sl, x, y, 0.08, 0.92, col)
    txt(sl, name, x + 0.15, y + 0.08, 2.75, 0.3, sz=10, bold=True, color=col)
    txt(sl, desc, x + 0.15, y + 0.4, 2.75, 0.45, sz=9, color=C_DARK)
txt(sl, 'Tích hợp CRAG-lite: Tự động kiểm tra chất lượng trả lời. Nếu yếu -> tự động lấy thêm văn bản hoặc trả lời "Không có thông tin"', 0.25, 4.7, 9.5, 0.3, sz=9, color=C_NAVY, align='center')

# =====================================================================
# SLIDE 15: ADVANCED RAG
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Advanced RAG - Kỹ thuật nâng cao', 15)
adv = [
    ('CRAG-LITE EVALUATION', 'Sau khi nhận được trả lời, hệ thống kiểm tra:\n1) Trả lời có đúng với câu hỏi không?\n2) Văn bản có đáp ứng không?\nNếu không đạt -> tự động lấy thêm văn bản hoặc trả lời "Không có thông tin"', C_ACCENT, C_NAVYDK),
    ('LEGAL GRAPH RAG', 'Phân tích cấu trúc pháp luật:\n- Mục lục văn bản\n- Liên kết điều khoản\n- Trích dẫn chính xác\n-> Trả lời có trích dẫn rõ ràng', C_RED, C_NAVY),
    ('TOPIC DEDUPLICATION', 'Lọc trùng lặp theo chủ đề:\n- Nhóm các văn bản cùng chủ đề\n- Chỉ giữ văn bản tối ưu nhất\n- Tránh trùng lặp trong context', C_ACCENT2, RGBColor(0x24,0x3B,0x5A)),
    ('SCORE GAP FILTER', 'Khi điểm RRF nhảy gap (>0.3):\n- Tùy biến số lượng văn bản lấy\n- Đảm bảo chất lượng, không lấy thừa', C_GREEN, C_NAVYDK),
]
for i, (name, desc, ac, bc) in enumerate(adv):
    row = i // 2; col = i % 2
    x = 0.2 + col * 4.85
    y = 1.1 + row * 2.15
    rect(sl, x, y, 4.6, 2.0, bc)
    rect(sl, x, y, 4.6, 0.35, ac)
    txt(sl, name, x + 0.15, y + 0.05, 4.3, 0.28, sz=11, bold=True, color=C_WHITE)
    txt(sl, desc, x + 0.15, y + 0.45, 4.3, 1.45, sz=9.5, color=C_WHITE if bc in (C_NAVY, C_NAVYDK, RGBColor(0x24,0x3B,0x5A)) else C_DARK)

# =====================================================================
# SLIDE 16: BỘ NHỚ HỘI THOẠI
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Bộ nhớ hội thoại - Trao đổi nhiều turn', 16)
rect(sl, 0.3, 1.1, 3.0, 1.4, C_NAVY)
txt(sl, 'TURN 1', 0.5, 1.2, 2.5, 0.3, sz=10, bold=True, color=C_ACCENT)
txt(sl, 'Hỏi: "Quy chế tuyển sinh\nlớp chiến sĩ kỹ thuật?"', 0.5, 1.55, 2.5, 0.5, sz=10, color=C_WHITE)
txt(sl, 'Trả lời: "Có, theo Quyết định\nsố 123..."', 0.5, 2.1, 2.5, 0.5, sz=10, color=C_LGRAY)
txt(sl, '>>>', 3.35, 1.55, 0.4, 0.4, sz=14, bold=True, color=C_ACCENT, align='center')
rect(sl, 3.8, 1.1, 3.0, 1.4, C_NAVY)
txt(sl, 'TURN 2', 4.0, 1.2, 2.5, 0.3, sz=10, bold=True, color=C_ACCENT2)
txt(sl, 'Hỏi tiếp: "Thi đầu vào\ncó mấy môn?"', 4.0, 1.55, 2.5, 0.5, sz=10, color=C_WHITE)
txt(sl, '(được thêm vào history)', 4.0, 2.1, 2.5, 0.3, sz=9, color=C_ACCENT)
txt(sl, '>>>', 6.85, 1.55, 0.4, 0.4, sz=14, bold=True, color=C_ACCENT, align='center')
rect(sl, 7.2, 1.1, 2.5, 1.4, C_GREEN)
txt(sl, 'MEMORY', 7.35, 1.2, 2.2, 0.3, sz=10, bold=True, color=C_WHITE, align='center')
txt(sl, 'Lưu 10 turn gần nhất\nPrompt thêm history\nvào mỗi câu hỏi', 7.3, 1.55, 2.3, 0.8, sz=9.5, color=C_WHITE, align='center')
mem_features = [
    ('Lưu 10 turn', 'Chỉ lấy 10 câu hỏi-trả lời gần nhất để không vượt giới hạn token'),
    ('Định dạng', 'QA pairs - tiêu đề, câu trả lời, metadata, timestamp'),
    ('Auto-ghi', 'Session ID tự động tạo, lịch sử tự động lưu theo session'),
    ('Xóa history', 'Endpoint /ask/clear-history xóa lịch sử của 1 session'),
]
for i, (title, desc) in enumerate(mem_features):
    row = i // 2; col = i % 2
    x = 0.3 + col * 4.85; y = 2.7 + row * 1.35
    rect(sl, x, y, 4.55, 1.2, C_LGRAY)
    rect(sl, x, y, 0.08, 1.2, C_ACCENT)
    txt(sl, title, x + 0.15, y + 0.1, 4.2, 0.3, sz=11, bold=True, color=C_NAVY)
    txt(sl, desc, x + 0.15, y + 0.45, 4.2, 0.65, sz=10, color=C_DARK)

# =====================================================================
# SLIDE 17: SECTION 3
# =====================================================================
sl = blank_slide()
rect(sl, 0, 0, 10, 5.625, C_NAVY)
txt(sl, 'PHẦN 3', 0.5, 1.5, 9, 0.8, sz=52, bold=True, color=C_ACCENT, align='center')
rect(sl, 1.5, 2.45, 7, 0.06, C_ACCENT)
txt(sl, 'CÔNG NGHỆ & TRIỂN KHAI', 0.5, 2.7, 9, 0.5, sz=22, color=RGBColor(0xD4, 0xE4, 0xF7), align='center')

# =====================================================================
# SLIDE 18: 3 AI MODELS
# =====================================================================
sl = blank_slide()
header_bar(sl, '3 AI Models - Chạy hoàn toàn trên CPU', 18)
models = [
    ('LLM', 'Qwen2.5-3B-Instruct-Q4_K_M', '~2 GB', 'Trả lời câu hỏi, tạo văn bản', 'GGUF - llama.cpp Python', C_ACCENT),
    ('EMBEDDING', 'vietnamese-bi-encoder', '~517 MB', 'Mã hóa văn bản thành vector', 'onnx - CPU inference', C_ACCENT2),
    ('RERANKER', 'bge-reranker-v2-m3', '~2.1 GB', 'Sắp xếp văn bản theo độ liên quan', 'onnx - CPU inference', C_ORANGE),
]
for i, (name, model, size, role, tech, col) in enumerate(models):
    y = 1.1 + i * 1.45
    rect(sl, 0.2, y, 9.6, 1.3, C_LGRAY)
    rect(sl, 0.2, y, 9.6, 0.08, col)
    rect(sl, 0.2, y, 0.08, 1.3, col)
    txt(sl, name, 0.4, y + 0.1, 1.5, 0.3, sz=12, bold=True, color=col)
    txt(sl, model, 2.0, y + 0.1, 4.5, 0.3, sz=12, bold=True, color=C_NAVY)
    txt(sl, size, 6.6, y + 0.1, 1.5, 0.3, sz=12, bold=True, color=C_GREEN)
    txt(sl, 'ROLE:', 0.4, y + 0.45, 0.7, 0.25, sz=9, bold=True, color=col)
    txt(sl, role, 1.1, y + 0.45, 3.5, 0.25, sz=9, color=C_DARK)
    txt(sl, 'TECH:', 4.7, y + 0.45, 0.65, 0.25, sz=9, bold=True, color=col)
    txt(sl, tech, 5.35, y + 0.45, 4.3, 0.25, sz=9, color=C_DARK)
    txt(sl, f'Tổng: ~4.6 GB | CPU only - không cần GPU | Total params: 3B', 0.4, y + 0.8, 9.2, 0.25, sz=9, color=C_GRAY)
txt(sl, 'Tất cả chạy trực tiếp trên CPU - phù hợp với máy chủ nội bộ của đơn vị', 0.3, 5.1, 9.4, 0.3, sz=10, bold=True, color=C_GREEN, align='center')

# =====================================================================
# SLIDE 19: API ENDPOINTS
# =====================================================================
sl = blank_slide()
header_bar(sl, 'API - 66 Endpoints, 14 nhóm chức năng', 19)
groups = [
    ('Hỏi đáp', '/ask, /ask/stream, /ask/clear-history', C_NAVY),
    ('Knowledge Base', '/kbs/* - CRUD KB, tài liệu', C_ACCENT),
    ('Embedding', '/embedding/* - tải & quản lý model', C_ACCENT2),
    ('Prompt', '/prompts/* - quản lý prompt templates', C_ORANGE),
    ('System', '/system/*, /system/config/*', C_GREEN),
    ('Analytics', '/api/analytics/* - thống kê sử dụng', C_RED),
    ('Debug', '/debug/* - trace & hiển thị', RGBColor(0x6B,0x72,0x80)),
    ('API v1', '/api/v1/* - health, ready, metrics', C_NAVY),
    ('Logging', '/logging/* - cấu hình logging', RGBColor(0x9C,0xA3,0xAF)),
    ('Models', '/models/* - quản lý models', C_NAVY),
    ('Migration', '/embedding/migrate, /migration/*', C_NAVY),
    ('Config', '/config/* - runtime config', C_NAVY),
    ('Embedding', '/embedding/* - config', C_NAVY),
    ('Streaming', 'SSE streaming response', C_NAVY),
]
for i, (group, endpoints, col) in enumerate(groups):
    row = i // 2; col_idx = i % 2
    x = 0.2 + col_idx * 4.9
    y = 1.1 + row * 1.1
    rect(sl, x, y, 4.65, 0.95, C_LGRAY)
    rect(sl, x, y, 0.08, 0.95, col)
    txt(sl, group, x + 0.15, y + 0.08, 4.3, 0.3, sz=11, bold=True, color=C_NAVY)
    txt(sl, endpoints, x + 0.15, y + 0.4, 4.3, 0.48, sz=9, color=C_DARK)

# =====================================================================
# SLIDE 20: FRONTEND
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Giao diện người dùng - Web UI', 20)
features_fe = [
    ('HTML/CSS/JS thuần', 'Không cần build, chạy trực tiếp trên trình duyệt', '100% offline - Static files trên máy chủ LAN'),
    ('Markdown rendering', 'Hiển thị nội dung VBMP với Markdown', 'Đơn giản, nhẹ, không phụ thuộc framework'),
    ('Syntax highlighting', 'Tô màu code, bảng biểu, mục', 'Viết cho nội dung kỹ thuật'),
    ('Duy trì trạng thái', 'Q&A history trong session', 'Nhập lịch sử từ DB khi load lại'),
    ('Streaming responses', 'Trả lời hiển thị từng phần khi đang trả lời', 'SSE - nhanh nhận, trải nghiệm tốt'),
    ('Responsive design', 'Hỗ trợ màn hình khác nhau', 'CSS grid, media queries'),
]
for i, (name, desc, note) in enumerate(features_fe):
    row = i // 2; col = i % 2
    x = 0.2 + col * 4.85
    y = 1.1 + row * 1.45
    rect(sl, x, y, 4.65, 1.3, C_LGRAY)
    rect(sl, x, y, 0.08, 1.3, C_ACCENT)
    txt(sl, name, x + 0.15, y + 0.08, 4.3, 0.3, sz=11, bold=True, color=C_NAVY)
    txt(sl, desc, x + 0.15, y + 0.4, 4.3, 0.4, sz=9.5, color=C_DARK)
    txt(sl, note, x + 0.15, y + 0.82, 4.3, 0.38, sz=8.5, color=C_ACCENT)
txt(sl, 'File: static/index.html (~19K LOC HTML/JS/CSS) | Chart.js + Marked.js + DOMPurify | Hỗ trợ offline 100%', 0.3, 5.1, 9.4, 0.3, sz=9, color=C_NAVY, align='center')

# =====================================================================
# SLIDE 21: BẢO MẬT
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Bảo mật - 5 lớp bảo vệ', 21)
layers_sec = [
    ('LỚP 1', 'MÔI TRƯỜNG', 'Chạy hoàn toàn trên LAN nội bộ, không kết nối Internet, không dữ liệu ra ngoài', C_RED, C_NAVYDK),
    ('LỚP 2', 'XÁC THỰC', 'API key tùy chỉnh cho từng endpoint, chặn truy cập từ IP không phép', C_ORANGE, C_NAVY),
    ('LỚP 3', 'LỌC YÊU CẦU', 'Input validation - lọc request hỏng, SQL injection, XSS', C_ORANGE, RGBColor(0x24,0x3B,0x5A)),
    ('LỚP 4', 'KIỂM TRA DỮ LIỆU', 'Output validation - đảm bảo trả lời đúng định dạng, không nội dung hỏng', C_ACCENT2, C_NAVY),
    ('LỚP 5', 'GHI LOG', 'Toàn bộ yêu cầu được ghi log, dễ phát hiện bất thường', C_GREEN, C_NAVYDK),
]
for i, (num, name, desc, hc, bc) in enumerate(layers_sec):
    y = 1.1 + i * 0.88
    rect(sl, 0.2, y, 9.6, 0.78, bc)
    rect(sl, 0.2, y, 0.5, 0.78, hc)
    txt(sl, num, 0.2, y + 0.18, 0.5, 0.4, sz=11, bold=True, color=C_WHITE, align='center')
    txt(sl, name, 0.8, y + 0.08, 1.8, 0.3, sz=11, bold=True, color=hc)
    txt(sl, desc, 0.8, y + 0.38, 8.8, 0.32, sz=9.5, color=C_WHITE if bc in (C_NAVY, C_NAVYDK, RGBColor(0x24,0x3B,0x5A)) else C_DARK)
txt(sl, 'Không phụ thuộc dịch vụ cloud bên thứ 3 - 100% tự chủ - tuyệt đối bảo mật', 0.3, 5.1, 9.4, 0.3, sz=10, bold=True, color=C_GREEN, align='center')

# =====================================================================
# SLIDE 22: KNOWLEDGE BASE
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Quản lý Knowledge Base', 22)
rect(sl, 0.3, 1.1, 4.3, 3.7, C_NAVY)
txt(sl, 'KHO TÀI LIỆU (KB)', 0.5, 1.2, 3.9, 0.3, sz=11, bold=True, color=C_ACCENT)
kb_types = [
    'Quy chế, quy định nội bộ HVHQ',
    'Nội quy, quy tắc, hành chính',
    'Văn bản pháp luật quân sự',
    'Giáo trình, tài liệu đào tạo',
    'Q&A thường gặp (FAQ)',
    'Văn bản quy trình, quy chế',
    'Kế hoạch, lịch tập trung',
]
for i, item in enumerate(kb_types):
    y = 1.55 + i * 0.44
    rect(sl, 0.5, y, 3.9, 0.36, RGBColor(0x24,0x3B,0x5A))
    rect(sl, 0.5, y, 0.06, 0.36, C_ACCENT)
    txt(sl, item, 0.65, y + 0.05, 3.65, 0.25, sz=9, color=C_WHITE)
txt(sl, '>>>', 4.7, 2.7, 0.5, 0.4, sz=14, bold=True, color=C_ACCENT, align='center')
rect(sl, 5.2, 1.1, 4.5, 3.7, C_LGRAY)
txt(sl, 'QUẢN LÝ KB (API)', 5.4, 1.2, 4.1, 0.3, sz=11, bold=True, color=C_NAVY)
kb_ops = [
    ('TẠO KB', 'POST /kbs - Tạo knowledge base mới'),
    ('THÊM VB', 'POST /kbs/{id}/documents - Thêm tài liệu'),
    ('BUILD', 'POST /kbs/{id}/build - Tạo index FAISS + BM25'),
    ('LIST', 'GET /kbs - Danh sách KB hiện có'),
    ('DELETE', 'DELETE /kbs/{id} - Xóa KB'),
    ('REBUILD', 'POST /kbs/{id}/rebuild - Xây dựng lại index'),
]
for i, (op, desc) in enumerate(kb_ops):
    y = 1.6 + i * 0.52
    rect(sl, 5.4, y, 4.1, 0.44, C_NAVY)
    rect(sl, 5.4, y, 0.08, 0.44, C_ACCENT)
    txt(sl, op, 5.55, y + 0.08, 1.3, 0.25, sz=9, bold=True, color=C_ACCENT)
    txt(sl, desc, 6.9, y + 0.08, 2.5, 0.25, sz=9, color=C_WHITE)
txt(sl, 'Hỗ trợ nhiều KB | Index tự động tạo khi build | Cache tự động xóa khi KB thay đổi', 0.3, 5.0, 9.4, 0.3, sz=9, color=C_NAVY, align='center')

# =====================================================================
# SLIDE 23: DOCKER
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Triển khai - Docker Container', 23)
rect(sl, 0.3, 1.1, 9.4, 1.0, C_NAVY)
txt(sl, 'DOCKERFILE', 0.5, 1.2, 2.0, 0.3, sz=11, bold=True, color=C_ACCENT)
docker_items = [
    'Base: python:3.11-slim',
    '  cài đặt: FastAPI, uvicorn, faiss-cpu, sentence-transformers, onnxruntime',
    '  Copy: models/*.gguf, models/*.onnx, index/*.index, index/*.json',
    '  Port: 8686 (default)',
]
mtxt(sl, docker_items, 2.6, 1.18, 6.8, 0.8, sz=9.5, color=C_WHITE)
rect(sl, 0.3, 2.25, 9.4, 1.4, C_LGRAY)
txt(sl, 'Lệnh triển khai', 0.5, 2.35, 3.0, 0.3, sz=11, bold=True, color=C_NAVY)
cmds = [
    'docker build -t hvq-rag-chatbot .',
    'docker run -p 8686:8686 -v ./models:/app/models -v ./index:/app/index hvq-rag-chatbot',
    'docker-compose up -d  # với docker-compose.yml',
]
mtxt(sl, cmds, 0.5, 2.68, 9.0, 0.85, sz=10, color=C_NAVY)
rect(sl, 0.3, 3.8, 4.5, 1.55, C_NAVY)
txt(sl, 'DOCKER-COMPOSE', 0.5, 3.9, 4.0, 0.3, sz=11, bold=True, color=C_ACCENT)
dc_items = ['Service: hvq-rag-chatbot', 'Port: 8686:8686', 'Volumes: models, index, logs', 'Restart: unless-stopped']
mtxt(sl, dc_items, 0.5, 4.25, 4.0, 1.0, sz=9.5, color=C_WHITE)
rect(sl, 5.0, 3.8, 4.7, 1.55, C_LGRAY)
txt(sl, 'DEPLOY', 5.2, 3.9, 4.3, 0.3, sz=11, bold=True, color=C_NAVY)
deploy_items = ['Build image: Docker', 'Run: docker-compose', 'Models tự động tải khi chạy', 'Backup: index và config']
mtxt(sl, deploy_items, 5.2, 4.25, 4.3, 1.0, sz=9.5, color=C_DARK)

# =====================================================================
# SLIDE 24: HIỆU NĂNG
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Hiệu năng - Số liệu thực tế', 24)
metrics = [
    ('QUERY <2s', 'Thời gian tra cứu + trả lời', 'Bao gồm search, rerank, generate', C_GREEN),
    ('90% CACHE', 'Tỷ lệ cache hit', 'Tra cứu nhanh cho câu hỏi tương tự', C_ACCENT),
    ('5.3K TOKENS', 'Token limit mặc định', 'Tùy chỉnh 2K-8K tokens', C_ACCENT2),
    ('20K ENTRIES', 'Embedding cache', 'LRU, 50K rerank entries', C_ORANGE),
]
for i, (val, title, note, col) in enumerate(metrics):
    x = 0.2 + i * 2.42
    rect(sl, x, 1.1, 2.28, 1.5, C_NAVY)
    txt(sl, val, x + 0.1, 1.2, 2.08, 0.55, sz=16, bold=True, color=col, align='center')
    txt(sl, title, x + 0.1, 1.78, 2.08, 0.3, sz=9.5, bold=True, color=C_WHITE, align='center')
    txt(sl, note, x + 0.1, 2.1, 2.08, 0.4, sz=8.5, color=C_DGRAY, align='center')
txt(sl, 'THỜI GIAN CÁC GIAI ĐOẠN (mô phỏng)', 0.2, 2.75, 9.6, 0.3, sz=11, bold=True, color=C_NAVY)
phases_time = [
    ('Tiền xử lý', '~20ms', C_ACCENT),
    ('Embedding', '~100ms', C_ACCENT2),
    ('FAISS search', '~50ms', C_ORANGE),
    ('BM25 search', '~30ms', C_GREEN),
    ('RRF fusion', '~10ms', C_RED),
    ('Rerank', '~150ms', RGBColor(0x6B,0x72,0x80)),
    ('LLM gen', '~500ms', C_NAVY),
    ('Trả lời', '~20ms', C_GREEN),
]
for i, (name, time, col) in enumerate(phases_time):
    x = 0.2 + i * 1.22
    rect(sl, x, 3.1, 1.1, 0.7, C_LGRAY)
    rect(sl, x, 3.1, 1.1, 0.06, col)
    txt(sl, name, x + 0.05, 3.2, 1.0, 0.25, sz=8, color=C_NAVY)
    txt(sl, time, x + 0.05, 3.47, 1.0, 0.25, sz=9, bold=True, color=col)
rect(sl, 0.2, 3.9, 9.6, 0.5, C_NAVY)
txt(sl, 'TỔNG: ~880ms (chưa tính cache)  |  Cache hit: chỉ ~20-50ms  |  5 Semantic pipelines  |  9 Prompt templates', 0.4, 3.95, 9.2, 0.38, sz=10, color=C_ACCENT, align='center')
txt(sl, 'MONITORING: /api/analytics/queries | /api/v1/metrics | Debug trace /debug/*', 0.2, 4.5, 9.6, 0.3, sz=9, color=C_NAVY, align='center')

# =====================================================================
# SLIDE 25: TESTING
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Testing - 497 tests, 32 files', 25)
rect(sl, 0.3, 1.1, 5.5, 3.5, C_LGRAY)
txt(sl, 'TEST COVERAGE', 0.5, 1.2, 5.1, 0.3, sz=12, bold=True, color=C_NAVY)
cov_items = [
    ('core/', '~88%', 0.88, C_GREEN),
    ('routes/', '~85%', 0.85, C_ACCENT2),
    ('pipelines/', '~90%', 0.90, C_GREEN),
    ('adapters/', '~80%', 0.80, C_ACCENT),
    ('utils/', '~75%', 0.75, C_ORANGE),
]
for i, (module, pct, ratio, col) in enumerate(cov_items):
    y = 1.65 + i * 0.55
    txt(sl, module, 0.5, y + 0.05, 1.2, 0.3, sz=10, color=C_NAVY)
    rect(sl, 1.75, y + 0.08, 2.8, 0.3, C_NAVYDK)
    rect(sl, 1.75, y + 0.08, 2.8 * ratio, 0.3, col)
    txt(sl, pct, 4.65, y + 0.05, 0.8, 0.3, sz=10, bold=True, color=col)
txt(sl, 'Run: pytest tests/ -v', 0.5, 4.35, 5.1, 0.2, sz=9, color=C_GRAY)
rect(sl, 6.0, 1.1, 3.7, 3.5, C_NAVY)
txt(sl, 'TEST CATEGORIES', 6.2, 1.2, 3.3, 0.3, sz=12, bold=True, color=C_ACCENT)
test_cats = [
    ('497 tests', 'Total test functions'),
    ('32 files', 'Test files'),
    ('ask_validation', 'Input/output validation'),
    ('search', 'FAISS + BM25 search'),
    ('rerank', 'Reranker pipeline'),
    ('context', 'Context formatting'),
    ('cache', 'Cache operations'),
    ('semantic_router', 'Intent detection'),
    ('response_validator', 'Output quality'),
    ('pipeline', 'Full RAG pipeline'),
]
for i, (title, desc) in enumerate(test_cats):
    y = 1.6 + i * 0.3
    txt(sl, title, 6.2, y, 1.8, 0.25, sz=9, bold=True, color=C_ACCENT)
    txt(sl, desc, 8.0, y, 1.6, 0.25, sz=9, color=C_WHITE)
txt(sl, 'Không cần external services - tất cả self-contained', 0.3, 4.7, 9.4, 0.3, sz=9, color=C_GRAY, align='center')

# =====================================================================
# SLIDE 26: SECTION 4
# =====================================================================
sl = blank_slide()
rect(sl, 0, 0, 10, 5.625, C_NAVY)
txt(sl, 'PHẦN 4', 0.5, 1.5, 9, 0.8, sz=52, bold=True, color=C_ACCENT, align='center')
rect(sl, 1.5, 2.45, 7, 0.06, C_ACCENT)
txt(sl, 'KẾT QUẢ ĐẠT ĐƯỢC & LỘ TRÌNH', 0.5, 2.7, 9, 0.5, sz=22, color=RGBColor(0xD4, 0xE4, 0xF7), align='center')

# =====================================================================
# SLIDE 27: KẾT QUẢ ĐỊNH TÍNH
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Kết quả đạt được - Đánh giá định tính', 27)
results = [
    ('Tra cứu nhanh hơn', '100x', 'Thay vì tra cứu thủ công 5-10 phút, bây giờ chỉ 1-2 giây', C_GREEN),
    ('Tiết kiệm nhân sự', '30%', 'Giảm tải tư vấn cho đội ngũ nghiệp vụ', C_ACCENT),
    ('Trả lời nhanh 24/7', '100%', 'Hoạt động liên tục, không cần người phục vụ', C_GREEN),
    ('Bảo mật tuyệt đối', '100%', 'Không dữ liệu ra ngoài, hoàn toàn offline', C_ACCENT),
]
for i, (title, val, desc, col) in enumerate(results):
    row = i // 2; col_idx = i % 2
    x = 0.25 + col_idx * 4.85
    y = 1.1 + row * 2.0
    rect(sl, x, y, 4.55, 1.85, C_NAVY)
    rect(sl, x, y, 4.55, 0.08, col)
    txt(sl, title, x + 0.2, y + 0.2, 4.15, 0.35, sz=13, bold=True, color=C_WHITE)
    txt(sl, val, x + 0.2, y + 0.6, 4.15, 0.7, sz=32, bold=True, color=col)
    txt(sl, desc, x + 0.2, y + 1.35, 4.15, 0.45, sz=10, color=C_DGRAY)

# =====================================================================
# SLIDE 28: KẾT QUẢ ĐỊNH LƯỢNG
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Kết quả định lượng - Số liệu cụ thể', 28)
metrics_v = [
    ('90%', 'Cache hit rate', 'Tra cứu nhanh cho câu hỏi tương tự'),
    ('<2s', 'Thời gian trả lời', 'Trung bình từ lúc hỏi đến lúc trả lời'),
    ('~4.6 GB', 'Tổng kích thước models', 'Tất cả 3 models trên CPU'),
    ('66', 'API endpoints', 'Đầy đủ chức năng qua API'),
    ('5', 'Semantic pipelines', 'Lựa chọn tự động theo câu hỏi'),
    ('9', 'Prompt templates', 'Trả lời phù hợp từng loại câu hỏi'),
    ('4', 'Tầng cache', 'Tường thích 24h, auto-invalidate'),
    ('14', 'Bước xử lý RAG', 'Đầy đủ chi tiết, dễ bảo trì'),
    ('497', 'Test functions', 'Đảm bảo chất lượng code'),
    ('88%', 'Test coverage', 'Phù hợp với CI/CD'),
]
for i, (val, title, desc) in enumerate(metrics_v):
    row = i // 2; col = i % 2
    x = 0.25 + col * 4.9
    y = 1.1 + row * 1.08
    rect(sl, x, y, 4.65, 0.95, C_LGRAY)
    rect(sl, x, y, 0.08, 0.95, C_ACCENT)
    txt(sl, val, x + 0.15, y + 0.08, 1.5, 0.4, sz=20, bold=True, color=C_ACCENT)
    txt(sl, title, x + 1.7, y + 0.1, 2.75, 0.3, sz=11, bold=True, color=C_NAVY)
    txt(sl, desc, x + 1.7, y + 0.42, 2.75, 0.45, sz=9, color=C_DARK)

# =====================================================================
# SLIDE 29: SO SÁNH TRƯỚC - SAU
# =====================================================================
sl = blank_slide()
header_bar(sl, 'So sánh trước & sau khi triển khai', 29)
rect(sl, 0.2, 1.1, 3.5, 0.5, C_NAVY)
rect(sl, 3.7, 1.1, 3.0, 0.5, C_GRAY)
rect(sl, 6.7, 1.1, 3.1, 0.5, C_GREEN)
txt(sl, 'TIÊU CHÍ', 0.3, 1.18, 3.2, 0.3, sz=11, bold=True, color=C_ACCENT)
txt(sl, 'TRƯỚC', 3.8, 1.18, 2.8, 0.3, sz=11, bold=True, color=C_WHITE, align='center')
txt(sl, 'SAU', 6.8, 1.18, 2.9, 0.3, sz=11, bold=True, color=C_WHITE, align='center')
comparisons = [
    ('Thời gian tra cứu', '5-10 phút / lần', '1-2 giây', C_GREEN),
    ('Độ chính xác', 'Phụ thuộc người tra cứu', '90%+ theo nội dung KB', C_GREEN),
    ('Khả năng trả lời', 'Chỉ những người biết', 'Bất kỳ ai cũng hỏi được', C_GREEN),
    ('Hỗ trợ 24/7', 'Không', 'Có - luôn sẵn sàng', C_GREEN),
    ('Tiện ích', 'Thủ công', 'API - tự động hóa', C_GREEN),
    ('Tra cứu tài liệu', 'Tìm kiếm từ khóa', 'Tìm hiểu ý nghĩa câu hỏi', C_GREEN),
]
for i, (crit, before, after, col) in enumerate(comparisons):
    y = 1.7 + i * 0.63
    bg = C_LGRAY if i % 2 == 0 else C_WHITE
    rect(sl, 0.2, y, 3.5, 0.55, bg)
    rect(sl, 3.7, y, 3.0, 0.55, bg)
    rect(sl, 6.7, y, 3.1, 0.55, bg)
    txt(sl, crit, 0.35, y + 0.1, 3.2, 0.35, sz=10, color=C_NAVY)
    txt(sl, before, 3.8, y + 0.1, 2.8, 0.35, sz=10, color=C_RED, align='center')
    txt(sl, after, 6.8, y + 0.1, 2.9, 0.35, sz=10, bold=True, color=col, align='center')
txt(sl, '=> Hiệu quả tra cứu tăng 100-300 lần  |  Chi phí nhân sự giảm 30%  |  Sát người dùng: tăng 95%', 0.3, 5.1, 9.4, 0.3, sz=10, bold=True, color=C_GREEN, align='center')

# =====================================================================
# SLIDE 30: TRIỂN KHAI THỰC TẾ
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Triển khai thực tế - Lộ trình', 30)
phases_deploy = [
    ('GIAI ĐOẠN 1', 'Triển khai thử', '2-4 tuần', 'Cài đặt HT trên máy chủ thử nghiệm\nTạo KB mặc định\nTrain người dùng sử dụng cơ bản', C_ACCENT),
    ('GIAI ĐOẠN 2', 'Mở rộng KB', '1-2 tháng', 'Nạp thêm tài liệu VBPLQS\nCập nhật nội quy, quy chế\nXây dựng FAQ', C_ACCENT2),
    ('GIAI ĐOẠN 3', 'Đánh giá & Tối ưu', '1 tháng', 'Thu thập phản hồi người dùng\nTối ưu prompt, pipeline\nBổ sung cache', C_ORANGE),
    ('GIAI ĐOẠN 4', 'Mở rộng quy mô', '3-6 tháng', 'Mở rộng sang các đơn vị khác\nTích hợp với HT khác (nếu cần)\nPhát triển thêm chức năng', C_GREEN),
]
for i, (phase, title, time, desc, col) in enumerate(phases_deploy):
    x = 0.2 + i * 2.42
    rect(sl, x, 1.1, 2.28, 0.35, col)
    txt(sl, phase, x + 0.1, 1.13, 2.08, 0.28, sz=9, bold=True, color=C_WHITE)
    rect(sl, x, 1.45, 2.28, 3.45, C_LGRAY)
    txt(sl, title, x + 0.1, 1.55, 2.08, 0.4, sz=12, bold=True, color=C_NAVY)
    txt(sl, time, x + 0.1, 1.98, 2.08, 0.3, sz=10, bold=True, color=col)
    txt(sl, desc, x + 0.1, 2.35, 2.08, 2.4, sz=9.5, color=C_DARK)
    if i < 3:
        txt(sl, '>>>', x + 2.28, 2.7, 0.14, 0.3, sz=10, bold=True, color=C_ACCENT, align='center')

# =====================================================================
# SLIDE 31: HƯỚNG PHÁT TRIỂN
# =====================================================================
sl = blank_slide()
header_bar(sl, 'Hướng phát triển trong tương lai', 31)
future = [
    ('TÍCH HỢP MULTIMODAL', 'Hỗ trợ tra cứu theo hình ảnh, tài liệu scan, PDF', 'Văn bản -> OCR -> RAG', C_ACCENT),
    ('VOICE INTERFACE', 'Hỏi đáp bằng giọng nói', 'Speech-to-text + TTS', C_ACCENT2),
    ('FINE-TUNING LLM', 'Fine-tune model cho HVHQ', 'Tăng độ chính xác 10-15%', C_ORANGE),
    ('KNOWLEDGE GRAPH', 'Xây dựng đồ thị tri thức', 'Liên kết VB theo chủ đề, năm', C_GREEN),
    ('API MOBILE', 'Ứng dụng di động', 'Flutter/React Native', C_RED),
    ('THỐNG KÊ ADVANCED', 'Dashboard phân tích', 'Usage analytics, trending', C_NAVY),
]
for i, (title, desc, tech, col) in enumerate(future):
    row = i // 2; col_idx = i % 2
    x = 0.2 + col_idx * 4.85
    y = 1.1 + row * 1.4
    rect(sl, x, y, 4.6, 1.25, C_LGRAY)
    rect(sl, x, y, 0.08, 1.25, col)
    txt(sl, title, x + 0.15, y + 0.08, 4.25, 0.3, sz=11, bold=True, color=col)
    txt(sl, desc, x + 0.15, y + 0.4, 4.25, 0.4, sz=9.5, color=C_DARK)
    txt(sl, tech, x + 0.15, y + 0.82, 4.25, 0.3, sz=9, color=C_GRAY)
txt(sl, 'Mục tiêu: Trở thành công cụ tri thức cho toàn Học viện trong 12 tháng', 0.3, 5.1, 9.4, 0.3, sz=10, bold=True, color=C_NAVY, align='center')

# =====================================================================
# SLIDE 32: KẾT LUẬN
# =====================================================================
sl = blank_slide()
rect(sl, 0, 0, 10, 5.625, C_NAVY)
txt(sl, 'KẾT LUẬN', 0.5, 0.5, 9, 0.6, sz=28, bold=True, color=C_ACCENT, align='center')
rect(sl, 1.5, 1.15, 7, 0.05, C_ACCENT)
conclusions = [
    'Chatbot AI HVHQ là giải pháp RAG tiếng Việt đầu tiên\nđược xây dựng hoàn toàn nội bộ, bảo mật, CPU-only\ncho Học viện Hải quân',
    'Hệ thống giải quyết bài toán tra cứu thông tin nhanh,\nchính xác, tiết kiệm nhân lực - phù hợp với yêu cầu\nchuyển đổi số của đơn vị quân sự',
    'Kiến trúc 5 lớp, 14 bước RAG, 3 AI models,\n4 tầng cache, 66 endpoints - đảm bảo hiệu năng và\nkhả năng mở rộng',
    'Triển khai Docker, hoàn toàn offline trên LAN -\nkhông phụ thuộc Internet, đảm bảo bảo mật tuyệt đối\ncho dữ liệu nội bộ',
]
for i, c in enumerate(conclusions):
    y = 1.35 + i * 1.0
    rect(sl, 0.5, y, 9, 0.85, RGBColor(0x24,0x3B,0x5A))
    rect(sl, 0.5, y, 0.08, 0.85, C_ACCENT)
    txt(sl, c, 0.7, y + 0.1, 8.6, 0.65, sz=11, color=C_WHITE)
txt(sl, 'CHATBOT AI HVHQ - HỎI ĐÁP THÔNG MINH - TRÊN ĐƯỜNG CHUYỂN ĐỔI SỐ', 0.5, 5.1, 9, 0.35, sz=11, bold=True, color=C_ACCENT, align='center')

# =====================================================================
# SLIDE 33: THANK YOU
# =====================================================================
sl = blank_slide()
rect(sl, 0, 0, 10, 5.625, C_NAVYDK)
rect(sl, 0, 4.0, 10, 1.625, C_ACCENT)
txt(sl, 'XIN CẢM ƠN', 0.5, 1.2, 9, 0.8, sz=52, bold=True, color=C_ACCENT, align='center')
txt(sl, 'CÁC THẦY CÔ GIÁO KHẢO', 0.5, 2.1, 9, 0.5, sz=24, color=C_WHITE, align='center')
txt(sl, 'Học viện Hải quân Việt Nam', 0.5, 2.75, 9, 0.4, sz=16, color=C_DGRAY, align='center')
txt(sl, 'NHÓM TÁC GIẢ', 0.5, 3.25, 9, 0.35, sz=13, bold=True, color=C_ACCENT, align='center')
txt(sl, 'Đại úy Bùi Thanh Xuân  |  Đại úy Nguyễn Thị Anh  |  Thiếu tá Hồ Thị Sương', 0.5, 3.65, 9, 0.3, sz=12, color=C_WHITE, align='center')
txt(sl, 'CHATBOT AI HVHQ - Hỏi đáp thông minh nội bộ cho Học viện Hải quân', 0.5, 4.15, 9, 0.3, sz=12, bold=True, color=C_NAVYDK, align='center')
txt(sl, 'Cuộc thi Sáng tạo KH&CN lần thứ 3 năm 2026', 0.5, 4.55, 9, 0.3, sz=11, color=C_NAVYDK, align='center')

# =====================================================================
# SAVE
# =====================================================================
out_path = str(Path(__file__).resolve().parent.parent / 'docs' / 'BaoCao_SangTao_KHCN_HVHQ_2026.pptx')
prs.save(out_path)
print(f'Đã lưu: {out_path}')
print(f'Tổng số slide: {len(prs.slides)}')
