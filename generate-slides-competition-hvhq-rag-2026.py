# -*- coding: utf-8 -*-
"""
HVHQ RAG Chatbot Competition Slides Generator 2026
Generates a professional 29-slide PowerPoint presentation.
"""
import sys
sys.stdout.reconfigure(encoding="utf-8")

import os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree

# ─────────────────────────────────────────────
# COLORS — Enhanced Vibrant Palette
# ─────────────────────────────────────────────
NAVY         = RGBColor(0x00, 0x26, 0x64)   # #002664  Primary navy
NAVY_DEEP    = RGBColor(0x00, 0x16, 0x4A)   # #00164A  Deep navy
NAVY_LIGHT   = RGBColor(0x1E, 0x27, 0x61)   # #1E2761  Navy light
ROYAL_BLUE  = RGBColor(0x00, 0x50, 0xC8)   # #0050C8  Vibrant blue for accents
CYAN_BRIGHT = RGBColor(0x00, 0xB0, 0xFF)   # #00B0FF  Bright cyan
GOLD        = RGBColor(0xFF, 0xD7, 0x00)   # #FFD700  Gold accent
AMBER       = RGBColor(0xFF, 0xBF, 0x00)   # #FFBF00  Warm amber
WHITE       = RGBColor(0xFF, 0xFF, 0xFF)
DARK_TEXT   = RGBColor(0x1A, 0x1A, 0x2E)  # Dark for text on light bg
MID_TEXT    = RGBColor(0x33, 0x33, 0x55)  # Mid-tone text
GRAY_TEXT   = RGBColor(0x55, 0x55, 0x66)   # Gray for subtle text
LIGHT_GRAY   = RGBColor(0xF0, 0xF2, 0xF7)   # Light gray bg
GREEN       = RGBColor(0x00, 0x8A, 0x3E)   # #008A3E  Vibrant green
GREEN_LIGHT = RGBColor(0x4C, 0xAF, 0x50)   # #4CAF50  Light green
RED_ACCENT  = RGBColor(0xD3, 0x2F, 0x2F)   # #D32F2F  Strong red
ORANGE      = RGBColor(0xF5, 0x7C, 0x00)   # #F57C00  Vibrant orange
TEAL       = RGBColor(0x00, 0x89, 0x7B)   # #00897B  Vibrant teal
PURPLE      = RGBColor(0x6A, 0x1B, 0x9A)   # #6A1B9A  Purple accent

# ─────────────────────────────────────────────
# LAYOUT
# ─────────────────────────────────────────────
SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)
DIAGRAM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diagrams_competition")


# ─────────────────────────────────────────────
# HELPER FUNCTIONS
# ─────────────────────────────────────────────

def new_prs():
    prs = Presentation()
    prs.slide_width  = SLIDE_W
    prs.slide_height = SLIDE_H
    return prs


def add_bg(slide, color):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, l, t, w, h, fill_color, line_color=None, line_w=0):
    shape = slide.shapes.add_shape(
        1, l, t, w, h
    )  # MSO_SHAPE_TYPE.RECTANGLE = 1
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_w)
    else:
        shape.line.fill.background()
    return shape


def add_textbox(slide, text, l, t, w, h, font_size=12, bold=False,
                color=WHITE, align=PP_ALIGN.LEFT, wrap=True,
                italic=False, font_name=None):
    txbox = slide.shapes.add_textbox(l, t, w, h)
    tf = txbox.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    if font_name:
        run.font.name = font_name
    return txbox


def add_picture(slide, img_path, l, t, w, h=None):
    if h:
        slide.shapes.add_picture(img_path, l, t, w, h)
    else:
        slide.shapes.add_picture(img_path, l, t, w)


def add_slide_number(slide, num):
    add_textbox(slide, str(num), Inches(12.7), Inches(7.1),
                Inches(0.5), Inches(0.3),
                font_size=9, color=GRAY_TEXT, align=PP_ALIGN.RIGHT)


def add_header_bar(slide, title, subtitle=None):
    # Navy header bar
    add_rect(slide, Inches(0), Inches(0), SLIDE_W, Inches(1.0), NAVY)
    # Gold underline
    add_rect(slide, Inches(0), Inches(1.0), SLIDE_W, Inches(0.06), GOLD)
    # Title text
    add_textbox(slide, title, Inches(0.3), Inches(0.12),
                Inches(12.7), Inches(0.55),
                font_size=24, bold=True, color=WHITE, align=PP_ALIGN.LEFT)
    if subtitle:
        add_textbox(slide, subtitle, Inches(0.3), Inches(0.62),
                    Inches(12.7), Inches(0.35),
                    font_size=12, color=MID_TEXT, align=PP_ALIGN.LEFT)


def add_footer(slide, text="HVHQ RAG Chatbot • Cuộc thi Sáng tạo KH&CN 2026"):
    # Thin gray line above footer
    add_rect(slide, Inches(0), Inches(7.15), SLIDE_W, Inches(0.02), LIGHT_GRAY)
    add_textbox(slide, text, Inches(0.3), Inches(7.18),
                Inches(12.0), Inches(0.28),
                font_size=8, color=GRAY_TEXT, align=PP_ALIGN.LEFT)


def add_section_label(slide, label, color=GOLD):
    add_rect(slide, Inches(0.3), Inches(1.25), Inches(2.5), Inches(0.35), color)
    add_textbox(slide, label, Inches(0.3), Inches(1.25),
                Inches(2.5), Inches(0.35),
                font_size=10, bold=True, color=NAVY_DEEP, align=PP_ALIGN.CENTER)


def add_divider_line(slide, l, t, w, color=GOLD, thickness=0.03):
    add_rect(slide, l, t, w, Inches(thickness), color)


def add_image_safe(slide, img_path, l, t, w, h, caption="", fallback_text=""):
    if os.path.exists(img_path):
        add_picture(slide, img_path, l, t, w, h)
    else:
        add_rect(slide, l, t, w, h, LIGHT_GRAY, line_color=GRAY_TEXT, line_w=0.5)
        add_textbox(slide, fallback_text or f"[{os.path.basename(img_path)}]",
                    l + Inches(0.1), t + Inches(0.1),
                    w - Inches(0.2), h - Inches(0.2),
                    font_size=9, color=GRAY_TEXT, align=PP_ALIGN.CENTER)


def add_slide(sld_layout):
    """Add a blank slide layout."""
    return sld_layout


