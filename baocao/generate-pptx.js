/**
 * HVHQ RAG Assistant - Project Overview Presentation Generator
 * Generates professional PowerPoint from project report
 */

const pptxgen = require('pptxgenjs');
const fs = require('fs');
const path = require('path');

// Color palette - Professional blue theme
const COLORS = {
    primary: '1a365d',      // Dark navy blue
    secondary: '2b6cb0',    // Medium blue
    accent: '4299e1',       // Light blue
    success: '38a169',      // Green
    warning: 'dd6b20',      // Orange
    text: '2d3748',         // Dark gray
    textLight: '718096',    // Light gray
    white: 'ffffff',
    bgLight: 'f7fafc',
    bgGradient1: '1a365d',
    bgGradient2: '2b6cb0'
};

async function createPresentation() {
    const pptx = new pptxgen();

    // Presentation settings
    pptx.layout = 'LAYOUT_16x9';
    pptx.title = 'HVHQ RAG Assistant - Tổng Quan Dự Án';
    pptx.author = 'Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam';
    pptx.subject = 'Hệ thống RAG Tiếng Việt v2.3.0';

    // ========== SLIDE 1: Title Slide ==========
    let slide1 = pptx.addSlide();
    slide1.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: '100%',
        fill: { color: COLORS.primary }
    });

    // Decorative accent line
    slide1.addShape(pptx.shapes.RECTANGLE, {
        x: 0.5, y: 2.8, w: 9, h: 0.08,
        fill: { color: COLORS.accent }
    });

    slide1.addText('HỆ THỐNG RAG TIẾNG VIỆT', {
        x: 0.5, y: 1.5, w: 9, h: 0.8,
        fontSize: 36, bold: true, color: COLORS.white,
        fontFace: 'Arial'
    });

    slide1.addText('HVHQ RAG ASSISTANT', {
        x: 0.5, y: 2.2, w: 9, h: 0.6,
        fontSize: 28, color: COLORS.accent,
        fontFace: 'Arial'
    });

    slide1.addText('Phiên bản 2.3.0', {
        x: 0.5, y: 3.1, w: 9, h: 0.5,
        fontSize: 18, color: COLORS.white,
        fontFace: 'Arial'
    });

    slide1.addText('Khoa Kỹ thuật Cơ sở\nHọc viện Hải quân Việt Nam', {
        x: 0.5, y: 4.2, w: 9, h: 0.8,
        fontSize: 16, color: COLORS.textLight,
        fontFace: 'Arial'
    });

    slide1.addText('Tháng 01/2025', {
        x: 0.5, y: 5, w: 9, h: 0.4,
        fontSize: 14, color: COLORS.textLight,
        fontFace: 'Arial'
    });

    // ========== SLIDE 2: Introduction ==========
    let slide2 = pptx.addSlide();
    addSlideHeader(slide2, pptx, 'GIỚI THIỆU CHUNG');

    slide2.addText('HVHQ RAG Assistant là gì?', {
        x: 0.5, y: 1.2, w: 9, h: 0.5,
        fontSize: 22, bold: true, color: COLORS.primary,
        fontFace: 'Arial'
    });

    slide2.addText('Hệ thống trợ lý AI hỏi đáp thông minh sử dụng công nghệ RAG (Retrieval-Augmented Generation) được phát triển cho Học viện Hải quân Việt Nam.', {
        x: 0.5, y: 1.7, w: 9, h: 0.7,
        fontSize: 14, color: COLORS.text,
        fontFace: 'Arial'
    });

    // Key features boxes
    const features = [
        { icon: '🔒', title: 'Offline hoàn toàn', desc: 'Hoạt động không cần internet' },
        { icon: '💻', title: 'CPU-only', desc: 'Không yêu cầu GPU đắt tiền' },
        { icon: '🇻🇳', title: 'Tiếng Việt ưu tiên', desc: 'Tối ưu cho ngôn ngữ Việt' },
        { icon: '📜', title: 'Văn bản pháp luật', desc: 'Chuyên biệt cho nội quy, quy chế' }
    ];

    features.forEach((feat, i) => {
        const x = 0.5 + (i % 2) * 4.7;
        const y = 2.6 + Math.floor(i / 2) * 1.3;

        slide2.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
            x: x, y: y, w: 4.4, h: 1.1,
            fill: { color: COLORS.bgLight },
            line: { color: COLORS.accent, pt: 1 },
            rectRadius: 0.1
        });

        slide2.addText(feat.title, {
            x: x + 0.2, y: y + 0.15, w: 4, h: 0.4,
            fontSize: 14, bold: true, color: COLORS.primary,
            fontFace: 'Arial'
        });

        slide2.addText(feat.desc, {
            x: x + 0.2, y: y + 0.55, w: 4, h: 0.4,
            fontSize: 12, color: COLORS.textLight,
            fontFace: 'Arial'
        });
    });

    // ========== SLIDE 3: Project Goals ==========
    let slide3 = pptx.addSlide();
    addSlideHeader(slide3, pptx, 'MỤC TIÊU DỰ ÁN');

    const goals = [
        { title: 'Hỗ trợ tra cứu nhanh', desc: 'Giúp cán bộ, học viên tra cứu nội quy, quy chế, văn bản pháp luật' },
        { title: 'Tự động hóa hỏi đáp', desc: 'Giảm tải công việc trả lời câu hỏi lặp lại cho bộ phận hành chính' },
        { title: 'Bảo mật thông tin', desc: 'Hoạt động offline, không rò rỉ dữ liệu ra bên ngoài' },
        { title: 'Tiết kiệm chi phí', desc: 'Không cần GPU đắt tiền, không cần dịch vụ cloud' }
    ];

    goals.forEach((goal, i) => {
        const y = 1.3 + i * 1.1;

        slide3.addShape(pptx.shapes.OVAL, {
            x: 0.5, y: y + 0.1, w: 0.5, h: 0.5,
            fill: { color: COLORS.secondary }
        });

        slide3.addText((i + 1).toString(), {
            x: 0.5, y: y + 0.15, w: 0.5, h: 0.4,
            fontSize: 16, bold: true, color: COLORS.white,
            align: 'center', fontFace: 'Arial'
        });

        slide3.addText(goal.title, {
            x: 1.2, y: y, w: 8, h: 0.4,
            fontSize: 16, bold: true, color: COLORS.primary,
            fontFace: 'Arial'
        });

        slide3.addText(goal.desc, {
            x: 1.2, y: y + 0.4, w: 8, h: 0.4,
            fontSize: 13, color: COLORS.text,
            fontFace: 'Arial'
        });
    });

    // ========== SLIDE 4: Performance Metrics ==========
    let slide4 = pptx.addSlide();
    addSlideHeader(slide4, pptx, 'CHỈ TIÊU HIỆU NĂNG');

    // Performance chart
    slide4.addChart(pptx.charts.BAR, [{
        name: 'Yêu cầu',
        labels: ['Độ trễ P50', 'Độ trễ P95', 'Cache Hit Rate', 'Uptime'],
        values: [3, 8, 30, 99.5]
    }, {
        name: 'Thực tế',
        labels: ['Độ trễ P50', 'Độ trễ P95', 'Cache Hit Rate', 'Uptime'],
        values: [2.5, 6, 35, 99.5]
    }], {
        x: 0.5, y: 1.3, w: 5.5, h: 3.5,
        barDir: 'bar',
        showTitle: true,
        title: 'So sánh Yêu cầu vs Thực tế',
        titleFontSize: 12,
        titleColor: COLORS.text,
        showLegend: true,
        legendPos: 'b',
        showCatAxisTitle: false,
        showValAxisTitle: true,
        valAxisTitle: 'Giá trị',
        chartColors: [COLORS.secondary, COLORS.success],
        dataLabelPosition: 'outEnd',
        showValue: true
    });

    // Stats boxes on the right
    const stats = [
        { label: 'Độ trễ P50', value: '~2.5s', target: '< 3s' },
        { label: 'Độ trễ P95', value: '~6s', target: '< 8s' },
        { label: 'Cache Hit', value: '~35%', target: '> 30%' },
        { label: 'Uptime', value: '99.5%', target: '99.5%' }
    ];

    stats.forEach((stat, i) => {
        const y = 1.5 + i * 0.95;

        slide4.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
            x: 6.3, y: y, w: 3.2, h: 0.8,
            fill: { color: COLORS.bgLight },
            line: { color: COLORS.success, pt: 2 },
            rectRadius: 0.05
        });

        slide4.addText(stat.label, {
            x: 6.5, y: y + 0.1, w: 2.8, h: 0.3,
            fontSize: 11, color: COLORS.textLight,
            fontFace: 'Arial'
        });

        slide4.addText(stat.value, {
            x: 6.5, y: y + 0.35, w: 1.5, h: 0.35,
            fontSize: 16, bold: true, color: COLORS.success,
            fontFace: 'Arial'
        });

        slide4.addText(stat.target, {
            x: 8, y: y + 0.35, w: 1.3, h: 0.35,
            fontSize: 12, color: COLORS.textLight,
            fontFace: 'Arial'
        });
    });

    // ========== SLIDE 5: System Architecture ==========
    let slide5 = pptx.addSlide();
    addSlideHeader(slide5, pptx, 'KIẾN TRÚC HỆ THỐNG');

    // Architecture layers
    const layers = [
        { name: 'Frontend', desc: 'HTML/CSS/JS UI', color: COLORS.accent, y: 1.3 },
        { name: 'FastAPI Application', desc: 'Routes Layer', color: COLORS.secondary, y: 2.2 },
        { name: 'Core Engine', desc: 'Search, Cache, Processing', color: COLORS.primary, y: 3.1 },
        { name: 'Models & Index', desc: 'LLM, Embedding, FAISS, BM25', color: '553c9a', y: 4.0 }
    ];

    layers.forEach((layer, i) => {
        slide5.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
            x: 0.5, y: layer.y, w: 5.5, h: 0.75,
            fill: { color: layer.color },
            rectRadius: 0.05
        });

        slide5.addText(layer.name, {
            x: 0.7, y: layer.y + 0.1, w: 3, h: 0.35,
            fontSize: 14, bold: true, color: COLORS.white,
            fontFace: 'Arial'
        });

        slide5.addText(layer.desc, {
            x: 0.7, y: layer.y + 0.4, w: 5, h: 0.3,
            fontSize: 11, color: 'e2e8f0',
            fontFace: 'Arial'
        });

        // Arrow between layers
        if (i < layers.length - 1) {
            slide5.addShape(pptx.shapes.DOWN_ARROW, {
                x: 3, y: layer.y + 0.75, w: 0.3, h: 0.35,
                fill: { color: COLORS.textLight }
            });
        }
    });

    // Components on the right
    slide5.addText('Thành phần chính:', {
        x: 6.3, y: 1.3, w: 3.2, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.primary,
        fontFace: 'Arial'
    });

    const components = [
        'index_and_run.py - Entry point',
        'core/ - 22 modules engine',
        'routes/ - 9 API routers',
        'static/ - Frontend UI',
        'tests/ - 201 unit tests'
    ];

    components.forEach((comp, i) => {
        slide5.addText('• ' + comp, {
            x: 6.3, y: 1.75 + i * 0.45, w: 3.2, h: 0.4,
            fontSize: 11, color: COLORS.text,
            fontFace: 'Arial'
        });
    });

    // ========== SLIDE 6: RAG Pipeline Flow ==========
    let slide6 = pptx.addSlide();
    addSlideHeader(slide6, pptx, 'LUỒNG XỬ LÝ QUERY');

    const pipelineSteps = [
        { step: '1', name: 'Validate Input', desc: 'Pydantic' },
        { step: '2', name: 'Cache Check', desc: 'Exact/Semantic' },
        { step: '3', name: 'Query Processing', desc: 'Normalize, Expand' },
        { step: '4', name: 'Hybrid Search', desc: 'FAISS + BM25' },
        { step: '5', name: 'Reranking', desc: 'BGE Cross-encoder' },
        { step: '6', name: 'LLM Generation', desc: 'Qwen2.5-3B' }
    ];

    pipelineSteps.forEach((item, i) => {
        const row = Math.floor(i / 3);
        const col = i % 3;
        const x = 0.5 + col * 3.1;
        const y = 1.4 + row * 2;

        // Step circle
        slide6.addShape(pptx.shapes.OVAL, {
            x: x + 1.1, y: y, w: 0.5, h: 0.5,
            fill: { color: COLORS.secondary }
        });

        slide6.addText(item.step, {
            x: x + 1.1, y: y + 0.05, w: 0.5, h: 0.4,
            fontSize: 14, bold: true, color: COLORS.white,
            align: 'center', fontFace: 'Arial'
        });

        // Box
        slide6.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
            x: x, y: y + 0.6, w: 2.8, h: 1,
            fill: { color: COLORS.bgLight },
            line: { color: COLORS.accent, pt: 1 },
            rectRadius: 0.08
        });

        slide6.addText(item.name, {
            x: x + 0.1, y: y + 0.7, w: 2.6, h: 0.4,
            fontSize: 12, bold: true, color: COLORS.primary,
            align: 'center', fontFace: 'Arial'
        });

        slide6.addText(item.desc, {
            x: x + 0.1, y: y + 1.1, w: 2.6, h: 0.35,
            fontSize: 10, color: COLORS.textLight,
            align: 'center', fontFace: 'Arial'
        });

        // Arrow
        if (i < 5 && col < 2) {
            slide6.addShape(pptx.shapes.RIGHT_ARROW, {
                x: x + 2.85, y: y + 0.95, w: 0.25, h: 0.25,
                fill: { color: COLORS.accent }
            });
        }
    });

    // ========== SLIDE 7: Core Features ==========
    let slide7 = pptx.addSlide();
    addSlideHeader(slide7, pptx, 'TÍNH NĂNG HỆ THỐNG');

    // Feature categories
    slide7.addText('Tính năng cốt lõi (Core)', {
        x: 0.5, y: 1.2, w: 4.5, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.primary,
        fontFace: 'Arial'
    });

    const coreFeatures = ['Hỏi đáp RAG Sync/Stream', 'Hybrid Search (FAISS+BM25)', 'BGE Reranker', 'Multi-hop Context', 'Multi-KB Support', 'Vietnamese Processing'];

    coreFeatures.forEach((feat, i) => {
        slide7.addText('✓ ' + feat, {
            x: 0.5, y: 1.6 + i * 0.35, w: 4.5, h: 0.35,
            fontSize: 11, color: COLORS.success,
            fontFace: 'Arial'
        });
    });

    slide7.addText('Tính năng nâng cao (v2.3)', {
        x: 5.2, y: 1.2, w: 4.3, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.primary,
        fontFace: 'Arial'
    });

    const advFeatures = ['RRF Fusion Multi-query', 'CRAG-lite Evaluation', 'Graph RAG (Legal)', 'Multi-tier Cache', 'Parallel Search'];

    advFeatures.forEach((feat, i) => {
        slide7.addText('✓ ' + feat, {
            x: 5.2, y: 1.6 + i * 0.35, w: 4.3, h: 0.35,
            fontSize: 11, color: COLORS.success,
            fontFace: 'Arial'
        });
    });

    // Feature completion pie chart
    slide7.addChart(pptx.charts.PIE, [{
        name: 'Features',
        labels: ['Hoàn thành', 'Kế hoạch'],
        values: [21, 3]
    }], {
        x: 3, y: 3.5, w: 4, h: 1.8,
        showTitle: true,
        title: 'Tiến độ tính năng',
        titleFontSize: 11,
        showPercent: true,
        showLegend: true,
        legendPos: 'r',
        chartColors: [COLORS.success, COLORS.textLight]
    });

    // ========== SLIDE 8: Technology Stack ==========
    let slide8 = pptx.addSlide();
    addSlideHeader(slide8, pptx, 'CÔNG NGHỆ SỬ DỤNG');

    // Backend
    slide8.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
        x: 0.5, y: 1.2, w: 4.5, h: 2.2,
        fill: { color: COLORS.bgLight },
        line: { color: COLORS.secondary, pt: 2 },
        rectRadius: 0.1
    });

    slide8.addText('Backend', {
        x: 0.7, y: 1.3, w: 4, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.secondary,
        fontFace: 'Arial'
    });

    const backend = ['Python 3.10-3.11', 'FastAPI 0.100+', 'Pydantic 2.x', 'FAISS 1.7+', 'llama-cpp-python 0.2+'];
    backend.forEach((tech, i) => {
        slide8.addText('• ' + tech, {
            x: 0.7, y: 1.7 + i * 0.35, w: 4, h: 0.35,
            fontSize: 11, color: COLORS.text,
            fontFace: 'Arial'
        });
    });

    // AI Models
    slide8.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
        x: 5.2, y: 1.2, w: 4.3, h: 2.2,
        fill: { color: COLORS.bgLight },
        line: { color: 'ed8936', pt: 2 },
        rectRadius: 0.1
    });

    slide8.addText('AI Models', {
        x: 5.4, y: 1.3, w: 4, h: 0.4,
        fontSize: 14, bold: true, color: 'ed8936',
        fontFace: 'Arial'
    });

    const models = ['Qwen2.5-3B-Instruct (~2GB)', 'vietnamese-bi-encoder (~500MB)', 'bge-reranker-v2-m3 (~1.5GB)'];
    models.forEach((model, i) => {
        slide8.addText('• ' + model, {
            x: 5.4, y: 1.7 + i * 0.4, w: 4, h: 0.4,
            fontSize: 11, color: COLORS.text,
            fontFace: 'Arial'
        });
    });

    // Infrastructure
    slide8.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
        x: 0.5, y: 3.6, w: 9, h: 1.5,
        fill: { color: COLORS.bgLight },
        line: { color: COLORS.success, pt: 2 },
        rectRadius: 0.1
    });

    slide8.addText('Infrastructure & Frontend', {
        x: 0.7, y: 3.7, w: 8, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.success,
        fontFace: 'Arial'
    });

    slide8.addText('Docker 20.10+ | Docker Compose 2.x | Prometheus | Grafana | Chart.js | Marked.js | DOMPurify', {
        x: 0.7, y: 4.15, w: 8.5, h: 0.8,
        fontSize: 12, color: COLORS.text,
        fontFace: 'Arial'
    });

    // ========== SLIDE 9: Performance Optimization ==========
    let slide9 = pptx.addSlide();
    addSlideHeader(slide9, pptx, 'TỐI ƯU HIỆU NĂNG');

    // Optimization phases
    const phases = [
        { phase: 'Phase 1', name: 'Config Tuning', items: 'HYBRID_ALPHA: 0.75, BM25_BOOST: 1.0' },
        { phase: 'Phase 2', name: 'Enhanced Caching', items: 'Embedding: 5000, Rerank: 10000' },
        { phase: 'Phase 3', name: 'Reranker Opt', items: 'FP16: true, Batch: 8' },
        { phase: 'Phase 4', name: 'LLM Opt', items: 'N_BATCH: 512, MMAP: true' },
        { phase: 'Phase 5', name: 'Parallel Search', items: 'Workers: 2' }
    ];

    phases.forEach((p, i) => {
        const x = 0.5 + (i % 3) * 3.1;
        const y = 1.3 + Math.floor(i / 3) * 1.8;

        slide9.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
            x: x, y: y, w: 2.9, h: 1.5,
            fill: { color: COLORS.white },
            line: { color: COLORS.accent, pt: 2 },
            rectRadius: 0.08
        });

        slide9.addText(p.phase, {
            x: x + 0.1, y: y + 0.1, w: 2.7, h: 0.35,
            fontSize: 10, color: COLORS.textLight,
            fontFace: 'Arial'
        });

        slide9.addText(p.name, {
            x: x + 0.1, y: y + 0.4, w: 2.7, h: 0.4,
            fontSize: 13, bold: true, color: COLORS.primary,
            fontFace: 'Arial'
        });

        slide9.addText(p.items, {
            x: x + 0.1, y: y + 0.85, w: 2.7, h: 0.55,
            fontSize: 9, color: COLORS.text,
            fontFace: 'Arial'
        });
    });

    // Cache architecture
    slide9.addText('Kiến trúc Cache đa tầng:', {
        x: 0.5, y: 4.5, w: 9, h: 0.4,
        fontSize: 12, bold: true, color: COLORS.primary,
        fontFace: 'Arial'
    });

    slide9.addText('Layer 1: Exact Cache (TTL 24h) → Layer 2: Semantic Cache (sim > 0.88) → Layer 3: Embedding Cache (5000) → Layer 4: Rerank Cache (10000)', {
        x: 0.5, y: 4.9, w: 9, h: 0.4,
        fontSize: 10, color: COLORS.text,
        fontFace: 'Arial'
    });

    // ========== SLIDE 10: Testing & Statistics ==========
    let slide10 = pptx.addSlide();
    addSlideHeader(slide10, pptx, 'THỐNG KÊ DỰ ÁN');

    // Stats chart
    slide10.addChart(pptx.charts.BAR, [{
        name: 'Giá trị',
        labels: ['Lines of Code', 'Python Modules', 'Unit Tests', 'API Endpoints'],
        values: [27600, 40, 201, 57]
    }], {
        x: 0.5, y: 1.3, w: 5, h: 3,
        barDir: 'bar',
        showTitle: false,
        showLegend: false,
        chartColors: [COLORS.secondary],
        showValue: true,
        dataLabelPosition: 'outEnd',
        dataLabelColor: COLORS.text,
        showCatAxisTitle: false,
        showValAxisTitle: false
    });

    // Code distribution pie
    slide10.addChart(pptx.charts.PIE, [{
        name: 'LOC Distribution',
        labels: ['Frontend', 'Core Engine', 'Routes', 'Entry Point', 'Tests'],
        values: [10300, 5400, 4200, 1700, 2000]
    }], {
        x: 5.5, y: 1.3, w: 4, h: 2.8,
        showTitle: true,
        title: 'Phân bố Code (LOC)',
        titleFontSize: 11,
        showPercent: true,
        showLegend: true,
        legendPos: 'b',
        chartColors: [COLORS.accent, COLORS.secondary, COLORS.success, COLORS.warning, COLORS.textLight]
    });

    // Test coverage
    slide10.addText('Test Coverage: ~88% | Framework: pytest', {
        x: 0.5, y: 4.5, w: 9, h: 0.4,
        fontSize: 12, color: COLORS.text,
        fontFace: 'Arial'
    });

    // ========== SLIDE 11: Security ==========
    let slide11 = pptx.addSlide();
    addSlideHeader(slide11, pptx, 'BẢO MẬT');

    // Completed security features
    slide11.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
        x: 0.5, y: 1.2, w: 4.5, h: 2.5,
        fill: { color: 'c6f6d5' },
        line: { color: COLORS.success, pt: 2 },
        rectRadius: 0.1
    });

    slide11.addText('Đã triển khai', {
        x: 0.7, y: 1.3, w: 4, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.success,
        fontFace: 'Arial'
    });

    const securityDone = [
        'Pydantic Field Validators',
        'Path Traversal Prevention',
        'Max Length Limits',
        'DOMPurify XSS Protection',
        'Offline Libraries (no CDN)'
    ];

    securityDone.forEach((item, i) => {
        slide11.addText('✓ ' + item, {
            x: 0.7, y: 1.75 + i * 0.4, w: 4, h: 0.35,
            fontSize: 11, color: COLORS.text,
            fontFace: 'Arial'
        });
    });

    // Planned security features
    slide11.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
        x: 5.2, y: 1.2, w: 4.3, h: 2.5,
        fill: { color: 'feebc8' },
        line: { color: COLORS.warning, pt: 2 },
        rectRadius: 0.1
    });

    slide11.addText('Kế hoạch', {
        x: 5.4, y: 1.3, w: 4, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.warning,
        fontFace: 'Arial'
    });

    const securityPlanned = [
        'API Key Authentication',
        'OAuth Integration',
        'Rate Limiting'
    ];

    securityPlanned.forEach((item, i) => {
        slide11.addText('○ ' + item, {
            x: 5.4, y: 1.75 + i * 0.4, w: 4, h: 0.35,
            fontSize: 11, color: COLORS.text,
            fontFace: 'Arial'
        });
    });

    // ========== SLIDE 12: Deployment ==========
    let slide12 = pptx.addSlide();
    addSlideHeader(slide12, pptx, 'TRIỂN KHAI');

    // Local deployment
    slide12.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
        x: 0.5, y: 1.2, w: 4.5, h: 2.8,
        fill: { color: COLORS.bgLight },
        line: { color: COLORS.secondary, pt: 2 },
        rectRadius: 0.1
    });

    slide12.addText('Triển khai Local', {
        x: 0.7, y: 1.3, w: 4, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.secondary,
        fontFace: 'Arial'
    });

    const localSteps = [
        '1. Clone repository',
        '2. python -m venv .venv',
        '3. pip install -r requirements.txt',
        '4. cp .env.example .env',
        '5. python index_and_run.py --build-index',
        '6. python index_and_run.py'
    ];

    localSteps.forEach((step, i) => {
        slide12.addText(step, {
            x: 0.7, y: 1.75 + i * 0.38, w: 4, h: 0.35,
            fontSize: 10, color: COLORS.text,
            fontFace: 'Courier New'
        });
    });

    // Docker deployment
    slide12.addShape(pptx.shapes.ROUNDED_RECTANGLE, {
        x: 5.2, y: 1.2, w: 4.3, h: 2.8,
        fill: { color: COLORS.bgLight },
        line: { color: COLORS.accent, pt: 2 },
        rectRadius: 0.1
    });

    slide12.addText('Triển khai Docker', {
        x: 5.4, y: 1.3, w: 4, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.accent,
        fontFace: 'Arial'
    });

    const dockerSteps = [
        'docker-compose up -d',
        '',
        '# With monitoring',
        'docker-compose --profile',
        '  monitoring up -d',
        '',
        '# View logs',
        'docker-compose logs -f rag-app'
    ];

    dockerSteps.forEach((step, i) => {
        slide12.addText(step, {
            x: 5.4, y: 1.75 + i * 0.32, w: 4, h: 0.3,
            fontSize: 10, color: COLORS.text,
            fontFace: 'Courier New'
        });
    });

    // Requirements
    slide12.addText('Yêu cầu: CPU 4+ cores | RAM 16GB+ | Storage 50GB+ | No GPU required', {
        x: 0.5, y: 4.3, w: 9, h: 0.4,
        fontSize: 11, color: COLORS.textLight,
        fontFace: 'Arial'
    });

    // ========== SLIDE 13: Roadmap ==========
    let slide13 = pptx.addSlide();
    addSlideHeader(slide13, pptx, 'KẾ HOẠCH PHÁT TRIỂN');

    // Version history timeline
    const versions = [
        { ver: 'v1.0', date: '11/2024', desc: 'Initial Release' },
        { ver: 'v2.0', date: '12/2024', desc: 'Core Refactoring, 201 Tests' },
        { ver: 'v2.1', date: '12/2024', desc: 'API Versioning, Docker' },
        { ver: 'v2.3', date: '01/2025', desc: 'Performance Optimization' }
    ];

    // Timeline line
    slide13.addShape(pptx.shapes.RECTANGLE, {
        x: 0.8, y: 2.1, w: 8.4, h: 0.05,
        fill: { color: COLORS.accent }
    });

    versions.forEach((v, i) => {
        const x = 0.8 + i * 2.3;

        // Circle marker
        slide13.addShape(pptx.shapes.OVAL, {
            x: x + 0.5, y: 1.95, w: 0.35, h: 0.35,
            fill: { color: COLORS.secondary }
        });

        // Version label
        slide13.addText(v.ver, {
            x: x, y: 1.4, w: 1.5, h: 0.4,
            fontSize: 14, bold: true, color: COLORS.primary,
            align: 'center', fontFace: 'Arial'
        });

        // Date
        slide13.addText(v.date, {
            x: x, y: 2.4, w: 1.5, h: 0.3,
            fontSize: 10, color: COLORS.textLight,
            align: 'center', fontFace: 'Arial'
        });

        // Description
        slide13.addText(v.desc, {
            x: x - 0.3, y: 2.7, w: 2, h: 0.5,
            fontSize: 9, color: COLORS.text,
            align: 'center', fontFace: 'Arial'
        });
    });

    // Future plans
    slide13.addText('Kế hoạch sắp tới:', {
        x: 0.5, y: 3.5, w: 9, h: 0.4,
        fontSize: 14, bold: true, color: COLORS.primary,
        fontFace: 'Arial'
    });

    const futurePlans = [
        { priority: 'P1', item: 'Authentication (API Key)', status: 'Kế hoạch' },
        { priority: 'P2', item: 'OAuth Integration', status: 'Kế hoạch' },
        { priority: 'P2', item: 'Rate Limiting', status: 'Kế hoạch' },
        { priority: 'P3', item: 'Advanced Analytics', status: 'Kế hoạch' }
    ];

    futurePlans.forEach((plan, i) => {
        const x = 0.5 + (i % 2) * 4.7;
        const y = 3.95 + Math.floor(i / 2) * 0.55;

        slide13.addText(`[${plan.priority}] ${plan.item}`, {
            x: x, y: y, w: 4.5, h: 0.4,
            fontSize: 11, color: COLORS.text,
            fontFace: 'Arial'
        });
    });

    // ========== SLIDE 14: Thank You ==========
    let slide14 = pptx.addSlide();
    slide14.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: '100%',
        fill: { color: COLORS.primary }
    });

    slide14.addText('CẢM ƠN QUÝ VỊ\nĐÃ LẮNG NGHE', {
        x: 0.5, y: 1.8, w: 9, h: 1.2,
        fontSize: 36, bold: true, color: COLORS.white,
        align: 'center', fontFace: 'Arial'
    });

    slide14.addShape(pptx.shapes.RECTANGLE, {
        x: 3.5, y: 3.2, w: 3, h: 0.06,
        fill: { color: COLORS.accent }
    });

    slide14.addText('HVHQ RAG Assistant v2.3.0', {
        x: 0.5, y: 3.5, w: 9, h: 0.5,
        fontSize: 18, color: COLORS.accent,
        align: 'center', fontFace: 'Arial'
    });

    slide14.addText('Khoa Kỹ thuật Cơ sở\nHọc viện Hải quân Việt Nam', {
        x: 0.5, y: 4.2, w: 9, h: 0.7,
        fontSize: 14, color: COLORS.textLight,
        align: 'center', fontFace: 'Arial'
    });

    // Save the presentation
    const outputPath = path.join(__dirname, 'HVHQ_RAG_Assistant_Overview.pptx');
    await pptx.writeFile({ fileName: outputPath });

    console.log(`\n✅ Presentation created successfully!`);
    console.log(`📁 Output: ${outputPath}`);
    console.log(`📊 Total slides: 14`);

    return outputPath;
}

// Helper function to add slide header
function addSlideHeader(slide, pptx, title) {
    // Header background
    slide.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 0.9,
        fill: { color: COLORS.primary }
    });

    // Title
    slide.addText(title, {
        x: 0.5, y: 0.25, w: 9, h: 0.5,
        fontSize: 22, bold: true, color: COLORS.white,
        fontFace: 'Arial'
    });

    // Accent line
    slide.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0.9, w: '100%', h: 0.06,
        fill: { color: COLORS.accent }
    });
}

// Run the script
createPresentation()
    .then(() => {
        console.log('\n🎉 Done!');
        process.exit(0);
    })
    .catch(err => {
        console.error('❌ Error:', err);
        process.exit(1);
    });
