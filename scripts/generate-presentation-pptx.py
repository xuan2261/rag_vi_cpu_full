# -*- coding: utf-8 -*-
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
prs = Presentation()
prs.slide_width = Inches(10)
prs.slide_height = Inches(5.625)
C_NAVY = RGBColor(0x1B, 0x2A, 0x4A)
C_ACCENT = RGBColor(0xC8, 0xA9, 0x51)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_LIGHT_GRAY = RGBColor(0xF0, 0xF4, 0xF8)
C_DARK = RGBColor(0x1F, 0x29, 0x37)
def bs(): return prs.slides.add_slide(prs.slide_layouts[6])
def r(sl, x, y, w, h, c):
    s = sl.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid(); s.fill.fore_color.rgb = c; s.line.fill.background(); return s
def t(sl, txt, x, y, w, h, sz=11, bold=False, c=None, align='left'):
    if c is None: c = C_DARK
    txb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = txb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]
    if align == 'center': p.alignment = PP_ALIGN.CENTER
    elif align == 'right': p.alignment = PP_ALIGN.RIGHT
    run = p.add_run(); run.text = txt; run.font.size = Pt(sz); run.font.bold = bold; run.font.color.rgb = c
    return txb

# === SLIDE 1: TITLE ===
sl = bs()
r(sl, 0, 0, 4, 5.625, RGBColor(0x0F, 0x1A, 0x2E))
r(sl, 0, 4.8, 10, 0.825, RGBColor(0xC8, 0xA9, 0x51))
r(sl, 0, 0, 0.12, 5.625, RGBColor(0xC8, 0xA9, 0x51))
t(sl, 'CUỘC THI SÁNG TẠO KH&CN', 0.5, 0.4, 9, 0.45, sz=13, bold=True, c=RGBColor(0xC8, 0xA9, 0x51), align='center')
t(sl, 'CHO CÁN BỘ, GIẢNG VIÊN TRẺ VÀ HỌC VIÊN LẦN THỨ BA NĂM 2026', 0.5, 0.75, 9, 0.35, sz=10, c=RGBColor(0xD4, 0xE4, 0xF7), align='center')
r(sl, 2, 1.25, 6, 0.04, RGBColor(0xC8, 0xA9, 0x51))
t(sl, 'CHATBOT AI HVHQ', 0.3, 1.5, 9.4, 1.1, sz=54, bold=True, c=C_WHITE, align='center')
t(sl, 'Hệ thống Hỏi đáp Thông minh nội bộ cho Học viện Hải quân', 0.5, 2.65, 9, 0.55, sz=20, c=RGBColor(0xD4, 0xE4, 0xF7), align='center')
t(sl, 'Xây dựng phần mềm Chatbot AI nội bộ hỗ trợ tra cứu thông tin trên mạng LAN tại Học viện Hải quân', 1, 3.25, 8, 0.6, sz=14, c=RGBColor(0x9C, 0xA3, 0xAF), align='center')
r(sl, 2, 3.95, 6, 0.04, RGBColor(0xC8, 0xA9, 0x51))
t(sl, 'NHÓM TÁC GIẢ', 0.5, 4.15, 9, 0.35, sz=11, bold=True, c=RGBColor(0xC8, 0xA9, 0x51), align='center')
t(sl, 'Đại úy Bùi Thanh Xuân  •  Đại úy Nguyễn Thị Anh  •  Thiếu tá Hồ Thị Sương', 0.5, 4.5, 9, 0.35, sz=13, c=C_WHITE, align='center')
t(sl, 'Học viện Hải quân Việt Nam  •  Lĩnh vực: Công nghệ thông tin', 0.5, 4.9, 9, 0.3, sz=11, c=RGBColor(0x9C, 0xA3, 0xAF), align='center')

# === SLIDE 2: PHẦN 1 ===
sl = bs()
r(sl, 0, 2.3, 10, 0.06, RGBColor(0xC8, 0xA9, 0x51))
t(sl, 'PHẦN 1', 0.5, 1.7, 9, 0.8, sz=44, bold=True, c=C_WHITE, align='center')
t(sl, 'TẠI SAO CẦN SẢN PHẨM NÀY?', 0.5, 2.6, 9, 0.5, sz=20, c=RGBColor(0xD4, 0xE4, 0xF7), align='center')
sl = content_slide('Bối cảnh & Thực trạng tại đơn vị')
pgnum(sl, 3)
r(sl, 0.3, 1.1, 4.4, 4.2, C_NAVY)
t(sl, 'BỐI CẢNH', 0.5, 1.25, 4, 0.4, sz=13, bold=True, c=RGBColor(0xC8, 0xA9, 0x51))
t(sl, 'Chuyển đổi số mạnh mẽ trong toàn quân theo tinh thần Nghị quyết 52-NQ/TW. Học viện Hải quân đối mặt nhu cầu tra cứu, khai thác thông tin từ kho tài liệu nội bộ ngày càng lớn. Cán bộ, giảng viên và học viên thường mất nhiều thời gian tra cứu quy định, nội quy, văn bản pháp luật quân sự theo cách thủ công.', 0.5, 1.7, 4, 3.4, sz=12, c=C_WHITE)
t(sl, '4 VẤN ĐỀ CẤP BÁCH', 5, 1.05, 4.7, 0.35, sz=13, bold=True, c=C_NAVY)
problems = [
    ('📁', 'Tài liệu nội bộ lớn, phân tán', 'Quy chế, nội quy, giáo trình lưu ở nhiều định dạng - không có công cụ tra cứu thống nhất'),
    ('🔍', 'Tra cứu thủ công, kém hiệu quả', 'Phải mở từng tài liệu, tìm kiếm bằng tay - máy tính không hiểu người dùng đang hỏi gì'),
    ('🔒', 'Thiếu giải pháp AI phù hợp', 'Chưa có hệ thống hỏi đáp tiếng Việt nào đáp ứng: bảo mật tuyệt đối và hiểu thuật ngữ quân sự'),
    ('👥', 'Gánh nặng tư vấn cho cán bộ', 'Câu hỏi thường gặp về quy định, thủ tục lặp đi lặp lại nhiều lần, tốn thời gian đội ngũ nghiệp vụ'),
]
for i, (ico, title, desc) in enumerate(problems):
    y = 1.5 + i * 1.0
    r(sl, 5, y, 4.7, 0.85, C_LIGHT_GRAY)
    r(sl, 5, y, 0.08, 0.85, RGBColor(0xC8, 0xA9, 0x51))
    t(sl, ico + ' ' + title, 5.2, y + 0.05, 4.3, 0.3, sz=11, bold=True, c=C_NAVY)
    t(sl, desc, 5.2, y + 0.35, 4.3, 0.45, sz=9.5, c=C_DARK)