# ─────────────────────────────────────────────
# SLIDE 1 — COVER (PREMIUM)
# ─────────────────────────────────────────────
def slide_cover(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, NAVY_DEEP)

    # Top gold bar
    add_rect(slide, Inches(0), Inches(0), SLIDE_W, Inches(0.15), GOLD)

    # Left decorative panel (semi-transparent effect via overlapping)
    add_rect(slide, Inches(0), Inches(0.15), Inches(3.8), Inches(7.35), NAVY_LIGHT)
    add_rect(slide, Inches(0.3), Inches(0.4), Inches(0.12), Inches(6.8), GOLD)

    # Competition label box (gold bg)
    add_rect(slide, Inches(4.0), Inches(0.6), Inches(5.33), Inches(0.55), GOLD)
    add_textbox(slide,
                "CUỘC THI SÁNG TẠO KH&CN CHO CÁN BỘ, GIẢNG VIÊN TRẻ VÀ HỌC VIÊN LẦN THỨ BA - NĂM 2026",
                Inches(4.05), Inches(0.62), Inches(5.23), Inches(0.51),
                font_size=9, bold=True, color=NAVY_DEEP, align=PP_ALIGN.CENTER)

    # Product name
    add_textbox(slide, "CHATBOT AI HỎI ĐÁP\nNộI Bộ HVHQ",
                Inches(4.0), Inches(1.5), Inches(9.0), Inches(1.6),
                font_size=44, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

    # Subtitle
    add_textbox(slide,
                "Hệ thống RAG tiếng Việt hoàn toàn Offline, chạy CPU\n"
                "Hỗ trợ tra cứu thông tin trên mạng LAN tại Học viện Hải quân",
                Inches(4.0), Inches(3.2), Inches(9.0), Inches(0.9),
                font_size=15, color=CYAN_BRIGHT, align=PP_ALIGN.CENTER)

    # Gold divider
    add_divider_line(slide, Inches(4.0), Inches(4.2), Inches(9.0), GOLD, 0.04)

    # Authors
    add_textbox(slide, "NHÓM TÁC GIẢ",
                Inches(4.0), Inches(4.3), Inches(9.0), Inches(0.35),
                font_size=13, bold=True, color=GOLD, align=PP_ALIGN.CENTER)

    add_textbox(slide,
                "Đại úy Bùi Thanh Xuân  •  Đại úy Nguyễn Thế Anh  •  Thiếu tá Hồ Thị Sương",
                Inches(4.0), Inches(4.65), Inches(9.0), Inches(0.4),
                font_size=11, color=WHITE, align=PP_ALIGN.CENTER)

    add_textbox(slide,
                "Khoa Kỹ thuật Cơ sở — Học viện Hải quân Việt Nam",
                Inches(4.0), Inches(5.05), Inches(9.0), Inches(0.35),
                font_size=11, color=CYAN_BRIGHT, align=PP_ALIGN.CENTER)

    add_textbox(slide,
                "Lĩnh vực: Công nghệ thông tin",
                Inches(4.0), Inches(5.4), Inches(9.0), Inches(0.35),
                font_size=10, color=GOLD, align=PP_ALIGN.CENTER)

    # Bottom gold bar
    add_rect(slide, Inches(0), Inches(7.35), SLIDE_W, Inches(0.15), GOLD)

    add_slide_number(slide, 1)


# ─────────────────────────────────────────────
# SLIDE 2 — TABLE OF CONTENTS
# ─────────────────────────────────────────────
def slide_toc(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "NỘI DUNG TRÌNH BÀY",
                   "Mục lục 8 phần chính của bài trình bày")
    add_footer(slide)

    sections = [
        ("01", "Bối cảnh", "Thực trạng & Tính cấp thiết"),
        ("02", "Kiến trúc", "Hệ thống 5 tầng phân lớp"),
        ("03", "Tìm kiếm", "Hybrid Search & Semantic Router"),
        ("04", "Giao diện", "Demo & Trải nghiệm người dùng"),
        ("05", "Kỹ thuật", "Điểm sáng tạo & Hiệu năng"),
        ("06", "Triển khai", "ROI, Bảo mật & Kế hoạch"),
        ("07", "Lộ trình", "Roadmap phát triển tương lai"),
        ("08", "Tóm tắt", "Kết luận & Cảm ơn"),
    ]

    # Two columns, 4 rows
    for idx, (num, title, subtitle) in enumerate(sections):
        col = idx % 2
        row = idx // 2
        x = Inches(0.4 + col * 6.5)
        y = Inches(1.2 + row * 1.45)

        # Number badge
        add_rect(slide, x, y, Inches(0.55), Inches(0.55), NAVY)
        add_textbox(slide, num, x, y, Inches(0.55), Inches(0.55),
                    font_size=14, bold=True, color=GOLD, align=PP_ALIGN.CENTER)

        # Title
        add_textbox(slide, title, x + Inches(0.65), y,
                    Inches(5.5), Inches(0.35),
                    font_size=14, bold=True, color=NAVY)
        # Subtitle
        add_textbox(slide, subtitle, x + Inches(0.65), y + Inches(0.35),
                    Inches(5.5), Inches(0.3),
                    font_size=10, color=GRAY_TEXT)

    add_slide_number(slide, 2)


# ─────────────────────────────────────────────
# SECTION DIVIDER TEMPLATE
# ─────────────────────────────────────────────
def slide_section_divider(prs, layout, section_num, title, subtitle=""):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, NAVY_DEEP)

    # Large section number
    add_textbox(slide, section_num,
                Inches(0.5), Inches(0.8),
                Inches(4.0), Inches(4.0),
                font_size=180, bold=True, color=NAVY_LIGHT, align=PP_ALIGN.LEFT)

    # Gold accent bar behind number
    add_rect(slide, Inches(0.4), Inches(1.5), Inches(0.15), Inches(4.5), GOLD)

    # Title
    add_textbox(slide, title,
                Inches(1.0), Inches(2.2),
                Inches(11.5), Inches(1.2),
                font_size=36, bold=True, color=WHITE, align=PP_ALIGN.LEFT)

    # Subtitle
    if subtitle:
        add_textbox(slide, subtitle,
                    Inches(1.0), Inches(3.5),
                    Inches(11.5), Inches(0.6),
                    font_size=16, color=CYAN_BRIGHT, align=PP_ALIGN.LEFT)

    # Gold line
    add_divider_line(slide, Inches(1.0), Inches(4.3), Inches(11.0), GOLD, 0.04)

    # Footer text
    add_textbox(slide, "CUỘC THI SÁNG TẠO KH&CN 2026",
                Inches(10.0), Inches(7.0),
                Inches(3.0), Inches(0.35),
                font_size=9, color=GRAY_TEXT, align=PP_ALIGN.RIGHT)

    return slide


# ─────────────────────────────────────────────
# SLIDE 3 — SECTION DIVIDER: BỐI CẢNH
# ─────────────────────────────────────────────
def slide_03_section_bc(prs, layout):
    slide = slide_section_divider(prs, layout, "01",
                          "TÍNH CẤP THIẾT",
                          "Thực trạng & Bối cảnh tại Học viện Hải quân")
    add_slide_number(slide, 3)


