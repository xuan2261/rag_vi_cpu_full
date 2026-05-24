"""Generate professional diagrams for competition slides using matplotlib."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Arc
import matplotlib.patheffects as pe
import numpy as np
from matplotlib.patches import ArrowStyle

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diagrams_competition")
os.makedirs(OUT_DIR, exist_ok=True)

# ─── Palette ─────────────────────────────────────────────────────────────────
C_NAVY    = '#002664'
C_NAVY2   = '#00164A'
C_ICEBLUE = '#CADCFC'
C_GOLD    = '#FFD700'
C_WHITE   = '#FFFFFF'
C_DARK    = '#1A1A2E'
C_GRAY    = '#556688'
C_LGRAY   = '#E8ECF4'
C_GREEN   = '#2E7D32'
C_ORANGE  = '#FF8C00'
C_RED     = '#C62828'
C_TEAL    = '#00838F'

def save(fig, name):
    path = os.path.join(OUT_DIR, name)
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"  ✅ {name}")
    return path


# ═══════════════════════════════════════════════════════════════════════════════
# 1. ARCHITECTURE OVERVIEW
# ═══════════════════════════════════════════════════════════════════════════════
def make_architecture():
    fig, ax = plt.subplots(figsize=(16, 8))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 8)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    def box(ax, x, y, w, h, fc, text, tc=C_WHITE, title_size=9, body_size=7.5):
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05",
                              facecolor=fc, edgecolor=C_NAVY2, linewidth=1.5, zorder=2)
        ax.add_patch(rect)
        lines = text.strip().split('\n')
        y_pos = y + h * 0.78
        for li, line in enumerate(lines):
            weight = 'bold' if li == 0 else 'normal'
            ax.text(x + w/2, y_pos - li * h * 0.22, line,
                    ha='center', va='top', fontsize=body_size,
                    fontweight=weight, color=tc, zorder=3)

    def arrow(ax, x1, y1, x2, y2, color=C_NAVY2):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle='->', color=color,
                                   lw=1.5, connectionstyle='arc3,rad=0'))

    def label(ax, x, y, text, color=C_GOLD, size=8):
        ax.text(x, y, text, ha='center', va='center', fontsize=size,
                fontweight='bold', color=C_NAVY2, zorder=4,
                bbox=dict(boxstyle='round,pad=0.3', facecolor=color,
                         edgecolor=C_NAVY2, linewidth=1))

    # Row 1: Frontend
    box(ax, 5.5, 6.8, 5.0, 0.85, C_NAVY, "1. GIAO DIỆN\nindex.html | Analytics | Debug Dashboard", title_size=10)

    # Row 2: API Gateway
    box(ax, 0.2, 5.2, 15.6, 1.15, C_NAVY2, "2. API GATEWAY — FastAPI  •  14 routers  •  66 endpoints")
    sub_apis = [
        (0.4, 5.3, "ask.py\n/ask, /ask/stream"),
        (3.4, 5.3, "api_v1.py\n/api/v1/*"),
        (6.4, 5.3, "analytics.py\n/api/analytics/*"),
        (9.4, 5.3, "knowledge_base.py\n/kbs/*"),
        (12.4, 5.3, "debug.py\n/debug/*"),
    ]
    for bx, by, txt in sub_apis:
        box(ax, bx, by, 2.8, 0.85, C_NAVY, txt, body_size=7, tc=C_ICEBLUE)
    arrow(ax, 8, 6.8, 8, 6.07)

    # Row 3: Core Engine
    box(ax, 0.2, 3.35, 15.6, 1.55, C_NAVY, "3. CORE ENGINE  •  30 modules Python  •  Dependency Injection")
    core_modules = [
        (0.35, 3.45, "RAGConfig\nSingleton"),
        (3.1, 3.45, "RAGContext\nDI Container"),
        (5.85, 3.45, "search.py\nHybrid Search"),
        (8.6, 3.45, "cache.py\n4-Tier Cache"),
        (11.35, 3.45, "semantic_router.py\n5 Pipelines"),
        (14.1, 3.45, "response_\nvalidator"),
    ]
    for bx, by, txt in core_modules:
        box(ax, bx, by, 2.65, 0.85, C_NAVY2, txt, body_size=7, tc=C_ICEBLUE)
    for bx, by, _ in core_modules:
        ax.plot([bx + 1.325, bx + 1.325], [5.2, 5.35], color=C_NAVY2, lw=1.2)

    # Row 4: AI Models
    box(ax, 0.2, 1.7, 5.0, 1.35, C_GOLD, "4. AI MODELS  (~2.1 GB)\nqwen2.5-3b-instruct.Q4_K_M.gguf | vietnamese-bi-encoder | bge-reranker", tc=C_NAVY2, title_size=8.5)
    models = [
        (0.3, 1.78, "LLM\nQ4_K_M ~2GB"),
        (1.95, 1.78, "Embedding\n~517 MB"),
        (3.6, 1.78, "Reranker\n~1.5 GB"),
    ]
    for bx, by, txt in models:
        box(ax, bx, by, 1.55, 0.8, C_NAVY, txt, body_size=7.5, tc=C_WHITE)
    arrow(ax, 2.7, 3.35, 2.7, 3.05)

    # Row 4: Data
    box(ax, 5.7, 1.7, 10.1, 1.35, C_NAVY2, "5. DATA LAYER  — Lưu trữ nội bộ hoàn toàn, không ra Internet")
    data_items = [
        (5.9, 1.78, "FAISS Index\nSemantic Search"),
        (8.7, 1.78, "BM25 Index\nKeyword Search"),
        (11.5, 1.78, "Knowledge Bases\nPDF/DOCX/TXT"),
        (14.3, 1.78, "Metadata JSON\nĐiều/Khoản/Trang"),
    ]
    for bx, by, txt in data_items:
        box(ax, bx, by, 2.7, 0.8, C_NAVY, txt, body_size=7, tc=C_ICEBLUE)
    for bx, by, _ in data_items:
        ax.plot([bx + 1.35, bx + 1.35], [3.35, 3.05], color=C_NAVY2, lw=1.2)

    # Title
    ax.text(8, 7.65, "KIẾN TRÚC HỆ THỐNG 5 TẦNG — Chatbot AI HVHQ",
            ha='center', va='center', fontsize=14, fontweight='bold', color=C_NAVY)
    ax.text(8, 7.35, "Separation of Concerns • Dependency Injection • Hot-reload • Offline 100%",
            ha='center', va='center', fontsize=9, color=C_GRAY)
    ax.plot([0.3, 15.7], [7.18, 7.18], color=C_GOLD, lw=2)

    save(fig, "architecture_overview.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 2. RAG PIPELINE 14 STEPS
# ═══════════════════════════════════════════════════════════════════════════════
def make_pipeline():
    fig, ax = plt.subplots(figsize=(18, 7))
    ax.set_xlim(0, 18)
    ax.set_ylim(0, 7)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    steps = [
        (1.0, "1-2", "Validate\nInput", C_NAVY, "Pydantic\nOWASP"),
        (2.7, "3", "Session\nMemory", C_NAVY, "10 turns\n30min TTL"),
        (4.4, "4", "Semantic\nRouter", C_NAVY, "5 intent\npipelines"),
        (6.1, "5", "Cache\n4-Tier", C_ORANGE, "25-35%\nhit rate"),
        (7.8, "6", "FAISS\nSearch", C_NAVY, "top-50\nsemantic"),
        (9.5, "7", "BM25\nSearch", C_NAVY, "top-50\nkeyword"),
        (11.2, "8", "RRF\nFusion", C_NAVY, "α=0.85\nBM25_BOOST"),
        (12.9, "9", "BGE\nReranker", C_NAVY, "cross-encoder\ntop-15"),
        (14.6, "10-11", "Context\nFormat", C_NAVY, "16K tokens\nprompt YAML"),
        (16.3, "12", "LLM\nGenerate", C_NAVY2, "Streaming\n~14 tok/s"),
    ]

    box_h = 1.8
    box_w = 1.4
    y_main = 2.8

    for x, num, title, fc, sub in steps:
        rect = FancyBboxPatch((x - box_w/2, y_main), box_w, box_h,
                              boxstyle="round,pad=0.1",
                              facecolor=fc, edgecolor=C_NAVY2, linewidth=2, zorder=2)
        ax.add_patch(rect)
        ax.text(x, y_main + box_h * 0.82, num, ha='center', va='top',
                fontsize=7, fontweight='bold', color=C_GOLD, zorder=3)
        ax.text(x, y_main + box_h * 0.55, title, ha='center', va='top',
                fontsize=8, fontweight='bold', color=C_WHITE, zorder=3)
        ax.text(x, y_main + box_h * 0.22, sub, ha='center', va='top',
                fontsize=6.5, color=C_ICEBLUE, zorder=3)
        # Arrow
        if x < 16.3:
            ax.annotate('', xy=(x + box_w/2 + 0.15, y_main + box_h/2),
                        xytext=(x + box_w/2, y_main + box_h/2),
                        arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=1.5),
                        zorder=1)

    # Step 13-14 above
    extra_steps = [
        (14.6, "13", "Response\nValidator", C_NAVY, "Hallucination\ncheck"),
        (16.3, "14", "Save &\nReturn", C_GREEN, "Session\n+ sources"),
    ]
    for x, num, title, fc, sub in extra_steps:
        bx = x - box_w/2
        rect = FancyBboxPatch((bx, 5.1), box_w, box_h * 0.85,
                              boxstyle="round,pad=0.1",
                              facecolor=fc, edgecolor=C_NAVY2, linewidth=2, zorder=2)
        ax.add_patch(rect)
        ax.text(x, 5.1 + box_h*0.67, num, ha='center', va='top',
                fontsize=7, fontweight='bold', color=C_GOLD, zorder=3)
        ax.text(x, 5.1 + box_h*0.4, title, ha='center', va='top',
                fontsize=8, fontweight='bold', color=C_WHITE, zorder=3)
        ax.text(x, 5.1 + box_h*0.1, sub, ha='center', va='top',
                fontsize=6.5, color=C_ICEBLUE, zorder=3)
        ax.annotate('', xy=(x, 4.6), xytext=(x, 4.35),
                    arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=1.5), zorder=1)

    # Cache hit path
    ax.annotate('', xy=(5.9, 1.5), xytext=(6.1, 2.8),
                arrowprops=dict(arrowstyle='->', color=C_GREEN, lw=2.5,
                               connectionstyle='arc3,rad=0.3'), zorder=1)
    rect_hit = FancyBboxPatch((4.7, 0.5), 2.8, 1.1,
                               boxstyle="round,pad=0.1",
                               facecolor=C_GREEN, edgecolor='#1B5E20', lw=2, zorder=2)
    ax.add_patch(rect_hit)
    ax.text(6.1, 1.15, "✅ CACHE HIT", ha='center', va='center',
            fontsize=11, fontweight='bold', color=C_WHITE, zorder=3)
    ax.text(6.1, 0.72, "Trả lời ngay 5-50ms", ha='center', va='center',
            fontsize=8, color=C_WHITE, zorder=3)
    ax.annotate('', xy=(6.1, 1.61), xytext=(6.1, 2.8),
                arrowprops=dict(arrowstyle='->', color=C_GREEN, lw=1.5,
                               connectionstyle='arc3,rad=-0.2'), zorder=1)

    # Cache miss path
    ax.text(4.5, 2.5, "miss", ha='center', fontsize=7, color=C_RED, fontweight='bold')
    ax.text(4.5, 4.9, "miss", ha='center', fontsize=7, color=C_RED, fontweight='bold')

    # Title
    ax.text(9, 6.75, "RAG PIPELINE — 14 BƯỚC XỬ LÝ",
            ha='center', va='center', fontsize=14, fontweight='bold', color=C_NAVY)
    ax.text(9, 6.4, "Retrieval-Augmented Generation: Từ câu hỏi → Tìm kiếm → Sinh câu trả lời",
            ha='center', va='center', fontsize=9, color=C_GRAY)
    ax.plot([0.3, 17.7], [6.2, 6.2], color=C_GOLD, lw=2)

    save(fig, "rag_pipeline.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 3. KNOWLEDGE BASE BUILD
# ═══════════════════════════════════════════════════════════════════════════════
def make_kbbuild():
    fig, ax = plt.subplots(figsize=(16, 6))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 6)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    def kb_box(ax, x, y, w, h, fc, title, sub, tc=C_WHITE):
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.15",
                              facecolor=fc, edgecolor=C_NAVY2, linewidth=1.5, zorder=2)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h*0.75, title, ha='center', va='top',
                fontsize=9, fontweight='bold', color=tc, zorder=3)
        ax.text(x + w/2, y + h*0.35, sub, ha='center', va='top',
                fontsize=7.5, color=tc if fc != C_GOLD else C_NAVY2, zorder=3)

    # Nodes
    nodes = [
        (0.5, 3.0, 2.5, 1.5, C_NAVY2, "Tài liệu gốc", "PDF / DOCX / TXT\n(PyMuPDF, python-docx)"),
        (4.0, 3.0, 2.8, 1.5, C_NAVY, "Trích xuất văn bản", "Text extraction\n& cleaning"),
        (7.8, 3.0, 3.2, 1.5, C_NAVY, "Phân đoạn thông minh",
         "legal_chunk_article_based\nĐiều/Khoản/Điểm"),
        (12.0, 3.0, 3.5, 1.5, C_NAVY2, "Embedding", "vietnamese-bi-encoder\n768 chiều vector"),
    ]
    for x, y, w, h, fc, title, sub in nodes:
        kb_box(ax, x, y, w, h, fc, title, sub)

    # Output boxes
    out_nodes = [
        (4.0, 0.5, 2.6, 1.2, C_NAVY, "FAISS Index\nSemantic Search"),
        (8.8, 0.5, 2.6, 1.2, C_NAVY, "BM25 Index\nKeyword Search"),
        (13.5, 0.5, 2.2, 1.2, C_GREEN, "Knowledge Base\nSẵn sàng truy vấn"),
    ]
    for x, y, w, h, fc, title in out_nodes:
        kb_box(ax, x, y, w, h, fc, title, "", tc=C_WHITE)

    # Arrows main chain
    for i in range(3):
        x1 = nodes[i][0] + nodes[i][2]
        x2 = nodes[i+1][0]
        ax.annotate('', xy=(x2 - 0.15, 3.75), xytext=(x1 + 0.15, 3.75),
                    arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=2), zorder=1)

    # Embedding to FAISS + BM25
    ax.annotate('', xy=(4.0 + 1.3, 1.7), xytext=(13.25, 3.75),
                arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=1.5,
                                connectionstyle='arc3,rad=-0.3'), zorder=1)
    ax.annotate('', xy=(8.8 + 1.3, 1.7), xytext=(13.25, 3.75),
                arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=1.5,
                                connectionstyle='arc3,rad=-0.4'), zorder=1)

    # Parallel label
    ax.text(8.8, 3.0, "▶ Song song", ha='center', fontsize=8,
            fontweight='bold', color=C_GOLD)

    # Title
    ax.text(8, 5.7, "QUY TRÌNH XÂY DỰNG KNOWLEDGE BASE",
            ha='center', va='center', fontsize=14, fontweight='bold', color=C_NAVY)
    ax.text(8, 5.3, "Từ tài liệu thô → Index có thể truy vấn → Query đến câu trả lời",
            ha='center', va='center', fontsize=9, color=C_GRAY)
    ax.plot([0.3, 15.7], [5.1, 5.1], color=C_GOLD, lw=2)

    save(fig, "knowledge_base_build.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 4. HYBRID SEARCH
# ═══════════════════════════════════════════════════════════════════════════════
def make_hybrid():
    fig, ax = plt.subplots(figsize=(16, 6))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 6)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    # Question
    rect_q = FancyBboxPatch((6.5, 3.8), 3.0, 1.3,
                              boxstyle="round,pad=0.2",
                              facecolor=C_GOLD, edgecolor=C_NAVY2, linewidth=2, zorder=3)
    ax.add_patch(rect_q)
    ax.text(8, 4.7, "Câu hỏi", ha='center', va='center',
            fontsize=12, fontweight='bold', color=C_NAVY2, zorder=4)
    ax.text(8, 4.2, "tiếng Việt tự nhiên", ha='center', va='center',
            fontsize=9, color=C_NAVY2, zorder=4)

    # FAISS branch
    rect_f = FancyBboxPatch((1.0, 1.5), 4.5, 2.2,
                              boxstyle="round,pad=0.15",
                              facecolor=C_NAVY, edgecolor=C_NAVY2, linewidth=2, zorder=3)
    ax.add_patch(rect_f)
    ax.text(3.25, 3.4, "FAISS Vector Search", ha='center', va='center',
            fontsize=11, fontweight='bold', color=C_WHITE, zorder=4)
    ax.text(3.25, 2.95, "vietnamese-bi-encoder", ha='center', va='center',
            fontsize=8.5, color=C_ICEBLUE, zorder=4)
    ax.text(3.25, 2.5, "Cosine Similarity", ha='center', va='center',
            fontsize=8, color=C_ICEBLUE, zorder=4)
    rect_score = FancyBboxPatch((1.3, 1.65), 1.8, 0.7,
                                  boxstyle="round,pad=0.1",
                                  facecolor=C_NAVY2, edgecolor=C_GOLD, linewidth=1.5, zorder=4)
    ax.add_patch(rect_score)
    ax.text(2.2, 2.0, "Score: 0.58-0.64", ha='center', va='center',
            fontsize=8, fontweight='bold', color=C_GOLD, zorder=5)
    ax.text(4.8, 2.0, "Top-50", ha='center', va='center',
            fontsize=8, color=C_ICEBLUE, zorder=4)

    # BM25 branch
    rect_b = FancyBboxPatch((10.5, 1.5), 4.5, 2.2,
                              boxstyle="round,pad=0.15",
                              facecolor=C_NAVY, edgecolor=C_NAVY2, linewidth=2, zorder=3)
    ax.add_patch(rect_b)
    ax.text(12.75, 3.4, "BM25 Keyword Search", ha='center', va='center',
            fontsize=11, fontweight='bold', color=C_WHITE, zorder=4)
    ax.text(12.75, 2.95, "TF-IDF tiếng Việt", ha='center', va='center',
            fontsize=8.5, color=C_ICEBLUE, zorder=4)
    ax.text(12.75, 2.5, "BM25Okapi", ha='center', va='center',
            fontsize=8, color=C_ICEBLUE, zorder=4)
    rect_score2 = FancyBboxPatch((10.8, 1.65), 1.8, 0.7,
                                    boxstyle="round,pad=0.1",
                                    facecolor=C_NAVY2, edgecolor=C_GOLD, linewidth=1.5, zorder=4)
    ax.add_patch(rect_score2)
    ax.text(11.7, 2.0, "Score: 19-24", ha='center', va='center',
            fontsize=8, fontweight='bold', color=C_GOLD, zorder=5)
    ax.text(13.8, 2.0, "Top-50", ha='center', va='center',
            fontsize=8, color=C_ICEBLUE, zorder=4)

    # RRF Fusion
    rect_rrf = FancyBboxPatch((6.2, 1.5), 3.6, 1.1,
                                boxstyle="round,pad=0.15",
                                facecolor=C_NAVY2, edgecolor=C_GOLD, linewidth=2, zorder=3)
    ax.add_patch(rect_rrf)
    ax.text(8, 2.35, "RRF Fusion", ha='center', va='center',
            fontsize=11, fontweight='bold', color=C_GOLD, zorder=4)
    ax.text(8, 1.8, "α=0.85  •  BM25_BOOST=0.5", ha='center', va='center',
            fontsize=8, color=C_WHITE, zorder=4)

    # Reranker
    rect_rr = FancyBboxPatch((5.5, -0.2), 5.0, 1.3,
                               boxstyle="round,pad=0.15",
                               facecolor=C_GREEN, edgecolor='#1B5E20', linewidth=2, zorder=3)
    ax.add_patch(rect_rr)
    ax.text(8, 0.85, "BGE Cross-encoder Reranker", ha='center', va='center',
            fontsize=11, fontweight='bold', color=C_WHITE, zorder=4)
    ax.text(8, 0.35, "Score: 0.97-0.99 ✅  Top-15", ha='center', va='center',
            fontsize=9, color=C_WHITE, zorder=4)

    # Arrows
    ax.annotate('', xy=(3.25, 3.8), xytext=(7.8, 4.45),
                arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=2), zorder=1)
    ax.annotate('', xy=(12.75, 3.8), xytext=(8.2, 4.45),
                arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=2), zorder=1)
    ax.annotate('', xy=(8, 2.62), xytext=(3.25, 3.7),
                arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=1.5), zorder=1)
    ax.annotate('', xy=(8, 2.62), xytext=(12.75, 3.7),
                arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=1.5), zorder=1)
    ax.annotate('', xy=(8, 1.1), xytext=(8, 2.62),
                arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=2), zorder=1)

    # Title
    ax.text(8, 5.65, "HYBRID SEARCH — FAISS + BM25 + BGE RERANKER",
            ha='center', va='center', fontsize=14, fontweight='bold', color=C_NAVY)
    ax.text(8, 5.3, "Semantic + Keyword + Cross-encoder = Độ chính xác cao nhất",
            ha='center', va='center', fontsize=9, color=C_GRAY)
    ax.plot([0.3, 15.7], [5.1, 5.1], color=C_GOLD, lw=2)

    save(fig, "hybrid_search.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 5. SEMANTIC ROUTER
# ═══════════════════════════════════════════════════════════════════════════════
def make_semantic():
    fig, ax = plt.subplots(figsize=(16, 7))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 7)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    # Question
    rect_q = FancyBboxPatch((5.5, 5.2), 5.0, 1.3,
                              boxstyle="round,pad=0.2",
                              facecolor=C_GOLD, edgecolor=C_NAVY2, linewidth=2, zorder=3)
    ax.add_patch(rect_q)
    ax.text(8, 6.1, "Câu hỏi người dùng", ha='center', va='center',
            fontsize=12, fontweight='bold', color=C_NAVY2, zorder=4)
    ax.text(8, 5.55, "tiếng Việt tự nhiên", ha='center', va='center',
            fontsize=9, color=C_NAVY2, zorder=4)

    # Intent Classifier
    rect_ic = FancyBboxPatch((5.0, 3.7), 6.0, 1.2,
                               boxstyle="round,pad=0.15",
                               facecolor=C_NAVY2, edgecolor=C_GOLD, linewidth=2, zorder=3)
    ax.add_patch(rect_ic)
    ax.text(8, 4.6, "Intent Classifier", ha='center', va='center',
            fontsize=11, fontweight='bold', color=C_GOLD, zorder=4)
    ax.text(8, 4.1, "Keyword + Semantic Similarity", ha='center', va='center',
            fontsize=8, color=C_ICEBLUE, zorder=4)

    # Arrows from question to classifier
    ax.annotate('', xy=(8, 4.9), xytext=(8, 5.2),
                arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=2), zorder=1)

    # Pipelines
    pipelines = [
        (1.5, 0.8, "general", "qa_default\nα=0.75\ntop_k=5", C_NAVY),
        (5.0, 0.8, "legal 💼", "qa_legal\nα=0.70\ntop_k=8", C_NAVY),
        (8.5, 0.8, "technical ⚙️", "qa_technical\nα=0.80\ntop_k=6", C_NAVY),
        (12.0, 0.8, "comparison ⚖️", "qa_comparison\nα=0.75\ntop_k=10", C_NAVY),
        (15.5, 0.8, "definition 📖", "qa_default\nα=0.85\ntop_k=4", C_NAVY),
    ]

    colors_intent = [C_GRAY, C_TEAL, C_ORANGE, C_NAVY2, C_GREEN]

    for i, (x, y, intent, specs, _) in enumerate(pipelines):
        rect_p = FancyBboxPatch((x - 1.5, y), 3.0, 2.5,
                                  boxstyle="round,pad=0.12",
                                  facecolor=C_NAVY, edgecolor=C_NAVY2, linewidth=1.5, zorder=2)
        ax.add_patch(rect_p)
        ax.text(x, y + 2.1, intent, ha='center', va='top',
                fontsize=10, fontweight='bold', color=C_GOLD, zorder=3)
        lines = specs.split('\n')
        for li, line in enumerate(lines):
            ax.text(x, y + 1.75 - li * 0.4, line, ha='center', va='top',
                    fontsize=8, color=C_ICEBLUE, zorder=3)
        # Arrow from classifier
        ax.annotate('', xy=(x, y + 2.5), xytext=(8, 3.7),
                    arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=1.5,
                                   connectionstyle=f'arc3,rad={-0.3 + i*0.15}'), zorder=1)

    # Output
    rect_out = FancyBboxPatch((5.0, -0.9), 6.0, 1.0,
                                boxstyle="round,pad=0.15",
                                facecolor=C_GREEN, edgecolor='#1B5E20', linewidth=2, zorder=3)
    ax.add_patch(rect_out)
    ax.text(8, -0.35, "✅ Câu trả lời có trích dẫn nguồn", ha='center', va='center',
            fontsize=11, fontweight='bold', color=C_WHITE, zorder=4)

    for x, y, _, _, _ in pipelines:
        ax.annotate('', xy=(8, -0.2), xytext=(x, y),
                    arrowprops=dict(arrowstyle='->', color=C_GREEN, lw=1.2,
                                   connectionstyle='arc3,rad=0.2'), zorder=1)

    # Title
    ax.text(8, 6.75, "SEMANTIC ROUTER — 5 PIPELINES CHUYÊN BIỆT",
            ha='center', va='center', fontsize=14, fontweight='bold', color=C_NAVY)
    ax.plot([0.3, 15.7], [6.5, 6.5], color=C_GOLD, lw=2)

    save(fig, "semantic_router.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 6. CACHE 4-TIER
# ═══════════════════════════════════════════════════════════════════════════════
def make_cache():
    fig, ax = plt.subplots(figsize=(16, 5.5))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 5.5)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    layers = [
        ("Layer 1", "Exact Hash", "LRU 1000 entries\nTTL 24h\nO(1) lookup", C_NAVY2, 0.0),
        ("Layer 2", "Semantic Cache", "Cosine ≥ 0.88\n~25-35% hit rate\nSimilarity check", C_NAVY, 1.8),
        ("Layer 3", "Embedding LRU", "20.000 entries\nCache embeddings\nKey: query hash", C_NAVY, 3.6),
        ("Layer 4", "Rerank LRU", "50.000 entries\nCache rerank scores\nFast reranking", C_NAVY, 5.4),
    ]

    box_w, box_h = 4.5, 1.5
    x_left = 0.5

    for name, title, sub, fc, x_offset in layers:
        bx = x_left + x_offset
        rect = FancyBboxPatch((bx, 2.0), box_w, box_h,
                              boxstyle="round,pad=0.12",
                              facecolor=fc, edgecolor=C_NAVY2, linewidth=2, zorder=2)
        ax.add_patch(rect)
        ax.text(bx + box_w/2, 3.2, title, ha='center', va='center',
                fontsize=11, fontweight='bold', color=C_GOLD, zorder=3)
        ax.text(bx + box_w/2, 2.7, sub, ha='center', va='center',
                fontsize=8, color=C_ICEBLUE, zorder=3)
        ax.text(bx + 0.15, 3.5, name, ha='left', va='center',
                fontsize=8, fontweight='bold', color=C_GOLD, zorder=3)

    # Arrows between layers
    for i in range(3):
        x1 = x_left + layers[i][4] + box_w
        y1 = 2.75
        x2 = x_left + layers[i+1][4]
        ax.annotate('', xy=(x2, 2.75), xytext=(x1 - 0.1, 2.75),
                    arrowprops=dict(arrowstyle='->', color=C_RED, lw=2,
                                   connectionstyle='arc3,rad=-0.3'), zorder=1)
        ax.text((x1 + x2) / 2, 3.3, "miss", ha='center', fontsize=7.5,
                color=C_RED, fontweight='bold')

    # Hit path (right side)
    hit_x = x_left + box_w + 0.3
    rect_hit = FancyBboxPatch((hit_x, 0.4), 4.5, 1.4,
                               boxstyle="round,pad=0.15",
                               facecolor=C_GREEN, edgecolor='#1B5E20', linewidth=2, zorder=3)
    ax.add_patch(rect_hit)
    ax.text(hit_x + 2.25, 1.3, "✅ CACHE HIT", ha='center', va='center',
            fontsize=12, fontweight='bold', color=C_WHITE, zorder=4)
    ax.text(hit_x + 2.25, 0.7, "Trả lời ngay: 5-50ms", ha='center', va='center',
            fontsize=9, color=C_WHITE, zorder=4)

    # Miss annotations
    for i in range(1, 4):
        bx = x_left + layers[i][4]
        ax.annotate('', xy=(hit_x + 0.15, 1.1), xytext=(bx + box_w/2, 2.0),
                    arrowprops=dict(arrowstyle='->', color=C_RED, lw=1.2,
                                   connectionstyle='arc3,rad=-0.4',
                                   linestyle='dashed'), zorder=1)

    # Query
    rect_q = FancyBboxPatch((hit_x, 2.0), 4.5, 1.4,
                              boxstyle="round,pad=0.15",
                              facecolor=C_GOLD, edgecolor=C_NAVY2, linewidth=2, zorder=3)
    ax.add_patch(rect_q)
    ax.text(hit_x + 2.25, 2.95, "Query đầu vào", ha='center', va='center',
            fontsize=11, fontweight='bold', color=C_NAVY2, zorder=4)
    ax.text(hit_x + 2.25, 2.45, "Tra cứu từ Layer 1 → 4", ha='center', va='center',
            fontsize=8, color=C_NAVY2, zorder=4)

    # Hit arrow
    ax.annotate('', xy=(hit_x + 2.25, 1.85), xytext=(hit_x + 2.25, 3.4),
                arrowprops=dict(arrowstyle='->', color=C_GREEN, lw=2.5), zorder=1)

    # Title
    ax.text(8, 5.2, "CACHE 4 TẦNG — Giảm 25-35% thời gian phản hồi",
            ha='center', va='center', fontsize=14, fontweight='bold', color=C_NAVY)
    ax.text(8, 4.85, "Thiết kế độc đáo: Exact Hash + Semantic + Embedding + Rerank LRU",
            ha='center', va='center', fontsize=9, color=C_GRAY)
    ax.plot([0.3, 15.7], [4.65, 4.65], color=C_GOLD, lw=2)

    save(fig, "cache_4tier.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 7. DEMO FLOW
# ═══════════════════════════════════════════════════════════════════════════════
def make_demo():
    fig, ax = plt.subplots(figsize=(16, 5))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 5)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    steps_demo = [
        (1.5, C_NAVY2, "1. Mở trình duyệt", "http://localhost:8686\nhoặc IP LAN HVHQ"),
        (4.5, C_NAVY, "2. Đăng nhập", "Xác thực qua\nmạng LAN nội bộ"),
        (7.5, C_NAVY, "3. Chọn KB", "VD: Chức danh SQKT\nhoặc Nội quy HV"),
        (10.5, C_NAVY, "4. Đặt câu hỏi", "Tiếng Việt tự nhiên\n\"Giảng viên chính cần gì?\""),
        (13.5, C_GOLD, "5. Nhận câu trả lời", "Có trích dẫn nguồn\n+ Debug trace"),
    ]

    for x, fc, title, sub in steps_demo:
        rect = FancyBboxPatch((x - 1.3, 1.8), 2.6, 2.2,
                              boxstyle="round,pad=0.15",
                              facecolor=fc, edgecolor=C_NAVY2, linewidth=2, zorder=2)
        ax.add_patch(rect)
        ax.text(x, 3.7, title, ha='center', va='center',
                fontsize=10, fontweight='bold',
                color=C_WHITE if fc != C_GOLD else C_NAVY2, zorder=3)
        ax.text(x, 3.1, sub, ha='center', va='center',
                fontsize=8, color=C_ICEBLUE if fc != C_GOLD else C_NAVY2, zorder=3)

    # Arrows
    for i in range(4):
        x1 = steps_demo[i][0] + 1.3
        x2 = steps_demo[i+1][0] - 1.3
        ax.annotate('', xy=(x2, 2.9), xytext=(x1, 2.9),
                    arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=2.5), zorder=1)

    # Title
    ax.text(8, 4.75, "LUỒNG DEMO HỆ THỐNG",
            ha='center', va='center', fontsize=14, fontweight='bold', color=C_NAVY)
    ax.text(8, 4.4, "Từ trình duyệt → Câu trả lời có trích dẫn nguồn",
            ha='center', va='center', fontsize=9, color=C_GRAY)
    ax.plot([0.3, 15.7], [4.2, 4.2], color=C_GOLD, lw=2)

    save(fig, "demo_flow.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 8. ROI / BENEFITS
# ═══════════════════════════════════════════════════════════════════════════════
def make_roi():
    fig, ax = plt.subplots(figsize=(16, 6))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 6)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    # Center node
    rect_center = FancyBboxPatch((5.5, 2.8), 5.0, 1.4,
                                  boxstyle="round,pad=0.2",
                                  facecolor=C_GOLD, edgecolor=C_NAVY2, linewidth=3, zorder=3)
    ax.add_patch(rect_center)
    ax.text(8, 3.8, "CHATBOT AI HVHQ", ha='center', va='center',
            fontsize=14, fontweight='bold', color=C_NAVY2, zorder=4)
    ax.text(8, 3.2, "Offline • CPU • Tiếng Việt • Bảo mật", ha='center', va='center',
            fontsize=9, color=C_NAVY2, zorder=4)

    benefits = [
        (1.0, C_NAVY2, "💰 TIẾT KIỆM", [
            "• Không GPU (tiết kiệm ~30 triệu)",
            "• Không API/bản quyền",
            "• Không Internet",
            "• Tự host hoàn toàn",
        ]),
        (5.5, C_NAVY, "⚡ HIỆU QUẢ", [
            "• 15-30 phút → 10-34 giây",
            "• Cache 4 tầng",
            "• 24/7 tự phục vụ",
            "• TTFT ~7.6s, E2E ~10s",
        ]),
        (10.0, C_NAVY2, "🔒 BẢO MẬT", [
            "• 100% offline",
            "• Không dữ liệu ra LAN",
            "• OWASP bảo vệ",
            "• Luật Cơ yếu",
        ]),
    ]

    for x, fc, title, items in benefits:
        rect = FancyBboxPatch((x - 2.0, 0.4), 4.0, 2.0,
                              boxstyle="round,pad=0.12",
                              facecolor=fc, edgecolor=C_NAVY2, linewidth=1.5, zorder=2)
        ax.add_patch(rect)
        ax.text(x, 2.1, title, ha='center', va='center',
                fontsize=10, fontweight='bold', color=C_GOLD, zorder=3)
        for li, item in enumerate(items):
            ax.text(x - 1.75, 1.7 - li * 0.4, item, ha='left', va='top',
                    fontsize=8, color=C_ICEBLUE, zorder=3)
        # Arrow from center
        ax.annotate('', xy=(x, 2.8), xytext=(x, 4.2),
                    arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=2), zorder=1)

    # Title
    ax.text(8, 5.65, "HIỆU QUẢ CHI PHÍ & LỢI ÍCH",
            ha='center', va='center', fontsize=14, fontweight='bold', color=C_NAVY)
    ax.plot([0.3, 15.7], [5.4, 5.4], color=C_GOLD, lw=2)

    save(fig, "roi_benefits.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 9. PERFORMANCE BENCHMARK
# ═══════════════════════════════════════════════════════════════════════════════
def make_performance():
    import numpy as np
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.5))
    fig.patch.set_facecolor(C_WHITE)

    # TTFT comparison
    ax1 = axes[0]
    categories = ['Traditional\n(15-30 min)', 'Our System\n(TTFT)', 'Our System\n(E2E)']
    values = [900, 7.6, 10]  # seconds
    colors_bar = [C_RED, C_GREEN, C_GREEN]
    bars = ax1.bar(categories, values, color=colors_bar, edgecolor=C_NAVY2, linewidth=1.5, width=0.5)
    for bar, val in zip(bars, values):
        if val >= 60:
            label = f'{val/60:.0f}m' if val >= 60 else f'{val:.0f}s'
        else:
            label = f'{val:.1f}s'
        ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 15,
                label, ha='center', va='bottom', fontsize=10, fontweight='bold', color=C_NAVY)
    ax1.set_title('Response Time Comparison', fontsize=11, fontweight='bold', color=C_NAVY, pad=10)
    ax1.set_ylabel('Seconds', fontsize=9, color=C_NAVY)
    ax1.set_ylim(0, 1100)
    ax1.tick_params(colors=C_NAVY)
    for spine in ax1.spines.values():
        spine.set_color(C_NAVY)
    ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f'{x:.0f}s'))
    ax1.set_facecolor(C_LGRAY)
    ax1.grid(axis='y', alpha=0.3, color=C_NAVY)

    # Generation speed
    ax2 = axes[1]
    speed_data = [11, 14, 18, 14, 14]
    categories2 = ['Min', 'P50', 'Max', 'Avg', 'Session']
    colors_speed = [C_NAVY, C_GOLD, C_ORANGE, C_GREEN, C_TEAL]
    bars2 = ax2.bar(categories2, speed_data, color=colors_speed, edgecolor=C_NAVY2, linewidth=1.5, width=0.5)
    for bar, val in zip(bars2, speed_data):
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
                f'{val}', ha='center', va='bottom', fontsize=11, fontweight='bold', color=C_NAVY)
    ax2.set_title('Token Generation Speed (tok/s)', fontsize=11, fontweight='bold', color=C_NAVY, pad=10)
    ax2.set_ylabel('Tokens/second', fontsize=9, color=C_NAVY)
    ax2.set_ylim(0, 22)
    ax2.tick_params(colors=C_NAVY)
    for spine in ax2.spines.values():
        spine.set_color(C_NAVY)
    ax2.set_facecolor(C_LGRAY)
    ax2.grid(axis='y', alpha=0.3, color=C_NAVY)

    # Memory usage
    ax3 = axes[2]
    mem_categories = ['avg', 'p50', 'p95', 'max']
    mem_values = [19.9, 19.5, 22.1, 23.6]
    colors_mem = [C_NAVY, C_NAVY2, C_ORANGE, C_RED]
    bars3 = ax3.bar(mem_categories, mem_values, color=colors_mem, edgecolor=C_NAVY2, linewidth=1.5, width=0.5)
    for bar, val in zip(bars3, mem_values):
        ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
                f'{val}GB', ha='center', va='bottom', fontsize=10, fontweight='bold', color=C_NAVY)
    ax3.set_title('RAM Usage (GB)', fontsize=11, fontweight='bold', color=C_NAVY, pad=10)
    ax3.set_ylabel('Gigabytes', fontsize=9, color=C_NAVY)
    ax3.set_ylim(0, 28)
    ax3.tick_params(colors=C_NAVY)
    for spine in ax3.spines.values():
        spine.set_color(C_NAVY)
    ax3.set_facecolor(C_LGRAY)
    ax3.grid(axis='y', alpha=0.3, color=C_NAVY)

    fig.suptitle("PERFORMANCE METRICS — HVHQ Chatbot AI", fontsize=13,
                 fontweight='bold', color=C_NAVY, y=1.02)
    plt.tight_layout()
    save(fig, "performance_metrics.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 10. TECH STACK OVERVIEW
# ═══════════════════════════════════════════════════════════════════════════════
def make_tech_stack():
    fig, axes = plt.subplots(1, 2, figsize=(16, 5.5))
    fig.patch.set_facecolor(C_WHITE)

    # Model size pie
    ax1 = axes[0]
    sizes = [941, 517, 1500, 700]
    labels = [f'LLM\n{941}MB', f'Embedding\n{517}MB', f'Reranker\n1500MB', f'Other\n~700MB']
    colors_pie = [C_NAVY2, C_NAVY, C_GOLD, C_TEAL]
    explode = (0.03, 0.03, 0.08, 0.03)
    wedges, texts, autotexts = ax1.pie(sizes, labels=labels, colors=colors_pie,
                                        autopct=lambda p: f'{p:.1f}%' if p > 3 else '',
                                        explode=explode, startangle=90,
                                        wedgeprops=dict(edgecolor=C_WHITE, linewidth=2))
    for text in texts:
        text.set_fontsize(9)
        text.set_color(C_NAVY)
    for autotext in autotexts:
        autotext.set_fontsize(8)
        autotext.set_color(C_WHITE)
        autotext.set_fontweight('bold')
    ax1.set_title(f'Model Size Distribution\nTotal: {sum(sizes)} MB', fontsize=11,
                  fontweight='bold', color=C_NAVY, pad=10)

    # Code LOC bar
    ax2 = axes[1]
    loc_categories = ['Python\nCore', 'HTML/JS\nFrontend', 'Test\nFiles', 'Config\n& Docs']
    loc_values = [6700, 10400, 5600, 4500]
    colors_loc = [C_NAVY, C_NAVY2, C_TEAL, C_GRAY]
    bars = ax2.barh(loc_categories, loc_values, color=colors_loc, edgecolor=C_WHITE, linewidth=1.5, height=0.55)
    for bar, val in zip(bars, loc_values):
        ax2.text(val + 100, bar.get_y() + bar.get_height()/2,
                f'{val:,}', ha='left', va='center', fontsize=10, fontweight='bold', color=C_NAVY)
    ax2.set_title('Code Distribution (Lines of Code)', fontsize=11, fontweight='bold', color=C_NAVY, pad=10)
    ax2.set_xlim(0, 13000)
    ax2.tick_params(colors=C_NAVY)
    for spine in ax2.spines.values():
        spine.set_color(C_NAVY)
    ax2.set_facecolor(C_LGRAY)
    ax2.grid(axis='x', alpha=0.3, color=C_NAVY)
    ax2.invert_yaxis()

    fig.suptitle("TECH STACK & CODEBASE", fontsize=13, fontweight='bold', color=C_NAVY, y=1.02)
    plt.tight_layout()
    save(fig, "tech_stack.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 11. ROADMAP TIMELINE
# ═══════════════════════════════════════════════════════════════════════════════
def make_roadmap():
    fig, ax = plt.subplots(figsize=(16, 6))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 6)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    versions = [
        ("v1.0\nv2.0", "2024", C_GRAY, [
            "Core RAG Pipeline",
            "Hybrid Search",
            "FAISS + BM25",
            "Web UI cơ bản",
        ], 1.5),
        ("v2.3\nv2.5", "Q1-Q2 2025", C_NAVY, [
            "Streaming SSE",
            "Multi-KB + hot-reload",
            "Analytics Dashboard",
            "Semantic Router",
            "Response Validator",
        ], 5.8),
        ("v2.6\n(Sắp tới)", "2026", C_GOLD, [
            "API key / OAuth2",
            "Phân quyền truy cập",
            "Rate limiting",
            "Audit log",
        ], 10.1),
        ("v3.0\n(Dài hạn)", "2026+", C_GREEN, [
            "GPU acceleration",
            "LMS integration",
            "Multi-hop reasoning",
            "Voice interface",
        ], 14.4),
    ]

    # Timeline line
    ax.plot([0.5, 15.5], [2.8, 2.8], color=C_NAVY2, lw=3, zorder=1)
    ax.plot([0.5, 15.5], [2.8, 2.8], color=C_GOLD, lw=1.5, zorder=2)

    for ver, date, fc, feats, x in versions:
        # Circle on timeline
        circle = plt.Circle((x, 2.8), 0.3, color=fc, zorder=3, linewidth=2,
                           edgecolor=C_WHITE)
        ax.add_patch(circle)
        if fc == C_GOLD:
            ax.text(x, 2.8, "★", ha='center', va='center', fontsize=8,
                    color=C_NAVY2, fontweight='bold', zorder=4)
        elif fc == C_GREEN:
            ax.text(x, 2.8, "▶", ha='center', va='center', fontsize=7,
                    color=C_WHITE, fontweight='bold', zorder=4)
        else:
            ax.text(x, 2.8, "✓", ha='center', va='center', fontsize=8,
                    color=C_WHITE, fontweight='bold', zorder=4)

        # Version label
        ax.text(x, 3.35, ver, ha='center', va='bottom', fontsize=9,
                fontweight='bold', color=fc, zorder=3)
        ax.text(x, 2.35, date, ha='center', va='top', fontsize=8,
                color=C_GRAY, zorder=3)

        # Features box
        box_w = 3.2 if len(feats) <= 4 else 3.5
        rect = FancyBboxPatch((x - box_w/2, 0.5), box_w, 1.5,
                              boxstyle="round,pad=0.1",
                              facecolor=C_LGRAY if fc != C_GOLD else '#FFF9E0',
                              edgecolor=fc, linewidth=2, zorder=2)
        ax.add_patch(rect)
        for fi, feat in enumerate(feats):
            ax.text(x - box_w/2 + 0.15, 1.82 - fi * 0.33, f"• {feat}",
                    ha='left', va='top', fontsize=7.5, color=C_DARK, zorder=3)

        # Arrow
        if x < 14.4:
            ax.annotate('', xy=(x + 2.8, 2.8), xytext=(x + 0.35, 2.8),
                        arrowprops=dict(arrowstyle='->', color=C_NAVY2, lw=2), zorder=1)

    # Title
    ax.text(8, 5.65, "LỘ TRÌNH PHÁT TRIỂN", ha='center', va='center',
            fontsize=14, fontweight='bold', color=C_NAVY)
    ax.plot([0.3, 15.7], [5.3, 5.3], color=C_GOLD, lw=2)
    ax.text(8, 5.0, "Từ prototype đến hệ thống AI toàn diện — Học viện Hải quân",
            ha='center', va='center', fontsize=9, color=C_GRAY)

    save(fig, "roadmap_timeline.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 12. SECURITY & COMPARISON
# ═══════════════════════════════════════════════════════════════════════════════
def make_security_comparison():
    fig, axes = plt.subplots(1, 2, figsize=(16, 5.5))
    fig.patch.set_facecolor(C_WHITE)

    # Security features
    ax1 = axes[0]
    ax1.set_xlim(0, 10)
    ax1.set_ylim(0, 10)
    ax1.axis('off')

    # Shield icon
    shield_x, shield_y = 5, 7
    shield = plt.Polygon(
        [[shield_x, shield_y+1.8], [shield_x-1.2, shield_y+1.0],
         [shield_x-1.2, shield_y-0.3], [shield_x, shield_y-1.0],
         [shield_x+1.2, shield_y-0.3], [shield_x+1.2, shield_y+1.0]],
        closed=True, facecolor=C_NAVY, edgecolor=C_GOLD, linewidth=3, zorder=2)
    ax1.add_patch(shield)
    ax1.text(shield_x, shield_y + 0.2, "🔒", ha='center', va='center', fontsize=28, zorder=3)
    ax1.text(shield_x, shield_y - 1.6, "BẢO MẬT\nTUYỆT ĐỐI", ha='center', va='center',
             fontsize=12, fontweight='bold', color=C_NAVY, zorder=3)

    features_shield = [
        (1.5, 5.5, "100% Offline", "Không byte nào ra ngoài"),
        (8.5, 5.5, "Mạng LAN", "Dữ liệu trong hệ thống nội bộ"),
        (1.5, 3.8, "OWASP", "Bảo vệ XSS, injection, prompt attack"),
        (8.5, 3.8, "Luật Cơ yếu", "Phù hợp quy định quân sự"),
        (1.5, 2.1, "Self-hosted", "Tự quản lý, tự vận hành"),
        (8.5, 2.1, "No API keys", "Không phụ thuộc bên thứ ba"),
    ]
    for fx, fy, title, sub in features_shield:
        rect = FancyBboxPatch((fx-1.3, fy-0.4), 2.6, 0.85,
                              boxstyle="round,pad=0.1",
                              facecolor=C_NAVY, edgecolor=C_NAVY2, linewidth=1.5, zorder=2)
        ax1.add_patch(rect)
        ax1.text(fx, fy + 0.18, title, ha='center', va='center',
                fontsize=8.5, fontweight='bold', color=C_GOLD, zorder=3)
        ax1.text(fx, fy - 0.18, sub, ha='center', va='center',
                fontsize=7, color=C_ICEBLUE, zorder=3)

    ax1.set_title('Security & Compliance', fontsize=11, fontweight='bold', color=C_NAVY, pad=5)

    # Comparison: HVHQ vs Others
    ax2 = axes[1]
    criteria = ['Offline', 'Tiếng Việt', 'No GPU', 'No API cost',
               'Chuyên ngành', 'Trích dẫn', 'Self-hosted']
    hv_scores = [3, 3, 3, 3, 3, 3, 3]
    other_scores = [0, 1, 0, 1, 0, 1, 0]
    x_pos = np.arange(len(criteria))

    bars1 = ax2.barh(x_pos + 0.2, hv_scores, 0.35, label='HVHQ Chatbot AI', color=C_GREEN,
                     edgecolor=C_WHITE, linewidth=1)
    bars2 = ax2.barh(x_pos - 0.2, other_scores, 0.35, label='LLM Thương mại', color=C_RED,
                      edgecolor=C_WHITE, linewidth=1)

    ax2.set_yticks(x_pos)
    ax2.set_yticklabels(criteria, fontsize=9, color=C_NAVY)
    ax2.set_xticks([0, 1, 2, 3])
    ax2.set_xticklabels(['0', '1', '2', '3'], fontsize=8, color=C_NAVY)
    ax2.set_xlim(-0.3, 3.5)
    ax2.set_title('HVHQ vs LLM Thương mại', fontsize=11, fontweight='bold', color=C_NAVY, pad=5)
    ax2.legend(loc='lower right', fontsize=8, framealpha=0.9)
    ax2.set_facecolor(C_LGRAY)
    ax2.grid(axis='x', alpha=0.3, color=C_NAVY)
    for spine in ax2.spines.values():
        spine.set_color(C_NAVY)
    ax2.tick_params(colors=C_NAVY)

    fig.suptitle("SECURITY FEATURES & COMPARISON", fontsize=13,
                 fontweight='bold', color=C_NAVY, y=1.02)
    plt.tight_layout()
    save(fig, "security_comparison.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 13. INNOVATION SUMMARY
# ═══════════════════════════════════════════════════════════════════════════════
def make_innovation():
    fig, ax = plt.subplots(figsize=(16, 6))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 6)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    innovations = [
        (C_GOLD, "🏅 ĐIỂM MỚI 1", "RAG Offline hoàn toàn",
         "Không một byte dữ liệu nào rời khỏi máy chủ nội bộ.\n"
         "Tích hợp 3 model AI chuyên biệt trong kiến trúc thống nhất."),
        (C_TEAL, "🏅 ĐIỂM MỚI 2", "legal_chunk_article_based",
         "Nhận diện cấu trúc Điều/Khoản/Điểm bằng regex tiếng Việt.\n"
         "Mỗi chunk = một đơn vị pháp lý hoàn chỉnh."),
        (C_ORANGE, "🏅 ĐIỂM MỚI 3", "Hybrid Search 2 tầng",
         "FAISS + BM25 chạy song song.\n"
         "HYBRID_ALPHA=0.85 — xác định qua thử nghiệm thực tế."),
        (C_GREEN, "🏅 ĐIỂM MỚI 4", "Semantic Router 5 pipelines",
         "Intent classification tự động → pipeline tối ưu.\n"
         "Cải tiến so với one-size-fits-all phổ biến hiện nay."),
    ]

    for i, (fc, badge, title, desc) in enumerate(innovations):
        col = i % 2
        row = i // 2
        x = 0.5 + col * 7.8
        y = 0.5 + (1 - row) * 2.8

        rect = FancyBboxPatch((x, y), 7.3, 2.4,
                              boxstyle="round,pad=0.15",
                              facecolor=C_NAVY, edgecolor=fc, linewidth=3, zorder=2)
        ax.add_patch(rect)

        # Badge
        ax.text(x + 0.25, y + 2.05, badge, ha='left', va='top',
                fontsize=9, fontweight='bold', color=fc, zorder=3)

        # Number circle
        circle = plt.Circle((x + 6.8, y + 2.1), 0.3, color=fc, zorder=3)
        ax.add_patch(circle)
        ax.text(x + 6.8, y + 2.1, str(i+1), ha='center', va='center',
                fontsize=11, fontweight='bold', color=C_NAVY2, zorder=4)

        # Title
        ax.text(x + 0.25, y + 1.6, title, ha='left', va='top',
                fontsize=12, fontweight='bold', color=C_WHITE, zorder=3)

        # Gold accent line
        ax.plot([x+0.2, x+6.8], [y+1.35, y+1.35], color=fc, lw=1.5, zorder=3)

        # Description
        lines = desc.strip().split('\n')
        for li, line in enumerate(lines):
            ax.text(x + 0.25, y + 1.18 - li * 0.4, line, ha='left', va='top',
                    fontsize=9, color=C_ICEBLUE, zorder=3)

    # Title
    ax.text(8, 5.7, "ĐIỂM MỚI & ĐIỂM SÁNG TẠO", ha='center', va='center',
            fontsize=14, fontweight='bold', color=C_NAVY)
    ax.plot([0.3, 15.7], [5.4, 5.4], color=C_GOLD, lw=2)

    save(fig, "innovation_summary.png")


# ═══════════════════════════════════════════════════════════════════════════════
# 14. SYSTEM OVERVIEW (enhanced cover element)
# ═══════════════════════════════════════════════════════════════════════════════
def make_system_overview():
    fig, ax = plt.subplots(figsize=(16, 5.5))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 5.5)
    ax.axis('off')
    fig.patch.set_facecolor(C_WHITE)

    # Key stats
    stats = [
        ("3", "AI Models", C_NAVY),
        ("14", "Pipeline Steps", C_NAVY),
        ("5", "Pipelines", C_NAVY),
        ("4", "Cache Tiers", C_ORANGE),
        ("3", "Search Methods", C_TEAL),
        ("66+", "API Endpoints", C_GREEN),
    ]

    for i, (val, label, fc) in enumerate(stats):
        x = 0.8 + i * 2.6
        rect = FancyBboxPatch((x, 3.8), 2.2, 1.4,
                              boxstyle="round,pad=0.12",
                              facecolor=fc, edgecolor=C_NAVY2, linewidth=2, zorder=2)
        ax.add_patch(rect)
        ax.text(x + 1.1, 4.75, val, ha='center', va='center',
                fontsize=22, fontweight='bold', color=C_WHITE, zorder=3)
        ax.text(x + 1.1, 4.1, label, ha='center', va='center',
                fontsize=8.5, color=C_ICEBLUE if fc != C_GOLD else C_NAVY2, zorder=3)

    # Key features row
    features = [
        "⚡ Streaming SSE ~14 tok/s",
        "🔍 Hybrid: FAISS + BM25 + Reranker",
        "📋 Trích dẫn nguồn tự động",
        "💬 Multi-turn conversation",
        "🔬 Debug Dashboard + Analytics",
        "🐳 Docker-ready, hot-reload",
    ]

    for i, feat in enumerate(features):
        col = i % 3
        row = i // 3
        x = 0.5 + col * 5.2
        y = 2.5 - row * 1.3
        rect = FancyBboxPatch((x, y), 4.8, 1.0,
                              boxstyle="round,pad=0.1",
                              facecolor=C_LGRAY, edgecolor=C_NAVY, linewidth=1.5, zorder=2)
        ax.add_patch(rect)
        ax.text(x + 2.4, y + 0.5, feat, ha='center', va='center',
                fontsize=9, color=C_NAVY, zorder=3)

    # Title
    ax.text(8, 5.2, "HVHQ CHATBOT AI — KEY FEATURES AT A GLANCE",
            ha='center', va='center', fontsize=13, fontweight='bold', color=C_NAVY)
    ax.plot([0.3, 15.7], [4.95, 4.95], color=C_GOLD, lw=2)

    save(fig, "system_overview.png")


# ─── Run all ──────────────────────────────────────────────────────────────────
print("Generating diagrams...")
make_architecture()
make_pipeline()
make_kbbuild()
make_hybrid()
make_semantic()
make_cache()
make_demo()
make_roi()
make_performance()
make_tech_stack()
make_roadmap()
make_security_comparison()
make_innovation()
make_system_overview()
print("\n✅ All 14 diagrams generated!")