# ─────────────────────────────────────────────
# SLIDE 4 — TÍNH CẤP THIẾT
# ─────────────────────────────────────────────
def slide_04_necessity(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "TÍNH CẤP THIẾT CỦA HỆ THỐNG",
                   "4 thực trạng lớn tại Học viện Hải quân")
    add_footer(slide)

    problems = [
        ("01", "Khối lượng văn bản khổng lồ",
         "Quân sự, hành chính, nghiêmửu khoa học—hàng nghìn trang…"
         "đang phát triển một cách không kiểm soát."),
        ("02", "Tra cứu thủ công",
         "Nhân viên mất hàng giờ tìm kiếm thông tin trong kho tài liệu—"
         "vẫn chưa có công cụ hỗ trợ tra cứu thông minh."),
        ("03", "Không có kết nối Internet",
         "Môi trường mạng kín hoàn toàn—ngài liệu online không "
         "thể sử dụng, ChatGPT không truy cập được."),
        ("04", "Thông tin phân mảnh",
         "Mỗi phòng ban quản lý dữ liệu riêng biệt—"
         "không có hệ thống tìm kiếm tập trung nào."),
    ]

    policy_text = (
        "✓ Chỉ thị 02-CT/TW ngày 26/7/2019 của Ban Chấp hành TW\n"
        "✓ Nghị định 76/2019/NĐ-CP về Chính phủ điện tử\n"
        "✓ Quyết định 749/QĐ-TTg phê duyệt Chương trình "
        "Chuyển đổi số quốc gia\n"
        "✓ Chương trình số hóa của Bộ Quốc phòng\n"
        "✓ Nhu cầu cấp bảch: Tìm kiếm thông tin nhanh hơn, "
        "chính xác hơn, 24/7"
    )

    # Problem cards on left (0.4 to 9.0) — reduced spacing for breathing room
    for i, (num, title, desc) in enumerate(problems):
        y = Inches(1.15 + i * 1.38)
        # Accent left border
        add_rect(slide, Inches(0.4), y, Inches(0.06), Inches(1.25), NAVY)
        # Card bg
        add_rect(slide, Inches(0.46), y, Inches(8.24), Inches(1.25), LIGHT_GRAY,
                 line_color=GRAY_TEXT, line_w=0.25)
        # Number badge
        add_rect(slide, Inches(0.55), y + Inches(0.1), Inches(0.45), Inches(0.45), NAVY)
        add_textbox(slide, num, Inches(0.55), y + Inches(0.1),
                    Inches(0.45), Inches(0.45),
                    font_size=12, bold=True, color=GOLD, align=PP_ALIGN.CENTER)
        # Title
        add_textbox(slide, title, Inches(1.1), y + Inches(0.08),
                    Inches(7.5), Inches(0.35),
                    font_size=11, bold=True, color=NAVY)
        # Description
        add_textbox(slide, desc, Inches(1.1), y + Inches(0.45),
                    Inches(7.5), Inches(0.75),
                    font_size=9, color=DARK_TEXT)

    # Right: Policy box
    add_rect(slide, Inches(8.9), Inches(1.2), Inches(4.1), Inches(5.3), NAVY_DEEP)
    add_textbox(slide, "CHÍNH SÁCH LIÊN QUAN",
                Inches(8.9), Inches(1.2), Inches(4.1), Inches(0.45),
                font_size=11, bold=True, color=GOLD, align=PP_ALIGN.CENTER)
    add_divider_line(slide, Inches(9.1), Inches(1.7), Inches(3.7), GOLD, 0.02)
    add_textbox(slide, policy_text,
                Inches(9.1), Inches(1.8), Inches(3.7), Inches(4.6),
                font_size=10, color=CYAN_BRIGHT)

    add_slide_number(slide, 4)


# ─────────────────────────────────────────────
# SLIDE 5 — SO SÁNH GIẢI PHÁP
# ─────────────────────────────────────────────
def slide_05_comparison(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "SO SÁNH CÁC GIẢI PHÁP",
                   "Bảng đánh giá 6 giải pháp tra cứu thông tin")
    add_footer(slide)

    # Table header
    cols = [("Giải pháp", 2.3),
            ("Offline CPU", 1.4),
            ("Tiếng Việt", 1.4),
            ("RAG / Tri thức", 1.4),
            ("Giao diện Web", 1.4),
            ("Chi phí", 1.4),
            ("Điểm", 1.0)]

    headers = [c[0] for c in cols]
    col_ws  = [Inches(c[1]) for c in cols]
    total_w_in = sum(c[1] for c in cols)
    start_x = Inches((13.33 - total_w_in) / 2)
    row_h   = Inches(0.52)

    # Draw header row
    x = start_x
    for hdr, cw in zip(headers, col_ws):
        add_rect(slide, x, Inches(1.2), cw, Inches(0.5),
                 NAVY if hdr != "Giải pháp" else NAVY_DEEP)
        add_textbox(slide, hdr, x + Inches(0.05), Inches(1.22),
                    cw - Inches(0.1), Inches(0.46),
                    font_size=9, bold=True, color=GOLD, align=PP_ALIGN.CENTER)
        x += cw

    rows_data = [
        ("HVHQ RAG Chatbot\n(Our System)",  "Full",  "Native", "Yes",  "Yes",  "Thấp", "10/10", GREEN),
        ("ChatGPT / Gemini",                 "No",    "Native", "Yes",  "Yes",  "Cao",     "6/10",  RED_ACCENT),
        ("Elasticsearch + UI",               "Full",  "No",     "No",   "Yes",  "Trung bình", "5/10", ORANGE),
        ("SharePoint Search",                 "Full",  "Basic",  "No",   "Yes",  "Cao",     "4/10",  RED_ACCENT),
        ("Traditional File Search",            "Full",  "Basic",  "No",   "No",   "Thấp", "2/10", RED_ACCENT),
        ("Paid AI API Service",              "No",    "Native", "Yes",  "Yes",  "Rất cao", "7/10", ORANGE),
    ]
    # Mapping: ci -> color for Yes/No values
    STATUS_COLORS = {1: GREEN, 2: GREEN, 3: GREEN, 4: GREEN}  # Yes columns -> green

    for ri, row in enumerate(rows_data):
        y = Inches(1.72 + ri * row_h.inches)
        fill = LIGHT_GRAY if ri % 2 == 0 else WHITE
        x = start_x
        for ci, (val, cw) in enumerate(zip(row[:7], col_ws)):
            bg = NAVY_DEEP if ci == 0 else fill
            add_rect(slide, x, y, cw, row_h, bg)
            # Determine color
            if ci == 0:
                txt_color = GOLD
            elif ci == 6:
                txt_color = row[7]  # score color
            elif ci in STATUS_COLORS and str(val) == "Yes":
                txt_color = GREEN
            elif ci in STATUS_COLORS and str(val) == "No":
                txt_color = RED_ACCENT
            else:
                txt_color = DARK_TEXT
            add_textbox(slide, str(val), x + Inches(0.05), y + Inches(0.05),
                        cw - Inches(0.1), row_h - Inches(0.1),
                        font_size=8, bold=(ci == 0), color=txt_color,
                        align=PP_ALIGN.CENTER)
            x += cw

    # Bottom note
    add_rect(slide, Inches(0.4), Inches(6.85), Inches(12.5), Inches(0.22), GOLD)
    add_textbox(slide,
                "* HVHQ RAG Chatbot là giải pháp DUY NHẤT đáp ứng đầy đủ 4 tiêu chí: Offline + Tiếng Việt + RAG + Giao diện Web miễn phí",
                Inches(0.45), Inches(6.85), Inches(12.4), Inches(0.22),
                font_size=8, bold=True, color=NAVY_DEEP, align=PP_ALIGN.LEFT)

    add_slide_number(slide, 5)


# ─────────────────────────────────────────────
# SLIDE 6 — SECTION DIVIDER: KIẾN TRÚC
# ─────────────────────────────────────────────
def slide_06_section_kt(prs, layout):
    slide = slide_section_divider(prs, layout, "02",
                          "KIẾN TRÚC HỆ THỐNG",
                          "5 tầng phân lớp — Separation of Concerns")
    add_slide_number(slide, 6)


# ─────────────────────────────────────────────
# SLIDE 7 — KIẾN TRÚC TỔNG THỂ
# ─────────────────────────────────────────────
def slide_07_arch_overview(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "KIẾN TRÚC TỔNG THỂ HỆ THỐNG",
                   "5 tầng: Presentation → API → Core RAG → Search → Data")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "architecture_overview.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(12.7), Inches(5.8),
                   caption="Architecture Overview",
                   fallback_text="architecture_overview.png")

    add_slide_number(slide, 7)


# ─────────────────────────────────────────────
# SLIDE 8 — RAG PIPELINE 14 BƯỚC
# ─────────────────────────────────────────────
def slide_08_rag_pipeline(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "RAG PIPELINE — 14 BƯỜC HOÀN CHỈNH",
                   "Từ Indexing đến Response Generation")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "rag_pipeline.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(12.7), Inches(5.8),
                   caption="RAG Pipeline",
                   fallback_text="rag_pipeline.png")

    add_slide_number(slide, 8)


# ─────────────────────────────────────────────
# SLIDE 9 — CHI TIẾT PIPELINE
# ─────────────────────────────────────────────
def slide_09_pipeline_detail(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "CHI TIẾT PIPELINE — 10 GIAI ĐOẠN CHÍNH",
                   "Mô tả từng bước trong quy trình RAG")
    add_footer(slide)

    steps = [
        ("1", "Tiếp nhận Query",     "Người dùng nhập câu hỏi bằng tiếng Việt"),
        ("2", "Phân tích Intent",      "SemRouter phân loại: greeting/general/detailed/comparison"),
        ("3", "Hybrid Search",         "FAISS semantic + BM25 keyword, chạy song song"),
        ("4", "Topic Deduplication",   "Loại bỏ passage trùng lặp, giữ top-k unique"),
        ("5", "Score Gap Filter",      "Lọc kết quả yếu bằng ngưỡng động"),
        ("6", "Dynamic Sizing",       "Số passage tính theo độ dài query"),
        ("7", "BGE Re-ranker",        "Cross-encoder chấm điểm, sắp xếp relevance"),
        ("8", "Passage Compression",   "Nén passage, loại bỏ phần thừa"),
        ("9", "Context Formatting",   "Định dạng context với metadata, giới hạn token"),
        ("10", "LLM Generation",      "Streaming response ~14 tok/s trên CPU"),
    ]

    cols = 3
    card_w = Inches(4.0)
    card_h = Inches(1.4)
    gap_x  = Inches(0.25)
    start_x = Inches(0.4)
    start_y = Inches(1.15)

    # Vibrant palette — 4 distinct colors for visual variety
    CARD_COLORS = [NAVY, TEAL, ROYAL_BLUE, PURPLE]

    for idx, (num, title, desc) in enumerate(steps):
        col = idx % cols
        row = idx // cols
        x = start_x + col * (card_w + gap_x)
        y = start_y + row * (card_h + Inches(0.08))

        bg = CARD_COLORS[idx % len(CARD_COLORS)]
        add_rect(slide, x, y, card_w, card_h, bg)
        # Gold top accent
        add_rect(slide, x, y, card_w, Inches(0.05), GOLD)

        # Step badge
        add_rect(slide, x + Inches(0.08), y + Inches(0.1), Inches(0.4), Inches(0.4), GOLD)
        add_textbox(slide, num, x + Inches(0.08), y + Inches(0.1),
                    Inches(0.4), Inches(0.4),
                    font_size=11, bold=True, color=NAVY_DEEP, align=PP_ALIGN.CENTER)

        # Title
        add_textbox(slide, title, x + Inches(0.55), y + Inches(0.1),
                    card_w - Inches(0.65), Inches(0.42),
                    font_size=11, bold=True, color=GOLD)

        # Description
        add_textbox(slide, desc, x + Inches(0.12), y + Inches(0.58),
                    card_w - Inches(0.24), Inches(0.74),
                    font_size=9, color=RGBColor(0xCC, 0xDD, 0xFF))

    add_slide_number(slide, 9)


# ─────────────────────────────────────────────
# SLIDE 10 — SYSTEM OVERVIEW
# ─────────────────────────────────────────────
def slide_10_system_overview(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "TổNG QUAN HỆ THỐNG",
                   "Các chỉ số chính và tính năng nổi bật")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "system_overview.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(12.7), Inches(5.8),
                   caption="System Overview",
                   fallback_text="system_overview.png")

    add_slide_number(slide, 10)


# ─────────────────────────────────────────────
# SLIDE 11 — SECTION DIVIDER: TÌM KIẾM
# ─────────────────────────────────────────────
def slide_11_section_tk(prs, layout):
    slide = slide_section_divider(prs, layout, "03",
                          "HYBRID SEARCH &\nSEMANTIC ROUTER",
                          "Kết hợp tìm kiếm ngữ nghĩa và từ khóa")
    add_slide_number(slide, 11)


# ─────────────────────────────────────────────
# SLIDE 12 — KNOWLEDGE BASE BUILD
# ─────────────────────────────────────────────
def slide_12_kb_build(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "XÂY DỰNG KNOWLEDGE BASE",
                   "Quy trình 8 bước index tài liệu để sinh vector")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "knowledge_base_build.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(8.5), Inches(5.8),
                   caption="KB Build",
                   fallback_text="knowledge_base_build.png")

    # Right features
    add_rect(slide, Inches(9.0), Inches(1.2), Inches(4.0), Inches(5.8), LIGHT_GRAY,
             line_color=GRAY_TEXT, line_w=0.25)
    add_textbox(slide, "TÍNH NĂNG CHÍNH",
                Inches(9.1), Inches(1.3), Inches(3.8), Inches(0.4),
                font_size=12, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

    features = [
        "• Hỗ trợ nhiều định dạng: PDF, DOCX, MHTML, TXT",
        "• Multi-KB: Mỗi KB có index vector riêng biệt",
        "• Sentence Splitter giữ nguyên ngữ cảnh",
        "• BGE Embedding (onnx-runtime, CPU-only)",
        "• FAISS Index (IndexFlatIP) cho semantic search",
        "• BM25 Okapi với StopWord tiếng Việt",
        "• Passage compression giảm 30-40% token",
        "• Metadata tracking: source, page, chunk_id",
        "• Rebuild index online qua API",
        "• Embedding migration khi nâng cấp model",
    ]

    feat_text = "\n".join(features)
    add_textbox(slide, feat_text,
                Inches(9.1), Inches(1.8), Inches(3.8), Inches(5.0),
                font_size=9, color=DARK_TEXT)

    add_slide_number(slide, 12)


# ─────────────────────────────────────────────
# SLIDE 13 — HYBRID SEARCH & RERANKING
# ─────────────────────────────────────────────
def slide_13_hybrid_search(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "HYBRID SEARCH & RE-RANKING",
                   "Kết hợp FAISS semantic + BM25 keyword + BGE Re-ranker")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "hybrid_search.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(8.3), Inches(5.8),
                   caption="Hybrid Search",
                   fallback_text="hybrid_search.png")

    # Right metrics
    metrics = [
        ("Search", "Hybrid FAISS+BM25", "Alpha = 0.85, BM25 boost"),
        ("Rerank", "BGE Cross-Encoder", "Top-15 → Top-3 passages"),
        ("Context", "1200-char chunks", "Dynamic passage selection"),
        ("LLM", "3B Q4_K_M GGUF", "16384-token context window"),
    ]

    add_rect(slide, Inches(8.8), Inches(1.2), Inches(4.2), Inches(5.8), NAVY_DEEP)
    add_textbox(slide, "CHỎ SỐ HIỆU NĂNG",
                Inches(8.8), Inches(1.2), Inches(4.2), Inches(0.45),
                font_size=11, bold=True, color=GOLD, align=PP_ALIGN.CENTER)

    for i, (name, val, sub) in enumerate(metrics):
        y = Inches(1.8 + i * 1.3)
        add_rect(slide, Inches(9.0), y, Inches(3.8), Inches(1.1), NAVY)
        add_textbox(slide, name, Inches(9.1), y + Inches(0.05),
                    Inches(3.6), Inches(0.3),
                    font_size=9, color=CYAN_BRIGHT)
        add_textbox(slide, val, Inches(9.1), y + Inches(0.3),
                    Inches(3.6), Inches(0.45),
                    font_size=22, bold=True, color=GOLD)
        add_textbox(slide, sub, Inches(9.1), y + Inches(0.72),
                    Inches(3.6), Inches(0.3),
                    font_size=8, color=CYAN_BRIGHT)

    add_slide_number(slide, 13)


# ─────────────────────────────────────────────
# SLIDE 14 — SEMANTIC ROUTER
# ─────────────────────────────────────────────
def slide_14_semantic_router(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "SEMANTIC ROUTER — ĐỒNG BIẾN TÌM KIẾM",
                   "Phân loại query để chọn pipeline xử lý phù hợp")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "semantic_router.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(8.0), Inches(5.8),
                   caption="Semantic Router",
                   fallback_text="semantic_router.png")

    # Right pipeline table
    add_rect(slide, Inches(8.6), Inches(1.2), Inches(4.5), Inches(5.8), LIGHT_GRAY,
             line_color=GRAY_TEXT, line_w=0.25)
    add_textbox(slide, "ROUTING PIPELINE",
                Inches(8.7), Inches(1.3), Inches(4.3), Inches(0.4),
                font_size=11, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

    pipeline_rows = [
        ("Query Type",     "Strategy",                      "Alpha", "Top-K"),
        ("general",        "Broad KB search",               "0.75",  "5"),
        ("legal",          "Comprehensive legal citations", "0.70",  "8"),
        ("technical",      "Deep technical search",          "0.80",  "6"),
        ("comparison",     "Multi-KB joint search",         "0.75",  "10"),
        ("definition",     "Semantic concept search",        "0.85",  "4"),
    ]

    row_h2 = Inches(0.52)
    for ri, row_data in enumerate(pipeline_rows):
        y = Inches(1.82 + ri * row_h2.inches)
        bg = NAVY if ri == 0 else (NAVY_DEEP if ri % 2 == 1 else NAVY_LIGHT)
        add_rect(slide, Inches(8.7), y, Inches(4.3), row_h2, bg)
        col_ws2 = [Inches(1.4), Inches(1.5), Inches(0.8), Inches(0.6)]
        x2 = Inches(8.7)
        tc = GOLD if ri == 0 else CYAN_BRIGHT
        for ci2, (val, cw2) in enumerate(zip(row_data, col_ws2)):
            add_textbox(slide, val, x2 + Inches(0.05), y + Inches(0.06),
                        cw2 - Inches(0.1), row_h2 - Inches(0.12),
                        font_size=8, bold=(ri == 0), color=tc,
                        align=PP_ALIGN.CENTER)
            x2 += cw2

    add_slide_number(slide, 14)


# ─────────────────────────────────────────────
# SLIDE 15 — CACHE 4 TẦNG
# ─────────────────────────────────────────────
def slide_15_cache(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "CACHE 4 TẦNG — TỐI ƯU ĐỘ TRỄ",
                   "4-Level caching: Vector → BM25 → Query → Streaming Response")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "cache_4tier.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(8.2), Inches(5.8),
                   caption="Cache 4-Tier",
                   fallback_text="cache_4tier.png")

    # Right stat cards
    stats = [
        ("Tầng 1", "Vector Cache",    "Hit rate ~40%", "FAISS encoded vectors"),
        ("Tầng 2", "BM25 Cache",      "Hit rate ~25%", "Keyword term frequencies"),
        ("Tầng 3", "Query Cache",     "Hit rate ~15%", "Full query strings"),
        ("Tầng 4", "Response Cache",  "Hit rate ~10%", "LLM streaming response"),
    ]

    add_rect(slide, Inches(8.8), Inches(1.2), Inches(4.2), Inches(5.8), NAVY_DEEP)
    add_textbox(slide, "HIỆU SUẤT CACHE",
                Inches(8.8), Inches(1.2), Inches(4.2), Inches(0.45),
                font_size=11, bold=True, color=GOLD, align=PP_ALIGN.CENTER)

    for i, (tier, name, rate, desc) in enumerate(stats):
        y = Inches(1.8 + i * 1.35)
        colors_list = [TEAL, NAVY, ORANGE, GREEN]
        c = colors_list[i % len(colors_list)]
        add_rect(slide, Inches(9.0), y, Inches(3.8), Inches(1.15), c)
        add_textbox(slide, tier, Inches(9.1), y + Inches(0.05),
                    Inches(0.8), Inches(0.3),
                    font_size=9, bold=True, color=NAVY_DEEP)
        add_textbox(slide, name, Inches(9.9), y + Inches(0.05),
                    Inches(2.8), Inches(0.3),
                    font_size=10, bold=True, color=WHITE)
        add_textbox(slide, rate, Inches(9.1), y + Inches(0.35),
                    Inches(3.6), Inches(0.35),
                    font_size=18, bold=True, color=GOLD)
        add_textbox(slide, desc, Inches(9.1), y + Inches(0.72),
                    Inches(3.6), Inches(0.35),
                    font_size=8, color=CYAN_BRIGHT)

    add_slide_number(slide, 15)


# ─────────────────────────────────────────────
# SLIDE 16 — SECTION DIVIDER: HIỂN THỊ
# ─────────────────────────────────────────────
def slide_16_section_hien_thi(prs, layout):
    slide = slide_section_divider(prs, layout, "04",
                          "GIAO DIỆN &\nTRẢI NGHIỆM",
                          "Giao diện Web đơn giản — Không cần cài đặt")
    add_slide_number(slide, 16)


# ─────────────────────────────────────────────
# SLIDE 17 — GIAO DIỆN NGƯỜI DÙNG
# ─────────────────────────────────────────────
def slide_17_ui(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "GIAO DIỆN NGƯỜI DÙNG",
                   "Web UI đơn giản, chạy trên mọi trình duyệt")
    add_footer(slide)

    # Left: Features
    add_rect(slide, Inches(0.3), Inches(1.2), Inches(2.8), Inches(5.8), LIGHT_GRAY,
             line_color=GRAY_TEXT, line_w=0.25)
    add_textbox(slide, "TÍNH NĂNG",
                Inches(0.4), Inches(1.25), Inches(2.6), Inches(0.35),
                font_size=11, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

    left_features = [
        "Chat real-time",
        "Streaming response",
        "Copy/Markdown export",
        "Source citation click",
        "History session",
        "Multi-language support",
        "Dark/Light theme",
        "Responsive mobile",
    ]
    feat_txt = "\n".join([f"• {f}" for f in left_features])
    add_textbox(slide, feat_txt, Inches(0.4), Inches(1.65),
                Inches(2.6), Inches(5.2), font_size=9, color=DARK_TEXT)

    # Middle: index.html screenshot placeholder
    add_rect(slide, Inches(3.3), Inches(1.2), Inches(4.5), Inches(5.8), LIGHT_GRAY,
             line_color=NAVY, line_w=0.5)
    add_textbox(slide, "index.html", Inches(3.4), Inches(1.25),
                Inches(4.3), Inches(0.35),
                font_size=9, bold=True, color=GRAY_TEXT, align=PP_ALIGN.CENTER)
    add_textbox(slide, "[Trang chủ Hỏi đáp]", Inches(3.3), Inches(3.2),
                Inches(4.5), Inches(0.5),
                font_size=12, color=GRAY_TEXT, align=PP_ALIGN.CENTER)

    # Right: analytics.html screenshot placeholder
    add_rect(slide, Inches(8.1), Inches(1.2), Inches(4.9), Inches(5.8), LIGHT_GRAY,
             line_color=NAVY, line_w=0.5)
    add_textbox(slide, "analytics.html", Inches(8.2), Inches(1.25),
                Inches(4.7), Inches(0.35),
                font_size=9, bold=True, color=GRAY_TEXT, align=PP_ALIGN.CENTER)
    add_textbox(slide, "[Dashboard Phân tích]", Inches(8.1), Inches(3.2),
                Inches(4.9), Inches(0.5),
                font_size=12, color=GRAY_TEXT, align=PP_ALIGN.CENTER)

    # Bottom debug description (moved up to avoid footer overlap)
    add_rect(slide, Inches(0.3), Inches(6.55), Inches(12.7), Inches(0.3), NAVY_DEEP)
    add_textbox(slide,
                "Debug Dashboard: Theo dõi chi tiết từng bước pipeline RAG — "
                "Xem token usage, search scores, rerank results real-time",
                Inches(0.4), Inches(6.57), Inches(12.5), Inches(0.26),
                font_size=8, color=CYAN_BRIGHT, align=PP_ALIGN.LEFT)

    add_slide_number(slide, 17)


# ─────────────────────────────────────────────
# SLIDE 18 — DEMO HỆ THỐNG
# ─────────────────────────────────────────────
def slide_18_demo(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "DEMO HỆ THỐNG",
                   "3 kịch bản demo chính")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "demo_flow.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(7.8), Inches(5.8),
                   caption="Demo Flow",
                   fallback_text="demo_flow.png")

    # Right: 3 demo scenario cards
    scenarios = [
        ("Kịch bản 1", "Tra cứu Quân sự",
         "Hỏi về quy định, chế độ, thông tin quân nhân",
         GREEN),
        ("Kịch bản 2", "Phân tích So sánh",
         "So sánh 2 quy định, trả lời bằng bảng biểu",
         ORANGE),
        ("Kịch bản 3", "Tìm kiếm Nâng cao",
         "Sử dụng Semantic Router + Hybrid Search",
         TEAL),
    ]

    add_rect(slide, Inches(8.3), Inches(1.2), Inches(4.7), Inches(5.8), NAVY_DEEP)
    add_textbox(slide, "3 KỊCH BẢN DEMO",
                Inches(8.3), Inches(1.2), Inches(4.7), Inches(0.45),
                font_size=11, bold=True, color=GOLD, align=PP_ALIGN.CENTER)

    for i, (label, title, desc, color) in enumerate(scenarios):
        y = Inches(1.8 + i * 1.8)
        add_rect(slide, Inches(8.5), y, Inches(4.3), Inches(1.55), color)
        add_textbox(slide, label, Inches(8.6), y + Inches(0.05),
                    Inches(4.1), Inches(0.28),
                    font_size=8, bold=True, color=NAVY_DEEP)
        add_textbox(slide, title, Inches(8.6), y + Inches(0.35),
                    Inches(4.1), Inches(0.38),
                    font_size=13, bold=True, color=WHITE)
        add_textbox(slide, desc, Inches(8.6), y + Inches(0.78),
                    Inches(4.1), Inches(0.7),
                    font_size=9, color=CYAN_BRIGHT)

    add_slide_number(slide, 18)


# ─────────────────────────────────────────────
# SLIDE 19 — DEBUG & ANALYTICS
# ─────────────────────────────────────────────
def slide_19_debug_analytics(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "DEBUG & ANALYTICS",
                   "Theo dõi chi tiết pipeline RAG và phân tích hiệu năng")
    add_footer(slide)

    sessions = [
        {
            "name": "Session #a7f2c1 — Tra cứu Quy định 2024",
            "question": "Quy định về thời gian biên chế của sĩ quan dự bị?",
            "total_tokens": "1,247",
            "prompt_tokens": "892",
            "completion_tokens": "355",
            "search_time_ms": "187",
            "rerank_time_ms": "94",
            "total_time_ms": "2,841",
            "status": "SUCCESS",
            "status_color": GREEN,
        },
        {
            "name": "Session #b3d8e9 — So sánh Chế độ",
            "question": "So sánh chế độ biên chế và hợp đồng chuyên ngành?",
            "total_tokens": "2,103",
            "prompt_tokens": "1,521",
            "completion_tokens": "582",
            "search_time_ms": "203",
            "rerank_time_ms": "112",
            "total_time_ms": "4,215",
            "status": "SUCCESS",
            "status_color": GREEN,
        },
    ]

    card_h2 = Inches(2.1)
    for si, sess in enumerate(sessions):
        y = Inches(1.2 + si * (card_h2 + Inches(0.15)))
        add_rect(slide, Inches(0.3), y, Inches(12.7), card_h2, NAVY_DEEP)

        # Session name
        add_textbox(slide, sess["name"], Inches(0.45), y + Inches(0.05),
                    Inches(8.5), Inches(0.3),
                    font_size=10, bold=True, color=GOLD)

        # Question
        add_textbox(slide, "Q: " + sess["question"], Inches(0.45), y + Inches(0.35),
                    Inches(8.5), Inches(0.4),
                    font_size=9, color=CYAN_BRIGHT)

        # Metrics
        metrics_txt = (
            f"Tokens: {sess['total_tokens']} | "
            f"Prompt: {sess['prompt_tokens']} | "
            f"Completion: {sess['completion_tokens']}\n"
            f"Search: {sess['search_time_ms']}ms | "
            f"Re-rank: {sess['rerank_time_ms']}ms | "
            f"Total: {sess['total_time_ms']}ms"
        )
        add_textbox(slide, metrics_txt, Inches(0.45), y + Inches(0.85),
                    Inches(8.5), Inches(0.65),
                    font_size=8, color=CYAN_BRIGHT)

        # Status badge
        add_rect(slide, Inches(10.0), y + Inches(0.15),
                 Inches(2.8), Inches(0.45), sess["status_color"])
        add_textbox(slide, sess["status"],
                    Inches(10.0), y + Inches(0.15),
                    Inches(2.8), Inches(0.45),
                    font_size=11, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

        # Mini chart placeholder
        add_rect(slide, Inches(10.0), y + Inches(0.7),
                 Inches(2.8), Inches(1.2), NAVY)

    # Key insight
    add_rect(slide, Inches(0.3), Inches(6.7), Inches(12.7), Inches(0.35), TEAL)
    add_textbox(slide,
                "KEY INSIGHT: Token usage tỉ lệ nghịch với retrieval quality — "
                "Pipeline compression giảm 35% token mà không mất thông tin",
                Inches(0.45), Inches(6.72), Inches(12.5), Inches(0.3),
                font_size=8, bold=True, color=WHITE, align=PP_ALIGN.LEFT)

    add_slide_number(slide, 19)


# ─────────────────────────────────────────────
# SLIDE 20 — SECTION DIVIDER: KỸ THUẬT
# ─────────────────────────────────────────────
def slide_20_section_kt_tech(prs, layout):
    slide = slide_section_divider(prs, layout, "05",
                          "KỸ THUẬT &\nĐIỂM SÁNG TẠO",
                          "Các técniques độc đáo được áp dụng trong hệ thống")
    add_slide_number(slide, 20)


# ─────────────────────────────────────────────
# SLIDE 21 — TECHNIQUES
# ─────────────────────────────────────────────
def slide_21_techniques(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "ĐIỂM SÁNG TẠO KỸ THUẬT",
                   "4 técnique chính được nghiên cứu và triển khai")
    add_footer(slide)

    techniques = [
        (
            "Passage Compression",
            "Context-Aware Truncation",
            "Thay vì cắt đứt thô bạo, chunk được nén bằng "
            "cách phân tích semantic boundary — giữ nguyên mệnh đề, "
            "loại phần thừa. Giảm 30-40% token mà không mất ngữ cảnh."
        ),
        (
            "Topic Deduplication",
            "Max Marginal Relevance",
            "Sau hybrid search, thuật toán MMR loại bỏ các passage trùng lặp "
            "về mặt ngữ nghĩa. Giữ top-k unique topics, tăng diversity của context."
        ),
        (
            "Score Gap Filter",
            "Adaptive Thresholding",
            "Lọc bỏ kết quả search có score thấp hơn ngưỡng động "
            "(dynamic). Ngưỡng được tính theo khoảng cách phân bố "
            "của tập kết quả."
        ),
        (
            "Dynamic Sizing",
            "Query-Length-Aware k",
            "Số passage chọn được tính động theo độ dài query: "
            "ngắn (greeting) chọn 0, trung bình chọn 15, dài (comparison) chọn 25. "
            "Tối ưu token budget."
        ),
    ]

    card_w2 = Inches(6.1)
    card_h2 = Inches(2.2)
    gap2    = Inches(0.35)
    TECH_COLORS = [TEAL, ROYAL_BLUE, PURPLE, ORANGE]

    for idx, (name, eng, desc) in enumerate(techniques):
        col = idx % 2
        row = idx // 2
        x = Inches(0.35 + col * (card_w2 + gap2))
        y = Inches(1.15 + row * (card_h2 + Inches(0.25)))

        accent = TECH_COLORS[idx % len(TECH_COLORS)]
        add_rect(slide, x, y, card_w2, card_h2, NAVY)
        # Colored left accent border
        add_rect(slide, x, y, Inches(0.08), card_h2, accent)
        # Top accent line
        add_rect(slide, x, y, card_w2, Inches(0.06), accent)
        # Number badge
        add_rect(slide, x + Inches(0.15), y + Inches(0.12),
                 Inches(0.45), Inches(0.45), accent)
        add_textbox(slide, str(idx + 1), x + Inches(0.15), y + Inches(0.12),
                    Inches(0.45), Inches(0.45),
                    font_size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_textbox(slide, name, x + Inches(0.68), y + Inches(0.12),
                    card_w2 - Inches(0.78), Inches(0.45),
                    font_size=13, bold=True, color=GOLD)
        add_textbox(slide, eng, x + Inches(0.15), y + Inches(0.6),
                    card_w2 - Inches(0.3), Inches(0.32),
                    font_size=9, italic=True, color=AMBER)
        add_textbox(slide, desc, x + Inches(0.15), y + Inches(0.95),
                    card_w2 - Inches(0.3), Inches(1.15),
                    font_size=9, color=RGBColor(0xCC, 0xDD, 0xFF))

    add_slide_number(slide, 21)


# ─────────────────────────────────────────────
# SLIDE 22 — PERFORMANCE METRICS
# ─────────────────────────────────────────────
def slide_22_perf_metrics(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "HIỆU NĂNG HỆ THỐNG",
                   "Kết quả đo lường thực tế trên môi trường CPU")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "performance_metrics.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(12.7), Inches(5.8),
                   caption="Performance Metrics",
                   fallback_text="performance_metrics.png")

    add_slide_number(slide, 22)


# ─────────────────────────────────────────────
# SLIDE 23 — TECH STACK
# ─────────────────────────────────────────────
def slide_23_tech_stack(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "TECH STACK",
                   "Toàn bộ công nghệ được sử dụng trong hệ thống")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "tech_stack.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(12.7), Inches(5.8),
                   caption="Tech Stack",
                   fallback_text="tech_stack.png")

    add_slide_number(slide, 23)


# ─────────────────────────────────────────────
# SLIDE 24 — INNOVATIONS
# ─────────────────────────────────────────────
def slide_24_innovations(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "TÓM TẮT ĐIỂM SÁNG TẠO",
                   "Các đóng góp chính của hệ thống")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "innovation_summary.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(12.7), Inches(5.8),
                   caption="Innovation Summary",
                   fallback_text="innovation_summary.png")

    add_slide_number(slide, 24)


# ─────────────────────────────────────────────
# SLIDE 25 — SECTION DIVIDER: TRIỂN KHAI
# ─────────────────────────────────────────────
def slide_25_section_trien_khai(prs, layout):
    slide = slide_section_divider(prs, layout, "06",
                          "HIỆU QUẢ &\nTRIỂN KHAI",
                          "Đánh giá ROI, bảo mật và kế hoạch mở rộng")
    add_slide_number(slide, 25)


# ─────────────────────────────────────────────
# SLIDE 26 — ROI & SECURITY
# ─────────────────────────────────────────────
def slide_26_roi(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "ROI & SO SÁNH CHI PHÍ",
                   "Chi phí triển khai — So sánh với các giải pháp thay thế")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "security_comparison.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(8.0), Inches(5.8),
                   caption="Security Comparison",
                   fallback_text="security_comparison.png")

    # Right cost table
    add_rect(slide, Inches(8.5), Inches(1.2), Inches(4.5), Inches(5.8), LIGHT_GRAY,
             line_color=GRAY_TEXT, line_w=0.25)
    add_textbox(slide, "SO SÁNH CHI PHÍ",
                Inches(8.5), Inches(1.2), Inches(4.5), Inches(0.4),
                font_size=11, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

    cost_rows = [
        ("Giải pháp",              "Chi phí đầu tư",  "Chi phí vận hành/năm"),
        ("HVHQ RAG (Ours)",            "Miễn phí (tự host)",  "Server ~5-10 triệu/năm"),
        ("ChatGPT API",                "Miễn phí",           "150-500 triệu/năm"),
        ("Azure OpenAI",               "50 triệu",            "300-800 triệu/năm"),
        ("Elastic Cloud",              "30 triệu",            "150-400 triệu/năm"),
        ("Thuê chuyên gia AI",     "200-500 triệu",     "100-200 triệu/năm"),
    ]

    row_h3 = Inches(0.52)
    for ri, row in enumerate(cost_rows):
        y = Inches(1.7 + ri * row_h3.inches)
        bg = NAVY if ri == 0 else (LIGHT_GRAY if ri % 2 == 0 else WHITE)
        add_rect(slide, Inches(8.6), y, Inches(4.3), row_h3, bg)
        col_ws3 = [Inches(1.6), Inches(1.35), Inches(1.35)]
        x3 = Inches(8.6)
        for ci3, (val, cw3) in enumerate(zip(row, col_ws3)):
            tc = GOLD if ri == 0 else (GREEN if ci3 == 1 and ri == 1 else DARK_TEXT)
            add_textbox(slide, val, x3 + Inches(0.05), y + Inches(0.06),
                        cw3 - Inches(0.1), row_h3 - Inches(0.12),
                        font_size=8, bold=(ri == 0), color=tc,
                        align=PP_ALIGN.CENTER)
            x3 += cw3

    add_slide_number(slide, 26)


# ─────────────────────────────────────────────
# SLIDE 27 — ROADMAP
# ─────────────────────────────────────────────
def slide_27_roadmap(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, WHITE)
    add_header_bar(slide, "LỘ TRÌNH PHÁT TRIỂN",
                   "Kế hoạch mở rộng và nâng cấp hệ thống")
    add_footer(slide)

    img_path = os.path.join(DIAGRAM_DIR, "roadmap_timeline.png")
    add_image_safe(slide, img_path,
                   Inches(0.3), Inches(1.2),
                   Inches(12.7), Inches(5.8),
                   caption="Roadmap Timeline",
                   fallback_text="roadmap_timeline.png")

    add_slide_number(slide, 27)


# ─────────────────────────────────────────────
# SLIDE 28 — TÓM TẮT
# ─────────────────────────────────────────────
def slide_28_summary(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, NAVY_DEEP)

    # Title
    add_textbox(slide, "TỔNG KẾT DỰ ÁN",
                Inches(0.5), Inches(0.3), Inches(12.3), Inches(0.7),
                font_size=28, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_divider_line(slide, Inches(2.0), Inches(1.05), Inches(9.33), GOLD, 0.04)

    summary_cards = [
        ("Offline CPU",    "100% offline, không cần Internet, chạy hoàn toàn trên máy chủ HVHQ"),
        ("RAG Pipeline",   "14 bước từ indexing đến generation, hybrid search FAISS+BM25+BGE"),
        ("Tiếng Việt", "Hỗ trợ hoàn toàn tiếng Việt, Vietnamese embedding model"),
        ("4 Lớp Cache",  "Vector — BM25 — Query — Response, giảm latency đáng kể"),
        ("Web UI",         "Giao diện web đơn giản, streaming real-time, debug dashboard"),
        ("Chi phí thấp", "Self-hosted, zero API cost, phù hợp ngân sách quân đội"),
    ]

    card_w3 = Inches(3.9)
    card_h3 = Inches(1.85)
    for idx, (title, desc) in enumerate(summary_cards):
        col = idx % 3
        row = idx // 3
        x = Inches(0.5 + col * (card_w3 + Inches(0.27)))
        y = Inches(1.25 + row * (card_h3 + Inches(0.2)))

        add_rect(slide, x, y, card_w3, card_h3, NAVY)
        add_textbox(slide, title, x + Inches(0.1), y + Inches(0.1),
                    card_w3 - Inches(0.2), Inches(0.4),
                    font_size=13, bold=True, color=GOLD)
        add_divider_line(slide, x + Inches(0.1), y + Inches(0.55),
                         card_w3 - Inches(0.2), GOLD, 0.02)
        add_textbox(slide, desc, x + Inches(0.1), y + Inches(0.65),
                    card_w3 - Inches(0.2), Inches(1.1),
                    font_size=9, color=CYAN_BRIGHT)

    add_slide_number(slide, 28)


# ─────────────────────────────────────────────
# SLIDE 29 — CẢM ƠN
# ─────────────────────────────────────────────
def slide_29_thankyou(prs, layout):
    slide = prs.slides.add_slide(layout)
    add_bg(slide, NAVY_DEEP)

    # Top gold bar
    add_rect(slide, Inches(0), Inches(0), SLIDE_W, Inches(0.15), GOLD)

    # Large thank you
    add_textbox(slide, "CẢM ƠN QUÝ BAN\nGIÁM KHẢO!",
                Inches(0.5), Inches(1.5), Inches(12.3), Inches(2.0),
                font_size=44, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

    # Gold line
    add_divider_line(slide, Inches(2.0), Inches(3.6), Inches(9.33), GOLD, 0.04)

    # Authors
    add_textbox(slide, "NHÓM TÁC GIẢ — KHOA KỸ THUẬT CƠ SỞ",
                Inches(0.5), Inches(3.8), Inches(12.3), Inches(0.45),
                font_size=14, bold=True, color=GOLD, align=PP_ALIGN.CENTER)

    add_textbox(slide,
                "Học viện Hải quân — Năm 2026",
                Inches(0.5), Inches(4.3), Inches(12.3), Inches(0.4),
                font_size=12, color=CYAN_BRIGHT, align=PP_ALIGN.CENTER)

    # Competition label
    add_rect(slide, Inches(3.0), Inches(5.0), Inches(7.33), Inches(0.6), GOLD)
    add_textbox(slide,
                "CUỘC THI SÁNG TẠO KH&CN CHO CÁN BỘ, GIẢNG VIÊN TRẻ VÀ HỌC VIÊN LẦN THỨ BA - NĂM 2026",
                Inches(3.05), Inches(5.02), Inches(7.23), Inches(0.56),
                font_size=9, bold=True, color=NAVY_DEEP, align=PP_ALIGN.CENTER)

    # Bottom gold bar
    add_rect(slide, Inches(0), Inches(7.35), SLIDE_W, Inches(0.15), GOLD)

    add_slide_number(slide, 29)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    prs = new_prs()
    blank_layout = prs.slide_layouts[6]  # Blank layout

    # Generate all 29 slides
    slide_cover(prs, blank_layout)
    slide_toc(prs, blank_layout)
    slide_03_section_bc(prs, blank_layout)
    slide_04_necessity(prs, blank_layout)
    slide_05_comparison(prs, blank_layout)
    slide_06_section_kt(prs, blank_layout)
    slide_07_arch_overview(prs, blank_layout)
    slide_08_rag_pipeline(prs, blank_layout)
    slide_09_pipeline_detail(prs, blank_layout)
    slide_10_system_overview(prs, blank_layout)
    slide_11_section_tk(prs, blank_layout)
    slide_12_kb_build(prs, blank_layout)
    slide_13_hybrid_search(prs, blank_layout)
    slide_14_semantic_router(prs, blank_layout)
    slide_15_cache(prs, blank_layout)
    slide_16_section_hien_thi(prs, blank_layout)
    slide_17_ui(prs, blank_layout)
    slide_18_demo(prs, blank_layout)
    slide_19_debug_analytics(prs, blank_layout)
    slide_20_section_kt_tech(prs, blank_layout)
    slide_21_techniques(prs, blank_layout)
    slide_22_perf_metrics(prs, blank_layout)
    slide_23_tech_stack(prs, blank_layout)
    slide_24_innovations(prs, blank_layout)
    slide_25_section_trien_khai(prs, blank_layout)
    slide_26_roi(prs, blank_layout)
    slide_27_roadmap(prs, blank_layout)
    slide_28_summary(prs, blank_layout)
    slide_29_thankyou(prs, blank_layout)

    output_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "BaoCaoThuyetMinh_HVHQ_RAG_Slides_2026.pptx"
    )
    prs.save(output_path)
    print(f"Đã lưu: {output_path}")
    print(f"Tổng số slide: {len(prs.slides)}")


if __name__ == "__main__":
    main()
