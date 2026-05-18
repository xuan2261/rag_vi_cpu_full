const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..");
const OUT_DIR = path.join(ROOT, "baocaothuyetminh");
const MEDIA_DIR = path.join(OUT_DIR, "_extracted_report", "media");
const UI_DIR = path.join(ROOT, "plans", "reports", "ui-test-260114-1951");

const PPTX_OUT = path.join(OUT_DIR, "hvhq-rag-master-competition-deck-2026-v5.pptx");
const MD_OUT = path.join(OUT_DIR, "hvhq-rag-notebooklm-master-source-v5.md");

const img = {
  logo: path.join(ROOT, "static", "logo.png"),
  ragPipeline: path.join(MEDIA_DIR, "image1.png"),
  architecture: path.join(MEDIA_DIR, "image2.png"),
  kbBuild: path.join(MEDIA_DIR, "image3.png"),
  chatDemo: path.join(MEDIA_DIR, "image4.png"),
  logging: path.join(MEDIA_DIR, "image5.png"),
  debug: path.join(MEDIA_DIR, "image6.png"),
  router: path.join(MEDIA_DIR, "image7.png"),
  homeDark: path.join(UI_DIR, "01-home.png"),
  analytics: path.join(UI_DIR, "02-analytics.png"),
};

const pptx = new pptxgen();
pptx.layout = "LAYOUT_WIDE";
pptx.author = "Nhom tac gia HVHQ RAG";
pptx.company = "Hoc vien Hai quan";
pptx.subject = "Master competition deck du thi Sang tao KHCN 2026 - HVHQ RAG Assistant";
pptx.title = "HVHQ RAG Assistant - Master Competition Deck 2026 v5";
pptx.lang = "vi-VN";
pptx.theme = { headFontFace: "Cambria", bodyFontFace: "Calibri", lang: "vi-VN" };
pptx.defineLayout({ name: "LAYOUT_WIDE", width: 13.333, height: 7.5 });

const W = 13.333;
const H = 7.5;
let slideNo = 0;

const C = {
  navy: "0B1F33",
  navy2: "12324A",
  teal: "16877F",
  tealDark: "0F766E",
  gold: "D8A31A",
  amber: "F6D365",
  blue: "2563EB",
  green: "2F855A",
  red: "B42318",
  violet: "6D5BD0",
  ink: "1F2937",
  muted: "64748B",
  line: "D8E3E7",
  light: "F7FAFC",
  ice: "EAF4F4",
  white: "FFFFFF",
};

function exists(file) {
  return file && fs.existsSync(file);
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  if (b.length >= 24 && b.toString("ascii", 1, 4) === "PNG") {
    return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
  }
  return { w: 1600, h: 900 };
}

function imageFit(slide, file, x, y, w, h, opts = {}) {
  if (!exists(file)) {
    slide.addShape(pptx.ShapeType.roundRect, {
      x, y, w, h,
      rectRadius: 0.08,
      fill: { color: "F1F5F9" },
      line: { color: C.line, width: 1 },
    });
    slide.addText("Ảnh chưa có", {
      x, y: y + h / 2 - 0.1, w, h: 0.25,
      fontFace: "Calibri", fontSize: 12, color: C.muted, align: "center", margin: 0,
    });
    return;
  }
  if (opts.frame) {
    slide.addShape(pptx.ShapeType.roundRect, {
      x: x - 0.03, y: y - 0.03, w: w + 0.06, h: h + 0.06,
      rectRadius: 0.08,
      fill: { color: opts.frameColor || C.white },
      line: { color: opts.lineColor || C.line, width: 1 },
      shadow: opts.shadow ? { type: "outer", color: "000000", opacity: 0.12, blur: 1, angle: 45, distance: 1 } : undefined,
    });
  }
  const size = pngSize(file);
  const r = opts.cover ? Math.max(w / size.w, h / size.h) : Math.min(w / size.w, h / size.h);
  const iw = size.w * r;
  const ih = size.h * r;
  const ix = x + (w - iw) / 2;
  const iy = y + (h - ih) / 2;
  slide.addImage({ path: file, x: ix, y: iy, w: iw, h: ih });
}

function footer(slide, appendix = false) {
  slide.addShape(pptx.ShapeType.line, {
    x: 0.55, y: 7.13, w: 12.25, h: 0,
    line: { color: appendix ? "B7C6D1" : C.line, width: 0.5 },
  });
  slide.addText(appendix ? "HVHQ RAG Assistant | Phụ lục kỹ thuật" : "HVHQ RAG Assistant | Báo cáo dự thi Sáng tạo KH&CN 2026", {
    x: 0.55, y: 7.18, w: 10.6, h: 0.18,
    fontFace: "Calibri", fontSize: 8.5, color: appendix ? "5B7080" : C.muted, margin: 0,
  });
  slide.addText(String(slideNo), {
    x: 12.15, y: 7.16, w: 0.6, h: 0.22,
    fontFace: "Calibri", fontSize: 9, color: appendix ? "5B7080" : C.muted, align: "right", margin: 0,
  });
}

function base(title, kicker = "", appendix = false) {
  const s = pptx.addSlide();
  slideNo += 1;
  s.background = { color: appendix ? "F3F7FA" : C.light };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.22, fill: { color: appendix ? C.navy2 : C.teal } });
  if (kicker) {
    s.addText(kicker.toUpperCase(), {
      x: 0.58, y: 0.48, w: 3.2, h: 0.2,
      fontFace: "Calibri", fontSize: 9.2, bold: true, color: appendix ? C.blue : C.tealDark, margin: 0, fit: "shrink",
    });
  }
  s.addText(title, {
    x: 0.55, y: 0.68, w: 12.2, h: 0.56,
    fontFace: "Cambria", fontSize: 27, bold: true, color: C.navy, margin: 0, fit: "shrink",
  });
  footer(s, appendix);
  return s;
}

function card(slide, x, y, w, h, title, body, opts = {}) {
  slide.addShape(pptx.ShapeType.roundRect, {
    x, y, w, h,
    rectRadius: 0.08,
    fill: { color: opts.fill || C.white },
    line: { color: opts.line || C.line, width: opts.lineWidth || 1 },
    shadow: opts.shadow ? { type: "outer", color: "000000", opacity: 0.08, blur: 1, angle: 45, distance: 1 } : undefined,
  });
  if (opts.badge) {
    slide.addShape(pptx.ShapeType.ellipse, {
      x: x + 0.18, y: y + 0.18, w: 0.42, h: 0.42,
      fill: { color: opts.badgeColor || C.teal }, line: { color: opts.badgeColor || C.teal },
    });
    slide.addText(opts.badge, {
      x: x + 0.18, y: y + 0.255, w: 0.42, h: 0.15,
      fontFace: "Calibri", fontSize: 8.8, bold: true, color: C.white, align: "center", margin: 0,
    });
  }
  slide.addText(title, {
    x: x + 0.22 + (opts.badge ? 0.52 : 0),
    y: y + 0.18,
    w: w - 0.44 - (opts.badge ? 0.52 : 0),
    h: 0.35,
    fontFace: "Cambria", fontSize: opts.titleSize || 15.8, bold: true,
    color: opts.titleColor || C.navy, margin: 0, fit: "shrink",
  });
  slide.addText(body, {
    x: x + 0.22,
    y: y + (h < 0.95 ? 0.48 : 0.68),
    w: w - 0.44,
    h: Math.max(0.14, h - (h < 0.95 ? 0.58 : 0.84)),
    fontFace: "Calibri", fontSize: opts.bodySize || 11.8,
    color: opts.bodyColor || C.ink, margin: 0.02, fit: "shrink", valign: "top",
  });
}

function stat(slide, x, y, w, value, label, color, note = "") {
  slide.addShape(pptx.ShapeType.roundRect, {
    x, y, w, h: 1.15,
    rectRadius: 0.08,
    fill: { color: C.white },
    line: { color: C.line, width: 1 },
  });
  slide.addText(value, {
    x: x + 0.16, y: y + 0.12, w: w - 0.32, h: 0.48,
    fontFace: "Cambria", fontSize: 27, bold: true, color, margin: 0, fit: "shrink",
  });
  slide.addText(label, {
    x: x + 0.16, y: y + 0.62, w: w - 0.32, h: 0.24,
    fontFace: "Calibri", fontSize: 10.8, bold: true, color: C.ink, margin: 0, fit: "shrink",
  });
  if (note) {
    slide.addText(note, {
      x: x + 0.16, y: y + 0.88, w: w - 0.32, h: 0.18,
      fontFace: "Calibri", fontSize: 8.9, color: C.muted, margin: 0, fit: "shrink",
    });
  }
}

function band(slide, text, y = 5.95, color = C.teal) {
  slide.addShape(pptx.ShapeType.roundRect, {
    x: 0.78, y, w: 11.78, h: 0.68,
    rectRadius: 0.08,
    fill: { color: color === C.gold ? "FFF7D6" : "E6FFFA" },
    line: { color, width: 1 },
  });
  slide.addText(text, {
    x: 1.02, y: y + 0.14, w: 11.3, h: 0.36,
    fontFace: "Calibri", fontSize: 14.2, bold: true, color: C.navy, align: "center", margin: 0, fit: "shrink",
  });
}

function arrow(slide, x, y, w, color = C.muted) {
  slide.addShape(pptx.ShapeType.line, { x, y, w, h: 0, line: { color, width: 1.2, endArrowType: "triangle" } });
}

function pill(slide, x, y, w, text, color) {
  slide.addShape(pptx.ShapeType.roundRect, { x, y, w, h: 0.34, rectRadius: 0.08, fill: { color }, line: { color } });
  slide.addText(text, {
    x: x + 0.06, y: y + 0.095, w: w - 0.12, h: 0.12,
    fontFace: "Calibri", fontSize: 9.2, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
}

function source(slide, text) {
  slide.addText("Nguồn: " + text, {
    x: 0.75, y: 6.88, w: 11.85, h: 0.16,
    fontFace: "Calibri", fontSize: 7.5, italic: true, color: C.muted, align: "right", margin: 0,
  });
}

function speaker(slide, lines) {
  const text = Array.isArray(lines) ? lines.join("\n") : lines;
  if (text) slide.addNotes(text);
}

function step(slide, x, y, w, h, n, title, body, color) {
  slide.addShape(pptx.ShapeType.roundRect, {
    x, y, w, h, rectRadius: 0.08,
    fill: { color: C.white }, line: { color, width: 1.1 },
  });
  slide.addShape(pptx.ShapeType.ellipse, { x: x + 0.14, y: y + 0.16, w: 0.36, h: 0.36, fill: { color }, line: { color } });
  slide.addText(n, { x: x + 0.14, y: y + 0.225, w: 0.36, h: 0.12, fontSize: 8, bold: true, color: C.white, align: "center", margin: 0 });
  slide.addText(title, { x: x + 0.62, y: y + 0.14, w: w - 0.76, h: 0.24, fontFace: "Cambria", fontSize: 12.8, bold: true, color: C.navy, margin: 0, fit: "shrink" });
  slide.addText(body, { x: x + 0.22, y: y + 0.55, w: w - 0.44, h: h - 0.68, fontFace: "Calibri", fontSize: 10.2, color: C.ink, margin: 0.02, fit: "shrink", align: "center" });
}

function node(slide, x, y, w, h, title, body, color, fill = C.white) {
  slide.addShape(pptx.ShapeType.roundRect, {
    x, y, w, h, rectRadius: 0.08,
    fill: { color: fill }, line: { color, width: 1.2 },
    shadow: { type: "outer", color: "000000", opacity: 0.09, blur: 1, angle: 45, distance: 1 },
  });
  slide.addShape(pptx.ShapeType.ellipse, { x: x + 0.16, y: y + 0.16, w: 0.34, h: 0.34, fill: { color }, line: { color } });
  slide.addText(title, { x: x + 0.62, y: y + 0.14, w: w - 0.82, h: 0.24, fontFace: "Cambria", fontSize: 12.8, bold: true, color: C.navy, margin: 0, fit: "shrink" });
  slide.addText(body, { x: x + 0.22, y: y + 0.58, w: w - 0.44, h: h - 0.68, fontFace: "Calibri", fontSize: 10.0, color: C.ink, align: "center", margin: 0.02, fit: "shrink" });
}

function miniBadge(slide, x, y, text, color) {
  slide.addShape(pptx.ShapeType.roundRect, { x, y, w: 1.18, h: 0.34, rectRadius: 0.05, fill: { color }, line: { color } });
  slide.addText(text, { x, y: y + 0.09, w: 1.18, h: 0.12, fontFace: "Calibri", fontSize: 7.8, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink" });
}

// 1 Cover
{
  const s = pptx.addSlide();
  slideNo += 1;
  s.background = { color: C.navy };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: H, fill: { color: C.navy } });
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.18, fill: { color: C.gold } });
  imageFit(s, img.logo, 0.65, 0.42, 0.78, 0.95);
  s.addText("HỌC VIỆN HẢI QUÂN", { x: 1.55, y: 0.52, w: 4, h: 0.24, fontFace: "Calibri", fontSize: 11, bold: true, color: "DDEBFF", margin: 0 });
  s.addText("SÁNG TẠO KH&CN CHO CÁN BỘ, GIẢNG VIÊN TRẺ VÀ HỌC VIÊN LẦN THỨ BA", { x: 1.55, y: 0.83, w: 7.4, h: 0.2, fontFace: "Calibri", fontSize: 8.5, color: "BFD7EA", margin: 0 });
  s.addText("AI nội bộ cho tri thức Học viện Hải quân", { x: 0.78, y: 1.68, w: 6.8, h: 0.42, fontFace: "Cambria", fontSize: 25, bold: true, color: C.gold, margin: 0, fit: "shrink" });
  s.addText("Hỏi bằng tiếng Việt.\nTrả lời có nguồn.\nChạy offline trên CPU.", {
    x: 0.78, y: 2.18, w: 6.55, h: 1.32,
    fontFace: "Cambria", fontSize: 31, bold: true, color: C.white, margin: 0, fit: "shrink",
  });
  s.addText("Xây dựng phần mềm Chatbot AI nội bộ hỗ trợ tra cứu thông tin trên mạng LAN tại Học viện Hải quân", {
    x: 0.82, y: 3.72, w: 6.15, h: 0.55,
    fontFace: "Calibri", fontSize: 14, color: "DDEBFF", margin: 0, fit: "shrink",
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 0.82, y: 4.55, w: 6.1, h: 0.5, rectRadius: 0.08, fill: { color: "143B5D" }, line: { color: "2A5574" } });
  s.addText("Đại úy Bùi Thanh Xuân | Đại úy Nguyễn Thế Anh | Thiếu tá Hồ Thị Sương", { x: 1.02, y: 4.71, w: 5.7, h: 0.14, fontFace: "Calibri", fontSize: 9.4, color: C.white, align: "center", margin: 0, fit: "shrink" });
  imageFit(s, img.chatDemo, 7.55, 1.28, 5.25, 3.9, { frame: true, frameColor: "143B5D", lineColor: "2A5574", shadow: true });
  stat(s, 0.85, 5.68, 1.72, "Offline", "không gửi dữ liệu", C.gold);
  stat(s, 2.82, 5.68, 1.72, "CPU", "không bắt buộc GPU", C.teal);
  stat(s, 4.78, 5.68, 1.72, "Citation", "kiểm chứng nguồn", C.blue);
  s.addText("Báo cáo dự thi | 2026", { x: 7.55, y: 5.42, w: 5.25, h: 0.24, fontFace: "Calibri", fontSize: 10.5, color: "BFD7EA", align: "center", margin: 0 });
  s.addText(String(slideNo), { x: 12.1, y: 7.16, w: 0.6, h: 0.18, fontFace: "Calibri", fontSize: 9, color: "BFD7EA", align: "right", margin: 0 });
  speaker(s, [
    "Mở đầu bằng nhu cầu thực tế: khai thác tri thức nội bộ bằng AI nhưng vẫn bảo đảm dữ liệu nằm trong mạng nội bộ.",
    "Nhấn ba cam kết trên trang bìa: hỏi bằng tiếng Việt, trả lời có nguồn, chạy offline trên CPU.",
    "Không đi sâu kỹ thuật ở slide này; chỉ đặt bối cảnh sản phẩm và nhóm tác giả.",
  ]);
}

// 2 Executive thesis
{
  const s = base("Tóm tắt giá trị đề tài", "Tổng quan");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.82, y: 1.35, w: 11.75, h: 1.38, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Biến kho tài liệu nội bộ thành trợ lý hỏi đáp có căn cứ", { x: 1.2, y: 1.67, w: 10.95, h: 0.36, fontFace: "Cambria", fontSize: 22, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink" });
  s.addText("Vận hành trong LAN, không phụ thuộc cloud, trả lời bằng tiếng Việt kèm nguồn kiểm chứng.", { x: 1.25, y: 2.15, w: 10.85, h: 0.2, fontFace: "Calibri", fontSize: 11.5, color: "DDEBFF", align: "center", margin: 0, fit: "shrink" });
  const proofs = [
    ["Offline/LAN", "Dữ liệu không rời máy chủ nội bộ", C.teal, "AN TOÀN"],
    ["Citation", "Mỗi câu trả lời có source card để đối chiếu", C.blue, "TIN CẬY"],
    ["CPU-only", "Không bắt buộc GPU, kiểm soát chi phí", C.gold, "KHẢ THI"],
  ];
  proofs.forEach((p, i) => {
    const x = 1.05 + i * 4.05;
    s.addShape(pptx.ShapeType.roundRect, { x, y: 3.18, w: 3.45, h: 1.88, rectRadius: 0.08, fill: { color: C.white }, line: { color: p[2], width: 1.2 }, shadow: { type: "outer", color: "000000", opacity: 0.1, blur: 1, angle: 45, distance: 1 } });
    s.addShape(pptx.ShapeType.ellipse, { x: x + 0.18, y: 3.44, w: 0.64, h: 0.64, fill: { color: p[2] }, line: { color: p[2] } });
    s.addText(String(i + 1), { x: x + 0.18, y: 3.61, w: 0.64, h: 0.16, fontFace: "Calibri", fontSize: 12, bold: true, color: C.white, align: "center", margin: 0 });
    s.addText(p[0], { x: x + 0.95, y: 3.45, w: 2.1, h: 0.25, fontFace: "Cambria", fontSize: 16, bold: true, color: C.navy, margin: 0, fit: "shrink" });
    s.addText(p[1], { x: x + 0.38, y: 4.05, w: 2.65, h: 0.36, fontFace: "Calibri", fontSize: 10.2, color: C.ink, align: "center", margin: 0, fit: "shrink" });
    miniBadge(s, x + 1.13, 4.58, p[3], p[2]);
  });
  band(s, "Ba giá trị trọng tâm: An toàn - Tin cậy - Khả thi triển khai.", 6.02);
  speaker(s, [
    "Dẫn dắt ngắn gọn: hệ thống biến kho tài liệu nội bộ thành trợ lý hỏi đáp có căn cứ.",
    "Giải thích từng trụ cột bằng một câu: an toàn vì chạy trong LAN, tin cậy vì có citation, khả thi vì không bắt buộc GPU.",
    "Kết thúc slide bằng thông điệp: đây là sản phẩm có thể thử nghiệm trong điều kiện hạ tầng hiện có.",
  ]);
}

// 3 Agenda
{
  const s = base("Nội dung báo cáo", "Mở đầu");
  const groups = [
    ["1", "Bài toán và giải pháp", "Tính cấp thiết, khoảng trống giải pháp, định vị HVHQ RAG.", C.teal],
    ["2", "Cách hệ thống hoạt động", "Workflow người dùng, RAG pipeline, Knowledge Base pipeline.", C.blue],
    ["3", "Minh chứng sản phẩm", "Demo UI, citation, debug trace, monitoring, performance.", C.gold],
    ["4", "Giá trị và triển khai", "Hiệu quả, mức độ đáp ứng tiêu chí, rủi ro, roadmap, nhân rộng.", C.green],
  ];
  groups.forEach((g, i) => {
    card(s, 0.85 + (i % 2) * 6.0, 1.55 + Math.floor(i / 2) * 2.02, 5.45, 1.42, g[1], g[2], {
      badge: g[0], badgeColor: g[3], bodySize: 12.0, titleSize: 17, shadow: true,
    });
  });
  band(s, "Báo cáo đi từ bài toán thực tế đến minh chứng sản phẩm và khả năng triển khai.", 6.0, C.gold);
  speaker(s, [
    "Giới thiệu bố cục gồm bốn phần để người nghe nắm mạch trình bày.",
    "Không đọc hết nội dung từng ô; chỉ nói mỗi phần sẽ trả lời một câu hỏi: vì sao cần, hệ thống chạy thế nào, đã có gì, triển khai ra sao.",
    "Chuyển sang phần bài toán bằng ý: trước khi nói về AI, cần làm rõ điểm nghẽn trong khai thác tài liệu nội bộ.",
  ]);
}

// 3 Pain
{
  const s = base("Bài toán thực tế: tri thức có sẵn nhưng khó khai thác", "Bài toán");
  const pain = [
    ["Tài liệu phân tán", "Nhiều file, nhiều định dạng, nhiều nơi lưu.", C.red],
    ["Ctrl+F yếu", "Cần đúng keyword, khó hỏi tự nhiên.", C.gold],
    ["Tự tổng hợp", "Người dùng tự đọc nhiều đoạn và tự ghép ý.", C.blue],
    ["Khó kiểm chứng", "Câu trả lời miệng khó truy ngược nguồn.", C.violet],
  ];
  pain.forEach((p, i) => {
    const x = 0.78 + i * 3.12;
    node(s, x, 1.55, 2.45, 1.35, p[0], p[1], p[2], i % 2 ? "FFF7D6" : "FFF1F0");
    if (i < pain.length - 1) arrow(s, x + 2.47, 2.18, 0.46, C.muted);
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 0.95, y: 3.62, w: 11.4, h: 1.55, rectRadius: 0.08, fill: { color: "F8FAFC" }, line: { color: C.line } });
  s.addText("Điểm nghẽn thực tế", { x: 1.25, y: 3.9, w: 2.2, h: 0.2, fontFace: "Cambria", fontSize: 14, bold: true, color: C.navy, margin: 0 });
  s.addText("Tri thức đã có trong tài liệu, nhưng đường đi từ câu hỏi đến căn cứ còn dài, phụ thuộc kinh nghiệm người tra cứu.", {
    x: 3.4, y: 3.89, w: 8.35, h: 0.22, fontFace: "Calibri", fontSize: 11.2, color: C.ink, margin: 0, fit: "shrink",
  });
  stat(s, 1.05, 5.55, 2.35, "15-30 phút", "tra cứu thủ công/lần", C.red, "theo báo cáo");
  stat(s, 4.05, 5.55, 2.35, "0 Internet", "yêu cầu vận hành", C.teal, "LAN/offline");
  stat(s, 7.05, 5.55, 2.35, "0 GPU", "điều kiện bắt buộc", C.gold, "CPU phổ thông");
  stat(s, 10.05, 5.55, 2.35, "Có nguồn", "điều kiện tin cậy", C.blue, "citation");
  speaker(s, [
    "Nêu vấn đề bằng ngôn ngữ công việc: tài liệu đã có nhưng việc tìm đúng căn cứ còn mất thời gian.",
    "Giải thích bốn điểm nghẽn: phân tán, phụ thuộc từ khóa, phải tự tổng hợp, khó truy nguồn.",
    "Nhấn mạnh ba ràng buộc triển khai: không Internet, không bắt buộc GPU và câu trả lời phải có nguồn kiểm chứng.",
  ]);
}

// 4 Before after
{
  const s = base("Trước và sau khi áp dụng hệ thống", "Tác động");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.72, y: 1.48, w: 5.85, h: 4.52, rectRadius: 0.08, fill: { color: "FFF1F0" }, line: { color: "F3B0A7" } });
  s.addShape(pptx.ShapeType.roundRect, { x: 6.76, y: 1.48, w: 5.85, h: 4.52, rectRadius: 0.08, fill: { color: "E6FFFA" }, line: { color: C.teal } });
  s.addText("TRƯỚC: tra cứu thủ công", { x: 1.05, y: 1.82, w: 5.15, h: 0.28, fontFace: "Cambria", fontSize: 17, bold: true, color: C.red, align: "center", margin: 0 });
  s.addText("SAU: hỏi đáp có căn cứ", { x: 7.1, y: 1.82, w: 5.15, h: 0.28, fontFace: "Cambria", fontSize: 17, bold: true, color: C.tealDark, align: "center", margin: 0 });
  ["Mở nhiều file", "Ctrl+F keyword", "Tự đọc/tổng hợp", "Khó chứng minh nguồn"].forEach((t, i) => {
    pill(s, 1.32, 2.55 + i * 0.55, 3.85, t, C.red);
    if (i < 3) s.addShape(pptx.ShapeType.line, { x: 3.22, y: 2.96 + i * 0.55, w: 0, h: 0.18, line: { color: C.red, width: 1, endArrowType: "triangle" } });
  });
  ["Hỏi tiếng Việt", "Hybrid search + rerank", "LLM local tổng hợp", "Citation/source card"].forEach((t, i) => {
    pill(s, 7.38, 2.55 + i * 0.55, 3.85, t, C.teal);
    if (i < 3) s.addShape(pptx.ShapeType.line, { x: 9.28, y: 2.96 + i * 0.55, w: 0, h: 0.18, line: { color: C.teal, width: 1, endArrowType: "triangle" } });
  });
  s.addShape(pptx.ShapeType.ellipse, { x: 6.1, y: 3.38, w: 0.62, h: 0.62, fill: { color: C.gold }, line: { color: C.gold } });
  s.addText("AI", { x: 6.1, y: 3.58, w: 0.62, h: 0.1, fontFace: "Calibri", fontSize: 10, bold: true, color: C.navy, align: "center", margin: 0 });
  arrow(s, 6.05, 4.18, 0.72, C.gold);
  band(s, "Giá trị cốt lõi: rút ngắn đường đi từ câu hỏi đến căn cứ, không thay thế trách nhiệm kiểm tra nguồn.", 6.16);
  speaker(s, [
    "So sánh trực tiếp cách làm hiện tại với cách làm sau khi có hệ thống.",
    "Làm rõ hệ thống không thay thế trách nhiệm kiểm tra văn bản; hệ thống rút ngắn thời gian tìm và tổng hợp căn cứ.",
    "Chuyển tiếp: để phù hợp môi trường Học viện, sản phẩm phải được định vị khác cloud chatbot thông thường.",
  ]);
}

// 5 Positioning
{
  const s = base("Định vị sản phẩm trong môi trường nội bộ bảo mật", "Positioning");
  s.addShape(pptx.ShapeType.roundRect, { x: 1.05, y: 1.45, w: 10.95, h: 4.15, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line } });
  s.addShape(pptx.ShapeType.line, { x: 2.0, y: 5.05, w: 8.85, h: 0, line: { color: C.muted, width: 1.1, endArrowType: "triangle" } });
  s.addShape(pptx.ShapeType.line, { x: 2.0, y: 2.0, w: 0, h: 3.05, line: { color: C.muted, width: 1.1 } });
  s.addShape(pptx.ShapeType.line, { x: 6.42, y: 2.0, w: 0, h: 3.05, line: { color: "D5E1E8", width: 0.8, dash: "dash" } });
  s.addShape(pptx.ShapeType.line, { x: 2.0, y: 3.52, w: 8.85, h: 0, line: { color: "D5E1E8", width: 0.8, dash: "dash" } });
  s.addText("Phù hợp môi trường bảo mật", { x: 4.45, y: 5.25, w: 4.0, h: 0.18, fontFace: "Calibri", fontSize: 10.2, bold: true, color: C.muted, align: "center", margin: 0 });
  s.addText("Hiểu ngữ nghĩa", { x: 1.05, y: 1.55, w: 1.7, h: 0.16, fontFace: "Calibri", fontSize: 9.4, bold: true, color: C.muted, margin: 0 });
  s.addText("Thấp", { x: 2.0, y: 5.25, w: 0.8, h: 0.14, fontFace: "Calibri", fontSize: 8.4, color: C.muted, margin: 0 });
  s.addText("Cao", { x: 10.2, y: 5.25, w: 0.8, h: 0.14, fontFace: "Calibri", fontSize: 8.4, color: C.muted, margin: 0 });
  card(s, 2.35, 4.02, 2.05, 0.82, "Ctrl+F", "Bảo mật nhưng không hiểu nghĩa", { bodySize: 7.5, titleSize: 11.2, line: C.gold });
  card(s, 3.1, 2.22, 2.25, 0.82, "Cloud AI", "Mạnh nhưng dữ liệu ra ngoài", { bodySize: 7.7, titleSize: 11.2, line: C.red });
  card(s, 7.15, 2.4, 2.35, 0.82, "RAG GPU", "Tốt nhưng chi phí cao", { bodySize: 7.7, titleSize: 11.2, line: C.blue });
  s.addShape(pptx.ShapeType.roundRect, { x: 8.05, y: 1.68, w: 2.85, h: 1.18, rectRadius: 0.08, fill: { color: "E6FFFA" }, line: { color: C.teal, width: 2.0 }, shadow: { type: "outer", color: "000000", opacity: 0.16, blur: 1.2, angle: 45, distance: 1.2 } });
  s.addText("HVHQ RAG", { x: 8.32, y: 1.94, w: 2.25, h: 0.22, fontFace: "Cambria", fontSize: 16, bold: true, color: C.tealDark, align: "center", margin: 0 });
  s.addText("Offline + CPU + tiếng Việt + citation", { x: 8.25, y: 2.34, w: 2.4, h: 0.16, fontFace: "Calibri", fontSize: 8.8, color: C.ink, align: "center", margin: 0, fit: "shrink" });
  band(s, "Định vị rõ: không theo đuổi model lớn nhất; ưu tiên phù hợp với yêu cầu nội bộ.", 6.05, C.gold);
  speaker(s, [
    "Trình bày slide như bản đồ định vị, không nói sản phẩm mạnh hơn mọi hệ thống AI khác.",
    "Điểm cần nhấn là sự phù hợp: offline, CPU, tiếng Việt, citation và kiểm soát dữ liệu.",
    "Nếu được hỏi về cloud AI hoặc GPU, trả lời rằng các giải pháp đó mạnh nhưng không tối ưu cho ràng buộc bảo mật và chi phí của bài toán này.",
  ]);
}

// 6 Solution snapshot
{
  const s = base("Giải pháp HVHQ RAG trong một hình", "Solution");
  imageFit(s, img.homeDark, 0.68, 1.32, 6.35, 3.58, { frame: true, shadow: true });
  card(s, 7.35, 1.42, 2.4, 1.25, "Người dùng", "Hỏi bằng tiếng Việt qua trình duyệt trong LAN.", { badge: "1", badgeColor: C.teal });
  card(s, 10.05, 1.42, 2.4, 1.25, "Knowledge Base", "Tài liệu nội bộ đã index bằng FAISS + BM25.", { badge: "2", badgeColor: C.gold });
  card(s, 7.35, 3.05, 2.4, 1.25, "LLM local", "Sinh câu trả lời, streaming SSE, ưu tiên tiếng Việt.", { badge: "3", badgeColor: C.blue });
  card(s, 10.05, 3.05, 2.4, 1.25, "Citation", "Nguồn file/điều/khoản giúp kiểm chứng.", { badge: "4", badgeColor: C.green });
  band(s, "Một workflow đơn giản với người dùng; phía sau là pipeline RAG có thể truy vết.", 5.58);
  source(s, "README.md; static/index.html; báo cáo thuyết minh");
  speaker(s, [
    "Dùng slide này để giới thiệu sản phẩm ở mức một hình: người dùng hỏi, hệ thống tìm trong KB, LLM local tổng hợp và trả nguồn.",
    "Chỉ vào screenshot để chứng minh đây là giao diện thật, không chỉ là sơ đồ ý tưởng.",
    "Giữ lời giải thích ngắn vì các slide sau sẽ đi sâu workflow, demo và kiến trúc.",
  ]);
}

// Users and application context
{
  const s = base("Đối tượng sử dụng và phạm vi áp dụng", "Ứng dụng");
  const personas = [
    ["Cán bộ quản lý", "Tra cứu quy định, quy trình, chức danh, văn bản nội bộ.", C.teal],
    ["Giảng viên", "Tìm nhanh căn cứ trong giáo trình, quy chế, tài liệu đào tạo.", C.blue],
    ["Học viên", "Hỏi đáp thông tin học tập, quy định, hướng dẫn trong KB được cấp quyền.", C.gold],
    ["Đơn vị chuyên môn", "Tự xây dựng Knowledge Base theo nghiệp vụ, không viết lại core.", C.green],
  ];
  personas.forEach((p, i) => {
    card(s, 0.85 + (i % 2) * 6.0, 1.48 + Math.floor(i / 2) * 1.88, 5.45, 1.24, p[0], p[1], {
      badge: String(i + 1), badgeColor: p[2], bodySize: 12.0, titleSize: 16.2, shadow: true,
    });
  });
  stat(s, 1.05, 5.3, 2.65, "2 KB", "chucdanh, daotao", C.teal, "hiện có");
  stat(s, 4.35, 5.3, 2.65, "LAN", "truy cập nội bộ", C.blue, "offline");
  stat(s, 7.65, 5.3, 2.65, "Multi-KB", "mở rộng theo đơn vị", C.gold, "không đổi core");
  source(s, "README.md; data/; báo cáo thuyết minh");
  speaker(s, [
    "Nêu rõ hệ thống phục vụ nhiều nhóm người dùng, nhưng mỗi nhóm đều có nhu cầu chung là tìm căn cứ nhanh và kiểm chứng được.",
    "Giải thích 2 KB hiện có là minh chứng bước đầu, không phải giới hạn cuối cùng của sản phẩm.",
    "Nhấn mạnh khả năng mở rộng theo đơn vị chuyên môn thông qua Knowledge Base riêng.",
  ]);
}

// Value proposition
{
  const s = base("Ba giá trị cốt lõi của hệ thống", "Giá trị mang lại");
  card(s, 0.88, 1.55, 3.55, 2.18, "Nhanh hơn", "Rút ngắn thao tác tra cứu từ mở nhiều file sang một câu hỏi tiếng Việt.", {
    badge: "1", badgeColor: C.teal, fill: "E6FFFA", bodySize: 12.2, titleSize: 18, shadow: true,
  });
  card(s, 4.88, 1.55, 3.55, 2.18, "Tin cậy hơn", "Câu trả lời có citation/source card để kiểm chứng lại tài liệu gốc.", {
    badge: "2", badgeColor: C.blue, fill: "EAF2FF", bodySize: 12.2, titleSize: 18, shadow: true,
  });
  card(s, 8.88, 1.55, 3.55, 2.18, "An toàn hơn", "Dữ liệu, index, model và inference nằm trong máy chủ nội bộ/LAN.", {
    badge: "3", badgeColor: C.gold, fill: "FFF7D6", bodySize: 12.2, titleSize: 18, shadow: true,
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 1.1, y: 4.55, w: 11.1, h: 1.05, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Giá trị không chỉ nằm ở AI tạo câu trả lời, mà ở toàn bộ chuỗi: tìm đúng tài liệu -> tổng hợp -> truy vết nguồn.", {
    x: 1.45, y: 4.93, w: 10.4, h: 0.18, fontFace: "Calibri", fontSize: 13.2, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
  speaker(s, [
    "Dùng ba giá trị này làm trục xuyên suốt của bài trình bày.",
    "Nhanh hơn là giảm thao tác tra cứu; tin cậy hơn là có nguồn; an toàn hơn là dữ liệu và model nằm nội bộ.",
    "Câu cuối trên nền navy giúp chuyển từ giá trị người dùng sang kiến trúc hệ thống.",
  ]);
}

// Scope and rollout model
{
  const s = base("Mô hình áp dụng: mỗi đơn vị là một Knowledge Base", "Phạm vi");
  const flow = [
    ["Đơn vị", "chọn tài liệu nghiệp vụ"],
    ["Chuẩn hóa", "PDF/DOCX/TXT + metadata"],
    ["Build index", "FAISS + BM25"],
    ["Sử dụng", "hỏi đáp + citation"],
  ];
  flow.forEach((f, i) => {
    const x = 0.9 + i * 3.05;
    node(s, x, 1.75, 2.42, 1.28, f[0], f[1], [C.teal, C.gold, C.blue, C.green][i], i % 2 ? "FFF7D6" : "EAF4F4");
    if (i < flow.length - 1) arrow(s, x + 2.45, 2.35, 0.45, C.muted);
  });
  stat(s, 1.15, 4.45, 2.45, "Không train lại", "khi đổi tài liệu", C.teal, "rebuild index");
  stat(s, 4.15, 4.45, 2.45, "Nhiều KB", "tách theo nghiệp vụ", C.blue, "multi-tenant logic");
  stat(s, 7.15, 4.45, 2.45, "Một core", "dùng chung hệ thống", C.gold, "dễ bảo trì");
  stat(s, 10.15, 4.45, 2.45, "Có nguồn", "kiểm chứng từng câu", C.green, "citation");
  band(s, "Mô hình nhân rộng phù hợp: mở thêm Knowledge Base, không nhân bản phần mềm.", 6.05);
  speaker(s, [
    "Giải thích cơ chế nhân rộng: mỗi đơn vị chuẩn hóa tài liệu và build index riêng, trong khi core phần mềm giữ nguyên.",
    "Nhấn mạnh ưu điểm vận hành: đổi tài liệu thì rebuild KB, không cần huấn luyện lại LLM.",
    "Liên hệ với thực tế Học viện: nhiều phòng ban có tài liệu nghiệp vụ khác nhau nhưng có thể dùng chung nền tảng.",
  ]);
}

// User workflow
{
  const s = base("Quy trình người dùng: đơn giản ở giao diện, có kiểm chứng ở đầu ra", "Luồng người dùng");
  const steps = [
    ["1", "Chọn KB", "chucdanh / daotao"],
    ["2", "Nhập câu hỏi", "tiếng Việt tự nhiên"],
    ["3", "Nhận trả lời", "streaming theo thời gian thực"],
    ["4", "Kiểm chứng", "citation + source cards"],
    ["5", "Theo dõi", "debug/monitoring khi cần"],
  ];
  steps.forEach((st, i) => {
    const x = 0.7 + i * 2.5;
    step(s, x, 1.7, 2.0, 1.42, st[0], st[1], st[2], [C.teal, C.blue, C.gold, C.green, C.violet][i]);
    if (i < steps.length - 1) arrow(s, x + 2.03, 2.4, 0.42, C.muted);
  });
  imageFit(s, img.homeDark, 1.0, 4.0, 5.7, 1.75, { frame: true, shadow: true });
  imageFit(s, img.chatDemo, 7.05, 4.0, 5.25, 1.75, { frame: true, shadow: true });
  source(s, "static/index.html; hình demo trong báo cáo thuyết minh");
  speaker(s, [
    "Mô tả trải nghiệm từ góc nhìn người dùng cuối: chọn KB, nhập câu hỏi, nhận câu trả lời, kiểm chứng nguồn.",
    "Nhấn mạnh phần đơn giản nằm ở giao diện; phần kỹ thuật phức tạp được ẩn phía sau pipeline.",
    "Dẫn sang demo: bây giờ sẽ minh họa quy trình đó bằng một câu hỏi cụ thể.",
  ]);
}

// 7 Demo storyboard
{
  const s = base("Kịch bản minh họa hệ thống trong 6 bước", "Demo");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.82, y: 1.28, w: 11.68, h: 0.68, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Tình huống demo mẫu: \"Khi nào được miễn điều kiện ngoại ngữ? Trích nguồn giúp tôi.\"", {
    x: 1.15, y: 1.51, w: 11.0, h: 0.16,
    fontFace: "Cambria", fontSize: 13.4, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
  const items = [
    ["Chọn KB", "chucdanh hoặc daotao"],
    ["Chọn model", "LLM và embedding local"],
    ["Nhập câu hỏi", "\"khi nào được miễn điều kiện ngoại ngữ?\""],
    ["Truy xuất", "router, cache, hybrid search, rerank"],
    ["Sinh trả lời", "streaming SSE từng token"],
    ["Kiểm chứng", "citation + source cards + debug trace"],
  ];
  items.forEach((it, i) => {
    const row = i < 3 ? 0 : 1;
    const col = i % 3;
    step(s, 0.78 + col * 4.08, 2.25 + row * 1.78, 3.55, 1.12, String(i + 1), it[0], it[1], [C.teal, C.gold, C.blue, C.violet, C.green, C.red][i]);
  });
  band(s, "Minh chứng demo: hệ thống chạy thật và mỗi câu trả lời đều có đường kiểm chứng.", 6.0, C.gold);
  speaker(s, [
    "Đọc câu hỏi mẫu để người nghe hiểu tình huống nghiệp vụ cụ thể.",
    "Đi lần lượt sáu bước, nhưng không giải thích quá sâu ở đây; mục tiêu là cho thấy hệ thống có quy trình hoàn chỉnh.",
    "Nhấn mạnh bước cuối: source cards và debug trace là bằng chứng để kiểm chứng câu trả lời.",
  ]);
}

// 8 Demo callouts
{
  const s = base("Minh chứng giao diện: câu hỏi, câu trả lời, nguồn", "Demo");
  imageFit(s, img.chatDemo, 0.62, 1.32, 7.35, 4.78, { frame: true, shadow: true });
  [["1", 4.55, 2.55, "Câu hỏi tự nhiên"], ["2", 2.75, 3.23, "Câu trả lời có căn cứ"], ["3", 4.95, 5.35, "Nguồn để kiểm chứng"]].forEach(([n, x, y, txt], i) => {
    const color = [C.blue, C.teal, C.green][i];
    s.addShape(pptx.ShapeType.ellipse, { x, y, w: 0.42, h: 0.42, fill: { color }, line: { color } });
    s.addText(n, { x, y: y + 0.08, w: 0.42, h: 0.12, fontFace: "Calibri", fontSize: 9, bold: true, color: C.white, align: "center", margin: 0 });
    arrow(s, x + 0.45, y + 0.21, 0.55, color);
  });
  card(s, 8.45, 1.36, 3.82, 0.96, "Câu hỏi tự nhiên", "Không cần nhớ đúng keyword; người dùng hỏi như đang hỏi cán bộ nghiệp vụ.", { badge: "1", badgeColor: C.blue, bodySize: 9.2 });
  card(s, 8.45, 2.55, 3.82, 0.96, "Câu trả lời có căn cứ", "LLM local chỉ viết sau khi RAG đã đưa context từ tài liệu nội bộ.", { badge: "2", badgeColor: C.teal, bodySize: 9.2 });
  s.addShape(pptx.ShapeType.roundRect, { x: 8.45, y: 3.78, w: 3.82, h: 1.65, rectRadius: 0.08, fill: { color: "ECFDF3" }, line: { color: C.green, width: 1.3 }, shadow: { type: "outer", color: "000000", opacity: 0.1, blur: 1, angle: 45, distance: 1 } });
  s.addText("Trọng tâm kiểm chứng", { x: 8.75, y: 4.05, w: 3.2, h: 0.2, fontFace: "Cambria", fontSize: 13.2, bold: true, color: C.green, align: "center", margin: 0, fit: "shrink" });
  s.addText("Nguồn: văn bản gốc\nĐiều/Khoản liên quan\nCho phép kiểm chứng lại ngay", {
    x: 8.85, y: 4.43, w: 3.0, h: 0.54, fontFace: "Calibri", fontSize: 10.2, color: C.ink, align: "center", margin: 0, fit: "shrink",
  });
  miniBadge(s, 9.75, 5.12, "MINH CHỨNG CHÍNH", C.green);
  source(s, "Hình 4 trong báo cáo thuyết minh; KB chucdanh");
  speaker(s, [
    "Không cần đọc toàn bộ nội dung trong ảnh; chỉ chỉ vào ba vùng: câu hỏi, câu trả lời và nguồn.",
    "Nêu rõ người dùng không cần nhớ đúng từ khóa như Ctrl+F, có thể hỏi bằng tiếng Việt tự nhiên.",
    "Kết luận slide bằng ý: nguồn kiểm chứng là yếu tố phân biệt sản phẩm với chatbot trả lời chung chung.",
  ]);
}

// 9 Evidence chain
{
  const s = base("Chuỗi bằng chứng: hệ thống AI có thể truy vết", "Truy vết");
  const chain = [
    ["Question", "câu hỏi người dùng"],
    ["Hybrid search", "FAISS + BM25"],
    ["Rerank", "chọn passage tốt"],
    ["Prompt", "ngữ cảnh đưa vào LLM"],
    ["Answer", "câu trả lời streaming"],
    ["Citation", "nguồn kiểm chứng"],
  ];
  chain.forEach((c, i) => {
    const x = 0.62 + i * 2.08;
    node(s, x, 1.62, 1.72, 1.12, c[0], c[1], [C.teal, C.gold, C.blue, C.violet, C.green, C.red][i], i % 2 ? "FFF7D6" : "EAF4F4");
    if (i < chain.length - 1) arrow(s, x + 1.75, 2.15, 0.28, C.muted);
  });
  imageFit(s, img.debug, 0.78, 3.28, 5.85, 2.55, { frame: true, shadow: true });
  card(s, 6.95, 3.28, 2.55, 2.55, "Debug trace", "Ghi timestamp và duration từng bước: request_start, query_preprocessing, hybrid_search, rerank, llm_generation.", { badge: "D", badgeColor: C.teal, bodySize: 10.0 });
  card(s, 9.82, 3.28, 2.42, 2.55, "Audit trail", "Có dữ liệu để kiểm tra, replay, so sánh trước/sau tối ưu; AI không còn là hộp đen.", { badge: "A", badgeColor: C.gold, bodySize: 10.0 });
  source(s, "routes/debug.py; báo cáo thuyết minh");
  speaker(s, [
    "Giải thích rằng hệ thống không chỉ tạo câu trả lời, mà ghi lại các bước chính của pipeline.",
    "Debug trace giúp kiểm tra câu hỏi đã đi qua bước nào, bước nào chậm và passage nào được chọn.",
    "Điểm cần nhấn: khả năng truy vết làm tăng độ tin cậy và hỗ trợ tối ưu sau triển khai.",
  ]);
}

// 10 Simple architecture
{
  const s = base("Kiến trúc hệ thống theo 5 lớp", "Kiến trúc");
  const layers = [
    ["Người dùng trong LAN", "Trình duyệt truy cập Web UI", C.teal],
    ["Web UI", "chat, KB selector, streaming, source cards", C.blue],
    ["FastAPI", "/ask, /ask/stream, /kbs, /models, /debug", C.gold],
    ["RAG Engine", "cache, router, hybrid search, rerank, validator", C.violet],
    ["Models + Index local", "LLM GGUF, embedding, reranker, FAISS/BM25", C.green],
  ];
  layers.forEach((l, i) => {
    const y = 1.35 + i * 0.74;
    s.addShape(pptx.ShapeType.roundRect, { x: 1.05, y, w: 7.7, h: 0.52, rectRadius: 0.06, fill: { color: i % 2 ? C.white : "EAF4F4" }, line: { color: l[2], width: 1.0 } });
    s.addText(l[0], { x: 1.32, y: y + 0.15, w: 2.35, h: 0.12, fontFace: "Cambria", fontSize: 10.6, bold: true, color: l[2], margin: 0, fit: "shrink" });
    s.addText(l[1], { x: 3.78, y: y + 0.15, w: 4.45, h: 0.12, fontFace: "Calibri", fontSize: 9.2, color: C.ink, margin: 0, fit: "shrink" });
    if (i < layers.length - 1) s.addShape(pptx.ShapeType.line, { x: 4.9, y: y + 0.53, w: 0, h: 0.2, line: { color: C.muted, width: 0.8, endArrowType: "triangle" } });
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 9.25, y: 1.45, w: 2.95, h: 3.62, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Tóm tắt kiến trúc", { x: 9.55, y: 1.78, w: 2.35, h: 0.22, fontFace: "Cambria", fontSize: 15, bold: true, color: C.gold, align: "center", margin: 0 });
  ["UI đơn giản", "Pipeline có truy vết", "Tài sản nằm local", "Có API để mở rộng"].forEach((t, i) => pill(s, 9.72, 2.38 + i * 0.52, 2.0, t, [C.teal, C.blue, C.gold, C.green][i]));
  stat(s, 1.25, 5.55, 2.25, "88", "route endpoints", C.teal, "routes/");
  stat(s, 4.25, 5.55, 2.25, "497", "test functions", C.blue, "33 test files");
  stat(s, 7.25, 5.55, 2.25, "2 KB", "chucdanh, daotao", C.gold, "data/index");
  stat(s, 10.25, 5.55, 2.25, "Docker", "sẵn sàng đóng gói", C.green, "docker-compose");
  source(s, "README.md; routes/; tests/; data/; index/");
  speaker(s, [
    "Trình bày theo thứ tự từ người dùng đến dữ liệu local để dễ theo dõi.",
    "Nhấn mạnh tách lớp rõ: UI, API, RAG Engine, model/index local.",
    "Các số liệu phía dưới là bằng chứng codebase hiện có: routes, tests, KB và Docker.",
  ]);
}

// 11 RAG in plain language
{
  const s = base("RAG giải thích bằng ngôn ngữ dễ hiểu", "Cách hoạt động");
  const y = 1.65;
  card(s, 0.82, y, 2.7, 2.25, "1. Tìm", "Hệ thống đọc câu hỏi và tìm các đoạn tài liệu có liên quan trong KB nội bộ.", { badge: "1", badgeColor: C.teal, fill: "E6FFFA", shadow: true });
  card(s, 3.86, y, 2.7, 2.25, "2. Chọn", "Reranker chọn đoạn tốt nhất, loại đoạn nhiễu, giữ nguồn rõ ràng.", { badge: "2", badgeColor: C.gold, fill: "FFF7D6", shadow: true });
  card(s, 6.9, y, 2.7, 2.25, "3. Viết", "LLM local tổng hợp câu trả lời tiếng Việt từ đoạn đã chọn.", { badge: "3", badgeColor: C.blue, fill: "EAF2FF", shadow: true });
  card(s, 9.94, y, 2.45, 2.25, "4. Kiểm chứng", "Trả citation/source để người dùng đối chiếu văn bản gốc.", { badge: "4", badgeColor: C.green, fill: "ECFDF3", shadow: true });
  band(s, "Khác LLM thuần: hệ thống không dựa vào trí nhớ của model; nó tìm tài liệu trước rồi mới trả lời.", 4.75);
  speaker(s, [
    "Dùng slide này để giải thích cho người không chuyên: tìm, chọn, viết, kiểm chứng.",
    "Nói rõ RAG khác LLM thuần ở chỗ hệ thống tìm tài liệu trước, rồi mới đưa context cho model.",
    "Nếu thời gian ngắn, chỉ cần nhấn bước 4 vì đó là yếu tố tin cậy của sản phẩm.",
  ]);
}

// RAG pipeline
{
  const s = base("Pipeline hỏi đáp RAG: từ câu hỏi đến câu trả lời có nguồn", "Quy trình");
  const steps = [
    ["Question", "câu hỏi tiếng Việt", C.teal],
    ["Router", "nhận diện intent", C.violet],
    ["Retrieve", "FAISS + BM25", C.blue],
    ["Rerank", "BGE chọn passage", C.gold],
    ["Generate", "LLM local", C.green],
    ["Cite", "source cards", C.red],
  ];
  steps.forEach((st, i) => {
    const x = 0.58 + i * 2.1;
    node(s, x, 1.65, 1.72, 1.18, st[0], st[1], st[2], i % 2 ? "FFF7D6" : "EAF4F4");
    if (i < steps.length - 1) arrow(s, x + 1.75, 2.2, 0.28, C.muted);
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 1.0, y: 3.55, w: 11.25, h: 1.25, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Điểm khác biệt với chatbot thông thường", { x: 1.35, y: 3.88, w: 10.55, h: 0.22, fontFace: "Cambria", fontSize: 17, bold: true, color: C.gold, align: "center", margin: 0 });
  s.addText("Câu trả lời không chỉ do model sinh ra; nó được tạo trên context truy xuất từ tài liệu nội bộ và đi kèm nguồn kiểm chứng.", {
    x: 1.55, y: 4.28, w: 10.15, h: 0.18, fontFace: "Calibri", fontSize: 12.2, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
  stat(s, 1.15, 5.45, 2.55, "SSE", "streaming answer", C.blue, "/ask/stream");
  stat(s, 4.25, 5.45, 2.55, "Citation", "kiểm chứng nguồn", C.green, "source cards");
  stat(s, 7.35, 5.45, 2.55, "Debug", "truy vết pipeline", C.gold, "trace JSON");
  source(s, "routes/ask.py; routes/ask_streaming_handler.py; core/pipeline_executor.py");
  speaker(s, [
    "Đi từ trái sang phải: câu hỏi được phân tuyến, truy xuất, rerank, sinh câu trả lời và gắn nguồn.",
    "Giải thích SSE là streaming answer, giúp người dùng thấy phản hồi theo thời gian thực.",
    "Citation và Debug là hai lớp kiểm chứng: một lớp cho người dùng, một lớp cho kỹ thuật vận hành.",
  ]);
}

// KB pipeline
{
  const s = base("Pipeline dữ liệu: từ tài liệu thô đến Knowledge Base truy vấn", "Pipeline dữ liệu");
  imageFit(s, img.kbBuild, 0.82, 1.38, 6.1, 2.65, { frame: true, shadow: true });
  const steps = [
    ["Input", "PDF/DOCX/TXT"],
    ["Parse", "tách nội dung"],
    ["Chunk", "giữ Điều/Khoản/Điểm"],
    ["Embed", "vector tiếng Việt"],
    ["Index", "FAISS + BM25 + metadata"],
  ];
  steps.forEach((st, i) => {
    const y = 1.35 + i * 0.72;
    s.addShape(pptx.ShapeType.roundRect, { x: 7.4, y, w: 4.8, h: 0.5, rectRadius: 0.05, fill: { color: i % 2 ? C.white : "EAF4F4" }, line: { color: [C.teal, C.blue, C.gold, C.violet, C.green][i] } });
    s.addText(st[0], { x: 7.65, y: y + 0.16, w: 1.1, h: 0.1, fontFace: "Cambria", fontSize: 10.5, bold: true, color: [C.teal, C.blue, C.gold, C.violet, C.green][i], margin: 0 });
    s.addText(st[1], { x: 8.95, y: y + 0.15, w: 2.85, h: 0.1, fontFace: "Calibri", fontSize: 9.5, color: C.ink, margin: 0, fit: "shrink" });
  });
  card(s, 1.0, 4.82, 3.25, 1.22, "Legal chunking", "Giữ cấu trúc Điều/Khoản/Điểm để citation rõ và dễ đối chiếu.", {
    badge: "A", badgeColor: C.teal, fill: "E6FFFA", titleSize: 14.2, bodySize: 9.4, shadow: true,
  });
  card(s, 4.65, 4.82, 3.25, 1.22, "Metadata", "Gắn nguồn file, page, section cho từng chunk trong quá trình indexing.", {
    badge: "B", badgeColor: C.blue, fill: "EAF2FF", titleSize: 14.2, bodySize: 9.4, shadow: true,
  });
  card(s, 8.3, 4.82, 3.25, 1.22, "Rebuild KB", "Cập nhật khi tài liệu đổi mà không cần re-train LLM.", {
    badge: "C", badgeColor: C.gold, fill: "FFF7D6", titleSize: 14.2, bodySize: 9.4, shadow: true,
  });
  source(s, "data/; index/; scripts/build_index.py; báo cáo thuyết minh");
  speaker(s, [
    "Giải thích Knowledge Base không phải thư mục file thô; tài liệu phải được parse, chunk, embed và index.",
    "Nhấn mạnh legal chunking giữ cấu trúc Điều/Khoản/Điểm để nguồn trích dẫn rõ hơn.",
    "Khi tài liệu thay đổi, quy trình phù hợp là rebuild KB, không huấn luyện lại LLM.",
  ]);
}

// 12 Innovation
{
  const s = base("Điểm sáng tạo nằm ở tích hợp đúng bài toán", "Sáng tạo");
  const items = [
    ["RAG offline tiếng Việt", "LLM + embedding + reranker đều chạy local."],
    ["Legal chunking", "Giữ Điều/Khoản/Điểm để citation rõ."],
    ["Hybrid Search", "FAISS hiểu nghĩa, BM25 bắt keyword/số điều."],
    ["Semantic Router", "5 pipeline theo intent, không one-size-fits-all."],
    ["Response Validator", "Kiểm tra citation, format, hallucination risk."],
    ["Debug trace", "Theo dõi pipeline để kiểm chứng và tối ưu."],
  ];
  items.forEach((it, i) => {
    const y = 1.35 + i * 0.68;
    s.addShape(pptx.ShapeType.roundRect, { x: 0.9, y, w: 5.55, h: 0.46, rectRadius: 0.05, fill: { color: i % 2 ? C.white : "EAF4F4" }, line: { color: [C.teal, C.gold, C.blue, C.violet, C.green, C.red][i] } });
    s.addText(String(i + 1), { x: 1.08, y: y + 0.15, w: 0.3, h: 0.1, fontFace: "Calibri", fontSize: 8, bold: true, color: [C.teal, C.gold, C.blue, C.violet, C.green, C.red][i], align: "center", margin: 0 });
    s.addText(it[0], { x: 1.55, y: y + 0.13, w: 2.25, h: 0.12, fontFace: "Cambria", fontSize: 10.2, bold: true, color: C.navy, margin: 0, fit: "shrink" });
    s.addText(it[1], { x: 3.95, y: y + 0.13, w: 2.15, h: 0.12, fontFace: "Calibri", fontSize: 8.6, color: C.ink, margin: 0, fit: "shrink" });
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 7.05, y: 1.45, w: 4.9, h: 3.9, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Chuỗi năng lực tích hợp", { x: 7.35, y: 1.82, w: 4.3, h: 0.26, fontFace: "Cambria", fontSize: 19, bold: true, color: C.gold, align: "center", margin: 0 });
  s.addText("Không dừng ở một thuật toán riêng lẻ.\nHệ thống hóa toàn bộ chuỗi hỏi đáp nội bộ:\n\nDữ liệu -> Truy xuất -> Kiểm chứng -> Vận hành", {
    x: 7.65, y: 2.42, w: 3.7, h: 1.55, fontFace: "Calibri", fontSize: 12.2, color: C.white, align: "center", margin: 0.02, fit: "shrink",
  });
  miniBadge(s, 8.9, 4.52, "ĐÚNG BÀI TOÁN", C.teal);
  band(s, "Sáng tạo không phải ở thuật ngữ mới, mà ở việc đóng gói thành sản phẩm chạy được trong môi trường thật.", 5.86, C.gold);
  speaker(s, [
    "Trình bày sáng tạo theo hướng tích hợp đúng bài toán, không tuyên bố phát minh lại toàn bộ RAG.",
    "Nêu rõ các thành phần kỹ thuật chỉ có giá trị khi kết hợp thành chuỗi có thể vận hành: dữ liệu, truy xuất, kiểm chứng, vận hành.",
    "Kết thúc bằng thông điệp: sản phẩm đã đóng gói thành hệ thống chạy được trong điều kiện nội bộ.",
  ]);
}

// 13 Security
{
  const s = base("An toàn thông tin: lợi thế cạnh tranh lớn nhất", "Bảo mật");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.8, y: 1.35, w: 7.25, h: 4.45, rectRadius: 0.08, fill: { color: "E6FFFA" }, line: { color: C.teal, width: 1.4 } });
  s.addText("LAN nội bộ", { x: 1.15, y: 1.68, w: 6.55, h: 0.28, fontFace: "Cambria", fontSize: 18, bold: true, color: C.tealDark, align: "center", margin: 0 });
  s.addShape(pptx.ShapeType.roundRect, { x: 2.55, y: 2.28, w: 3.75, h: 1.32, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("HVHQ RAG Server", { x: 2.9, y: 2.68, w: 3.05, h: 0.18, fontFace: "Cambria", fontSize: 13.2, bold: true, color: C.gold, align: "center", margin: 0, fit: "shrink" });
  ["Tài liệu", "Index", "Model", "Logs", "Debug trace"].forEach((t, i) => {
    const x = 1.08 + (i % 3) * 2.2;
    const y = i < 3 ? 4.05 : 4.62;
    pill(s, x, y, 1.62, t, [C.teal, C.blue, C.gold, C.green, C.violet][i]);
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 8.82, y: 1.35, w: 3.15, h: 4.45, rectRadius: 0.08, fill: { color: "FEE4E2" }, line: { color: C.red, width: 1.4 } });
  s.addText("Cloud/API ngoài", { x: 9.12, y: 1.72, w: 2.55, h: 0.22, fontFace: "Cambria", fontSize: 15.5, bold: true, color: C.red, align: "center", margin: 0 });
  ["Internet", "API key", "Quota/billing", "Dữ liệu bên thứ ba"].forEach((t, i) => pill(s, 9.22, 2.42 + i * 0.55, 2.3, t, C.red));
  s.addShape(pptx.ShapeType.line, { x: 8.28, y: 2.0, w: 0, h: 3.5, line: { color: C.red, width: 3 } });
  s.addText("X", { x: 7.92, y: 2.25, w: 0.68, h: 0.45, fontFace: "Arial Black", fontSize: 22, bold: true, color: C.red, align: "center", margin: 0 });
  s.addText("Không gửi dữ liệu", { x: 7.47, y: 5.04, w: 1.62, h: 0.18, fontFace: "Calibri", fontSize: 9.6, bold: true, color: C.red, align: "center", margin: 0 });
  band(s, "Minh bạch: authentication/RBAC/rate limiting là hạng mục cần hoàn thiện khi production diện rộng.", 6.05, C.gold);
  speaker(s, [
    "Nhấn mạnh ranh giới dữ liệu: tài liệu, index, model, logs và debug trace nằm trong LAN nội bộ.",
    "Giải thích lợi thế so với API cloud là không có luồng gửi dữ liệu ra ngoài, không phụ thuộc quota hoặc billing bên thứ ba.",
    "Trình bày minh bạch phần còn lại: production diện rộng cần bổ sung authentication, RBAC, rate limiting và audit log.",
  ]);
}

// 14 Economics
{
  const s = base("Hiệu quả kinh tế: kiểm soát chi phí từ kiến trúc", "Hiệu quả kinh tế");
  const rows = [
    ["AI API", "500-2.000 USD/tháng", "0 đồng API"],
    ["GPU", "3.000-15.000 USD/thiết bị", "Không bắt buộc"],
    ["Internet", "Cần cloud ổn định", "LAN/offline"],
    ["Bảo mật bổ sung", "VPN/DLP/hợp đồng dữ liệu", "Dữ liệu không rời server"],
  ];
  s.addShape(pptx.ShapeType.roundRect, { x: 0.85, y: 1.45, w: 11.65, h: 3.15, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line } });
  s.addText("Khoản mục", { x: 1.1, y: 1.74, w: 2.5, h: 0.22, fontFace: "Cambria", fontSize: 13, bold: true, color: C.navy, margin: 0 });
  s.addText("Giải pháp thương mại", { x: 4.15, y: 1.74, w: 3.5, h: 0.22, fontFace: "Cambria", fontSize: 13, bold: true, color: C.red, margin: 0 });
  s.addText("HVHQ RAG", { x: 8.75, y: 1.74, w: 2.3, h: 0.22, fontFace: "Cambria", fontSize: 13, bold: true, color: C.tealDark, margin: 0 });
  rows.forEach((r, i) => {
    const y = 2.18 + i * 0.5;
    s.addText(r[0], { x: 1.1, y, w: 2.4, h: 0.18, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.ink, margin: 0 });
    s.addText(r[1], { x: 4.15, y, w: 3.6, h: 0.18, fontFace: "Calibri", fontSize: 10.5, color: C.red, margin: 0, fit: "shrink" });
    s.addText(r[2], { x: 8.75, y, w: 2.9, h: 0.18, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.tealDark, margin: 0, fit: "shrink" });
  });
  stat(s, 1.15, 5.1, 2.6, "15-30 triệu", "server CPU/RAM ước tính", C.teal, "báo cáo");
  stat(s, 4.25, 5.1, 2.6, "150-250W", "điện năng vận hành", C.gold, "báo cáo");
  stat(s, 7.35, 5.1, 2.6, "Không API", "không phí theo lượt hỏi", C.blue, "offline");
  source(s, "Bảng hiệu quả kinh tế trong báo cáo thuyết minh");
  speaker(s, [
    "Trình bày hiệu quả kinh tế ở mức định hướng, không khẳng định tiết kiệm tuyệt đối trong mọi điều kiện.",
    "Điểm quan trọng là cấu trúc chi phí dễ kiểm soát: không phí API theo lượt hỏi, không bắt buộc GPU, vận hành nội bộ.",
    "Nếu được hỏi về chi phí thật, nói cần tính theo cấu hình server, số người dùng và khối lượng câu hỏi khi pilot.",
  ]);
}

// 15 Criteria mapping
{
  const s = base("Mức độ đáp ứng các tiêu chí đánh giá", "Tiêu chí");
  const rows = [
    ["Tính mới", "Offline RAG tiếng Việt + citation trong môi trường LAN", "AI nội bộ không gửi dữ liệu", C.teal],
    ["Tính sáng tạo", "Legal chunking + hybrid search + router + validator", "Tích hợp thành pipeline có truy vết", C.gold],
    ["Tính khả thi", "UI, API, model local, index, Docker, tests", "Đã có sản phẩm chạy thật", C.blue],
    ["Hiệu quả", "Giảm thời gian tra cứu, giảm cloud/GPU", "Tăng kiểm chứng nguồn", C.green],
    ["Nhân rộng", "Multi-KB độc lập", "Thay dữ liệu, không viết lại core", C.violet],
  ];
  rows.forEach((r, i) => {
    const y = 1.35 + i * 0.78;
    s.addShape(pptx.ShapeType.roundRect, { x: 0.85, y, w: 11.65, h: 0.58, rectRadius: 0.06, fill: { color: i % 2 ? C.white : "EAF4F4" }, line: { color: r[3], width: 0.9 } });
    s.addShape(pptx.ShapeType.ellipse, { x: 1.08, y: y + 0.13, w: 0.32, h: 0.32, fill: { color: r[3] }, line: { color: r[3] } });
    s.addText(String(i + 1), { x: 1.08, y: y + 0.215, w: 0.32, h: 0.08, fontFace: "Calibri", fontSize: 6.8, bold: true, color: C.white, align: "center", margin: 0 });
    s.addText(r[0], { x: 1.62, y: y + 0.18, w: 1.65, h: 0.12, fontFace: "Cambria", fontSize: 10.8, bold: true, color: r[3], margin: 0, fit: "shrink" });
    s.addText(r[1], { x: 3.45, y: y + 0.16, w: 4.85, h: 0.14, fontFace: "Calibri", fontSize: 9.6, color: C.ink, margin: 0, fit: "shrink" });
    s.addText(r[2], { x: 8.65, y: y + 0.16, w: 3.3, h: 0.14, fontFace: "Calibri", fontSize: 9.4, bold: true, color: C.navy, margin: 0, fit: "shrink" });
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 1.05, y: 5.55, w: 10.9, h: 0.54, rectRadius: 0.06, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Mỗi tiêu chí đều có bằng chứng đang tồn tại trong sản phẩm, không chỉ là ý tưởng.", {
    x: 1.35, y: 5.75, w: 10.3, h: 0.12, fontFace: "Calibri", fontSize: 10.3, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
  speaker(s, [
    "Dùng slide này để tổng hợp lại điểm mạnh theo tiêu chí đánh giá thông thường: tính mới, sáng tạo, khả thi, hiệu quả và nhân rộng.",
    "Với mỗi tiêu chí, gắn ngay bằng chứng đã có trong sản phẩm: UI, API, model local, index, Docker, tests, Multi-KB.",
    "Không nói theo hướng xin điểm; chỉ trình bày mức độ đáp ứng dựa trên minh chứng thực tế.",
  ]);
}

// 16 Pilot plan
{
  const s = base("Đề xuất triển khai thử nghiệm sau cuộc thi", "Thử nghiệm");
  const items = [
    ["Tuần 1", "Chọn 1 đơn vị/KB mẫu, chuẩn hóa tài liệu nguồn."],
    ["Tuần 2", "Build index, kiểm thử 20-30 câu hỏi thực tế."],
    ["Tuần 3-4", "Pilot trong LAN, ghi nhận câu hỏi, latency, feedback."],
    ["Tuần 5-6", "Bổ sung KB, tinh chỉnh prompt, chốt báo cáo hiệu quả."],
  ];
  items.forEach((it, i) => {
    step(s, 0.82 + i * 3.05, 1.65, 2.55, 2.15, String(i + 1), it[0], it[1], [C.teal, C.blue, C.gold, C.green][i]);
  });
  stat(s, 1.15, 4.55, 2.6, "4-6 tuần", "pilot đủ đo hiệu quả", C.teal);
  stat(s, 4.25, 4.55, 2.6, "20-30", "câu hỏi kiểm thử ban đầu", C.blue);
  stat(s, 7.35, 4.55, 2.6, "3 chỉ số", "lượt hỏi, thời gian, độ đúng nguồn", C.gold);
  band(s, "Thành công pilot = có dữ liệu thật để quyết định nhân rộng, không chỉ dựa vào cảm nhận.", 6.05);
  speaker(s, [
    "Trình bày kế hoạch pilot như bước tiếp theo thực tế, không phải kế hoạch quá dài hoặc quá rộng.",
    "Nhấn vào ba việc cần đo: lượt hỏi, thời gian phản hồi và mức độ đúng nguồn.",
    "Kết luận: sau 4-6 tuần có dữ liệu thật để quyết định có nhân rộng hay không.",
  ]);
}

// 17 Risks
{
  const s = base("Rủi ro còn lại và cách kiểm soát", "Rủi ro");
  const risks = [
    ["Authentication chưa production", "Trung bình", "Roadmap v2.6: API key/OAuth2/RBAC/rate limiting/audit log.", C.red],
    ["Latency CPU phụ thuộc câu hỏi", "Trung bình", "Cache, giới hạn context, GPU tùy chọn khi cần tăng tốc.", C.gold],
    ["Chất lượng phụ thuộc tài liệu", "Cao", "Chuẩn hóa KB, chunk theo điều khoản, kiểm thử câu hỏi mẫu.", C.blue],
    ["Hallucination vẫn có thể xảy ra", "Trung bình", "Citation bắt buộc, Response Validator, source cards, cảnh báo kiểm tra nguồn.", C.green],
  ];
  s.addShape(pptx.ShapeType.roundRect, { x: 0.88, y: 1.38, w: 11.55, h: 3.95, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line } });
  s.addText("Rủi ro", { x: 1.18, y: 1.68, w: 3.15, h: 0.16, fontFace: "Cambria", fontSize: 11.4, bold: true, color: C.navy, margin: 0 });
  s.addText("Mức ưu tiên", { x: 4.68, y: 1.68, w: 1.45, h: 0.16, fontFace: "Cambria", fontSize: 11.4, bold: true, color: C.navy, margin: 0 });
  s.addText("Kiểm soát", { x: 6.55, y: 1.68, w: 4.8, h: 0.16, fontFace: "Cambria", fontSize: 11.4, bold: true, color: C.navy, margin: 0 });
  risks.forEach((r, i) => {
    const y = 2.1 + i * 0.72;
    s.addShape(pptx.ShapeType.roundRect, { x: 1.08, y, w: 11.05, h: 0.5, rectRadius: 0.05, fill: { color: i % 2 ? "F8FAFC" : "EAF4F4" }, line: { color: C.line } });
    s.addText(r[0], { x: 1.3, y: y + 0.16, w: 3.1, h: 0.1, fontFace: "Calibri", fontSize: 9.6, bold: true, color: r[3], margin: 0, fit: "shrink" });
    miniBadge(s, 4.7, y + 0.08, r[1], r[3]);
    s.addText(r[2], { x: 6.55, y: y + 0.14, w: 5.1, h: 0.12, fontFace: "Calibri", fontSize: 8.8, color: C.ink, margin: 0, fit: "shrink" });
  });
  band(s, "Thẳng thắn về rủi ro giúp tăng độ tin cậy: sản phẩm đã chạy được, production diện rộng cần khóa thêm bảo mật và vận hành.", 5.9, C.gold);
  speaker(s, [
    "Nói rõ đây là phần chủ động quản trị rủi ro, không phải điểm yếu cần né tránh.",
    "Các rủi ro chính gồm bảo mật production, latency CPU, chất lượng tài liệu và hallucination.",
    "Nhấn mạnh mỗi rủi ro đều có hướng kiểm soát, đặc biệt citation/source cards và debug trace giúp giảm rủi ro câu trả lời sai mà không phát hiện.",
  ]);
}

// API and deployment
{
  const s = base("API và triển khai: sẵn sàng tích hợp, kiểm tra, vận hành", "Triển khai");
  const api = [
    ["/ask", "RAG query sync"],
    ["/ask/stream", "SSE streaming"],
    ["/kbs", "Knowledge Base"],
    ["/api/v1/health", "Health check"],
    ["/api/v1/metrics", "Prometheus metrics"],
  ];
  api.forEach((a, i) => {
    const y = 1.38 + i * 0.62;
    s.addShape(pptx.ShapeType.roundRect, { x: 0.95, y, w: 5.25, h: 0.44, rectRadius: 0.05, fill: { color: i % 2 ? C.white : "EAF4F4" }, line: { color: C.line } });
    s.addText(a[0], { x: 1.18, y: y + 0.14, w: 1.85, h: 0.1, fontFace: "Calibri", fontSize: 9.8, bold: true, color: C.blue, margin: 0 });
    s.addText(a[1], { x: 3.35, y: y + 0.14, w: 2.35, h: 0.1, fontFace: "Calibri", fontSize: 9.6, color: C.ink, margin: 0, fit: "shrink" });
  });
  card(s, 7.0, 1.42, 2.45, 1.35, "Standalone", "Python 3.10-3.11\npip install requirements\npython index_and_run.py", { badge: "1", badgeColor: C.teal, bodySize: 9.8 });
  card(s, 9.9, 1.42, 2.45, 1.35, "Docker", "docker-compose up -d\nmonitoring profile\nPrometheus metrics", { badge: "2", badgeColor: C.gold, bodySize: 9.8 });
  card(s, 7.0, 3.42, 5.35, 1.35, "Hạ tầng khuyến nghị", "4+ cores/16GB RAM tối thiểu; 8+ cores/32GB RAM khuyến nghị; GPU là tùy chọn tăng tốc, không là điều kiện bắt buộc.", { badge: "H", badgeColor: C.blue, bodySize: 10.6 });
  source(s, "docs/API_REFERENCE.md; docs/INSTALLATION.md; Dockerfile; docker-compose.yml");
  speaker(s, [
    "Nêu API để chứng minh hệ thống không chỉ là giao diện chat, mà có khả năng tích hợp và vận hành.",
    "Standalone phù hợp chạy thử nhanh; Docker phù hợp đóng gói và triển khai ổn định hơn.",
    "Nhắc lại GPU là tùy chọn tăng tốc, không phải điều kiện bắt buộc của thiết kế hiện tại.",
  ]);
}

// Monitoring and logging
{
  const s = base("Monitoring và logging: nền tảng vận hành lâu dài", "Vận hành");
  imageFit(s, img.analytics, 0.78, 1.35, 6.2, 3.25, { frame: true, shadow: true });
  card(s, 7.38, 1.42, 2.25, 1.25, "System metrics", "CPU, RAM, latency, health check.", { badge: "1", badgeColor: C.teal });
  card(s, 10.0, 1.42, 2.25, 1.25, "RAG metrics", "retrieval, rerank, context, quality.", { badge: "2", badgeColor: C.blue });
  card(s, 7.38, 3.08, 2.25, 1.25, "LLM metrics", "TTFT, token/s, duration.", { badge: "3", badgeColor: C.gold });
  card(s, 10.0, 3.08, 2.25, 1.25, "Trace export", "JSON để kiểm tra và replay.", { badge: "4", badgeColor: C.green });
  band(s, "Monitoring biến hệ thống AI từ hộp đen thành quy trình có thể đo, kiểm tra và tối ưu.", 5.72);
  source(s, "routes/logging.py; routes/debug.py; plans/reports/ui-test-260114-1951/02-analytics.png");
  speaker(s, [
    "Trình bày monitoring như điều kiện để vận hành lâu dài, không chỉ để demo.",
    "System metrics cho hạ tầng, RAG metrics cho truy xuất, LLM metrics cho sinh câu trả lời, trace export cho kiểm chứng.",
    "Nói rõ khi hệ thống chậm hoặc trả lời chưa tốt, các dữ liệu này giúp xác định bước cần tối ưu.",
  ]);
}

// Performance evidence
{
  const s = base("Kết quả thử nghiệm: đo được, truy vết được", "Chỉ tiêu");
  stat(s, 0.95, 1.45, 2.35, "7,6s", "TTFT P50", C.teal, "theo báo cáo");
  stat(s, 3.75, 1.45, 2.35, "18,4s", "TTFT P95", C.gold, "theo báo cáo");
  stat(s, 6.55, 1.45, 2.35, "~11-14", "tok/s CPU", C.blue, "CPU/local");
  stat(s, 9.35, 1.45, 2.35, "25-35%", "cache hit ước tính", C.green, "báo cáo");
  const rows = [
    ["E2E debug đơn giản", "~17,62s", "có trace từng bước"],
    ["E2E debug phức tạp", "~38,20s", "phụ thuộc số passage/context"],
    ["Reranker top score", "0.97-0.99", "debug sessions"],
    ["Tối ưu tiếp theo", "cache + context budget", "giảm latency CPU"],
  ];
  rows.forEach((r, i) => {
    const y = 3.42 + i * 0.52;
    s.addShape(pptx.ShapeType.roundRect, { x: 1.1, y, w: 11.1, h: 0.38, rectRadius: 0.05, fill: { color: i % 2 ? C.white : "EAF4F4" }, line: { color: C.line } });
    s.addText(r[0], { x: 1.35, y: y + 0.12, w: 3.2, h: 0.1, fontFace: "Calibri", fontSize: 9.6, bold: true, color: C.navy, margin: 0 });
    s.addText(r[1], { x: 5.0, y: y + 0.12, w: 2.1, h: 0.1, fontFace: "Calibri", fontSize: 9.6, bold: true, color: C.tealDark, margin: 0 });
    s.addText(r[2], { x: 7.55, y: y + 0.12, w: 4.0, h: 0.1, fontFace: "Calibri", fontSize: 9.4, color: C.ink, margin: 0, fit: "shrink" });
  });
  band(s, "Số liệu hiệu năng được trình bày thận trọng: phù hợp CPU/offline, không phóng đại như hệ thống GPU/cloud.", 6.05, C.gold);
  speaker(s, [
    "Nói rõ số liệu được trình bày theo hướng thận trọng vì hiệu năng phụ thuộc model, context và độ dài câu trả lời.",
    "TTFT và E2E time cho thấy hệ thống chạy được trên CPU/local; đây là cơ sở để tối ưu tiếp bằng cache và context budget.",
    "Nếu cần tốc độ cao hơn, GPU vẫn là tùy chọn, nhưng không phải điều kiện ban đầu.",
  ]);
}

// Scalability
{
  const s = base("Khả năng phát triển và nhân rộng", "Mở rộng");
  const items = [
    ["Multi-KB", "Mỗi đơn vị có thể có KB riêng, tách dữ liệu và index.", C.teal],
    ["Model thay thế", "Đổi LLM/embedding/reranker qua cấu hình, không đổi luồng chính.", C.blue],
    ["API-first", "Có endpoint cho tích hợp cổng nội bộ, dashboard, công cụ khác.", C.gold],
    ["Observability", "Debug trace, logging, metrics tạo nền vận hành dài hạn.", C.green],
  ];
  items.forEach((it, i) => {
    card(s, 0.85 + (i % 2) * 6.0, 1.45 + Math.floor(i / 2) * 1.78, 5.45, 1.22, it[0], it[1], {
      badge: String(i + 1), badgeColor: it[2], bodySize: 11.8, titleSize: 16.2, shadow: true,
    });
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 1.0, y: 5.25, w: 11.3, h: 0.66, rectRadius: 0.06, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Nguyên tắc mở rộng: thêm dữ liệu và cấu hình trước, chỉ mở rộng hạ tầng khi có nhu cầu sử dụng thực tế.", {
    x: 1.35, y: 5.48, w: 10.6, h: 0.14, fontFace: "Calibri", fontSize: 11.3, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
  source(s, "README.md; docs/system-architecture.md; docs/project-roadmap.md");
  speaker(s, [
    "Trình bày khả năng mở rộng theo bốn hướng: thêm KB, thay model, tích hợp qua API, tăng năng lực quan sát vận hành.",
    "Nhấn mạnh nguyên tắc mở rộng thận trọng: đo nhu cầu thật trước, mở rộng dữ liệu và cấu hình trước, sau đó mới mở rộng hạ tầng.",
    "Liên hệ với mô hình mỗi đơn vị một Knowledge Base ở phần trước.",
  ]);
}

// Roadmap
{
  const s = base("Kế hoạch phát triển sau cuộc thi", "Roadmap");
  const milestones = [
    ["Giai đoạn 1", "Pilot 4-6 tuần", "1 đơn vị, 1-2 KB, 20-30 câu hỏi mẫu", C.teal],
    ["Giai đoạn 2", "Khóa bảo mật", "API key/OAuth2/RBAC/rate limiting/audit log", C.blue],
    ["Giai đoạn 3", "Mở rộng dữ liệu", "thêm KB nghiệp vụ, chuẩn hóa tài liệu nguồn", C.gold],
    ["Giai đoạn 4", "Vận hành chính thức", "dashboard, metrics, quy trình cập nhật KB", C.green],
  ];
  milestones.forEach((m, i) => {
    const x = 0.85 + i * 3.05;
    step(s, x, 1.55, 2.55, 2.22, String(i + 1), m[0] + "\n" + m[1], m[2], m[3]);
  });
  stat(s, 1.1, 4.85, 2.65, "4-6 tuần", "pilot đầu tiên", C.teal, "đủ đo hiệu quả");
  stat(s, 4.4, 4.85, 2.65, "v2.6", "bảo mật production", C.blue, "roadmap");
  stat(s, 7.7, 4.85, 2.65, "Multi-KB", "nhân rộng đơn vị", C.gold, "không đổi core");
  band(s, "Roadmap ưu tiên triển khai thật: bảo mật, dữ liệu, vận hành, đo hiệu quả.", 6.07);
  speaker(s, [
    "Giải thích roadmap theo thứ tự ưu tiên: pilot nhỏ, khóa bảo mật, mở rộng dữ liệu, vận hành chính thức.",
    "Không hứa triển khai diện rộng ngay; nhấn mạnh cần pilot có số liệu trước.",
    "Đây là phần kết nối giữa kết quả cuộc thi và bước đưa sản phẩm vào sử dụng thật.",
  ]);
}

// 18 Close
{
  const s = pptx.addSlide();
  slideNo += 1;
  s.background = { color: C.navy };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: H, fill: { color: C.navy } });
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.18, fill: { color: C.gold } });
  imageFit(s, img.logo, 0.8, 0.55, 0.72, 0.88);
  s.addText("Kết luận", { x: 1.72, y: 0.78, w: 2, h: 0.22, fontFace: "Calibri", fontSize: 12, bold: true, color: "BFD7EA", margin: 0 });
  s.addText("HVHQ RAG Assistant là bước đi thực tế để đưa AI vào khai thác tri thức nội bộ an toàn", { x: 0.95, y: 1.62, w: 11.5, h: 0.9, fontFace: "Cambria", fontSize: 28, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink" });
  [["An toàn", "Offline, LAN, dữ liệu không rời đơn vị", "143B5D"], ["Tin cậy", "Trả lời có citation, có debug trace", C.teal], ["Khả thi", "CPU-only, chi phí thấp, nhân rộng bằng KB", C.gold]].forEach((t, i) => {
    s.addShape(pptx.ShapeType.roundRect, { x: 1.1 + i * 3.85, y: 3.35, w: 3.2, h: 1.55, rectRadius: 0.08, fill: { color: t[2] }, line: { color: t[2] } });
    s.addText(t[0], { x: 1.35 + i * 3.85, y: 3.72, w: 2.7, h: 0.28, fontFace: "Cambria", fontSize: 18, bold: true, color: C.white, align: "center", margin: 0 });
    s.addText(t[1], { x: 1.35 + i * 3.85, y: 4.16, w: 2.7, h: 0.34, fontFace: "Calibri", fontSize: 10.5, color: "EEF6FF", align: "center", margin: 0, fit: "shrink" });
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 2.3, y: 5.35, w: 8.75, h: 0.5, rectRadius: 0.06, fill: { color: "143B5D" }, line: { color: "2A5574" } });
  s.addText("Đề xuất sau cuộc thi: pilot 4-6 tuần với 1 đơn vị và 1 Knowledge Base mẫu", {
    x: 2.65, y: 5.54, w: 8.05, h: 0.12, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
  s.addText("Xin trân trọng cảm ơn!", { x: 0.9, y: 6.12, w: 11.5, h: 0.3, fontFace: "Cambria", fontSize: 20, bold: true, color: C.gold, align: "center", margin: 0 });
  s.addText("Nhóm tác giả: Đại úy Bùi Thanh Xuân | Đại úy Nguyễn Thế Anh | Thiếu tá Hồ Thị Sương", { x: 0.9, y: 6.55, w: 11.5, h: 0.18, fontFace: "Calibri", fontSize: 10.2, color: "DDEBFF", align: "center", margin: 0, fit: "shrink" });
  s.addText(String(slideNo), { x: 12.1, y: 7.16, w: 0.6, h: 0.18, fontFace: "Calibri", fontSize: 9, color: "BFD7EA", align: "right", margin: 0 });
  speaker(s, [
    "Kết thúc bằng ba từ khóa đã lặp lại trong toàn bộ bài: an toàn, tin cậy, khả thi.",
    "Đề xuất bước tiếp theo cụ thể: pilot 4-6 tuần với một đơn vị và một Knowledge Base mẫu.",
    "Dừng ở lời cảm ơn, sau đó sẵn sàng chuyển sang phần trao đổi kỹ thuật hoặc câu hỏi phản biện.",
  ]);
}

// Appendix separator
{
  const s = pptx.addSlide();
  slideNo += 1;
  s.background = { color: "F3F7FA" };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: H, fill: { color: "F3F7FA" } });
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.18, fill: { color: C.navy2 } });
  s.addText("PHỤ LỤC KỸ THUẬT", { x: 0.9, y: 2.25, w: 11.5, h: 0.45, fontFace: "Calibri", fontSize: 16, bold: true, color: C.blue, align: "center", margin: 0 });
  s.addText("Phục vụ phần trao đổi kỹ thuật chuyên sâu", { x: 0.9, y: 2.92, w: 11.5, h: 0.58, fontFace: "Cambria", fontSize: 30, bold: true, color: C.navy, align: "center", margin: 0, fit: "shrink" });
  s.addText("Kiến trúc chi tiết | Pipeline KB | Hybrid Search | Router | Cache | Model | API/Test | Hỏi đáp", { x: 1.2, y: 4.05, w: 10.9, h: 0.28, fontFace: "Calibri", fontSize: 12.2, color: C.muted, align: "center", margin: 0, fit: "shrink" });
  footer(s, true);
  speaker(s, [
    "Chỉ chuyển sang phụ lục khi có câu hỏi kỹ thuật hoặc còn thời gian trình bày.",
    "Nêu rằng phần chính đã đủ để đánh giá sản phẩm; phụ lục dùng để chứng minh sâu hơn về kiến trúc, pipeline, model, cache và API.",
  ]);
}

// A1 Architecture deep
{
  const s = base("A1. Kiến trúc 5 tầng chi tiết", "Phụ lục", true);
  imageFit(s, img.architecture, 0.7, 1.35, 11.95, 4.55, { frame: true, shadow: true });
  source(s, "Hình trích từ báo cáo thuyết minh; core/app_factory.py; routes/");
  speaker(s, [
    "Dùng slide này khi cần giải thích chi tiết module thay vì chỉ nói mô hình 5 lớp ở phần chính.",
    "Đi từ trên xuống dưới: giao diện, API, RAG services, model/index, dữ liệu và logs.",
    "Nhấn mạnh kiến trúc tách lớp giúp bảo trì, kiểm thử và mở rộng theo Knowledge Base.",
  ]);
}

// A2 KB build
{
  const s = base("A2. Pipeline xây dựng Knowledge Base", "Phụ lục", true);
  imageFit(s, img.kbBuild, 0.7, 1.45, 12.0, 2.25, { frame: true, shadow: true });
  card(s, 0.82, 4.2, 2.8, 1.35, "Input", "PDF/DOCX/TXT trong data/<kb>", { badge: "1", badgeColor: C.teal });
  card(s, 3.85, 4.2, 2.8, 1.35, "Chunking", "Giữ Điều/Khoản/Điểm cho văn bản pháp luật.", { badge: "2", badgeColor: C.gold });
  card(s, 6.88, 4.2, 2.8, 1.35, "Index", "FAISS semantic + BM25 keyword + metadata.", { badge: "3", badgeColor: C.blue });
  card(s, 9.9, 4.2, 2.65, 1.35, "API", "/kbs, /build-index, upload tài liệu.", { badge: "4", badgeColor: C.green });
  source(s, "data/; index/; routes/knowledge_base.py");
  speaker(s, [
    "Trả lời câu hỏi cách đưa tài liệu mới vào hệ thống: tài liệu đi qua input, chunking, index và API.",
    "Nêu rõ metadata là điều kiện để citation/source card có thể truy ngược nguồn.",
    "Nếu tài liệu thay đổi, quy trình là cập nhật KB và rebuild index.",
  ]);
}

// A3 Hybrid deep
{
  const s = base("A3. Hybrid Search + Reranking", "Phụ lục", true);
  step(s, 0.85, 1.55, 2.4, 1.25, "1A", "FAISS", "semantic similarity", C.blue);
  step(s, 0.85, 3.08, 2.4, 1.25, "1B", "BM25", "keyword / điều khoản", C.gold);
  s.addShape(pptx.ShapeType.line, { x: 3.28, y: 2.16, w: 1.05, h: 0.55, line: { color: C.muted, width: 1, endArrowType: "triangle" } });
  s.addShape(pptx.ShapeType.line, { x: 3.28, y: 3.15, w: 1.05, h: 0, line: { color: C.muted, width: 1, endArrowType: "triangle" } });
  s.addShape(pptx.ShapeType.roundRect, { x: 4.35, y: 2.25, w: 2.15, h: 1.0, rectRadius: 0.08, fill: { color: "EAF4F4" }, line: { color: C.teal } });
  s.addText("RRF Fusion", { x: 4.58, y: 2.61, w: 1.55, h: 0.16, fontFace: "Cambria", fontSize: 12, bold: true, color: C.tealDark, align: "center", margin: 0 });
  arrow(s, 6.55, 2.75, 0.72, C.muted);
  s.addShape(pptx.ShapeType.roundRect, { x: 7.35, y: 2.12, w: 2.05, h: 1.25, rectRadius: 0.08, fill: { color: "F3E8FF" }, line: { color: C.violet } });
  s.addText("BGE\nReranker", { x: 7.7, y: 2.48, w: 1.25, h: 0.32, fontFace: "Cambria", fontSize: 12, bold: true, color: C.violet, align: "center", margin: 0 });
  arrow(s, 9.45, 2.75, 0.72, C.muted);
  s.addShape(pptx.ShapeType.roundRect, { x: 10.25, y: 2.05, w: 1.9, h: 1.4, rectRadius: 0.08, fill: { color: "ECFDF3" }, line: { color: C.green } });
  s.addText("Top\nContext", { x: 10.55, y: 2.48, w: 1.2, h: 0.32, fontFace: "Cambria", fontSize: 12, bold: true, color: C.green, align: "center", margin: 0 });
  stat(s, 1.05, 5.08, 2.35, "0.85", "HYBRID_ALPHA", C.teal, "core/config_values.py");
  stat(s, 4.05, 5.08, 2.35, "0.5", "BM25_BOOST", C.gold, "cân bằng keyword");
  stat(s, 7.05, 5.08, 2.35, "15", "RERANKER_MAX_CANDIDATES", C.violet, "top candidates");
  stat(s, 10.05, 5.08, 2.35, "0.88", "CACHE_SEMANTIC_THRESHOLD", C.blue, "semantic cache");
  speaker(s, [
    "Giải thích vì sao không chỉ dùng vector search: FAISS bắt ngữ nghĩa, BM25 bắt từ khóa và số điều khoản.",
    "RRF fusion kết hợp hai nguồn ứng viên, sau đó BGE reranker chọn passage tốt nhất cho context.",
    "Các giá trị cấu hình phía dưới là bằng chứng hệ thống có tham số kiểm soát, không phải pipeline mơ hồ.",
  ]);
}

// A4 Router
{
  const s = base("A4. Semantic Router 5 pipeline", "Phụ lục", true);
  imageFit(s, img.router, 0.78, 1.3, 5.95, 3.12, { frame: true, shadow: true });
  const rows = [
    ["general", "alpha=0.75, top_k=5"],
    ["legal", "alpha=0.70, top_k=8"],
    ["technical", "alpha=0.80, top_k=6"],
    ["comparison", "alpha=0.75, top_k=10"],
    ["definition", "alpha=0.85, top_k=4"],
  ];
  rows.forEach((r, i) => {
    const y = 1.34 + i * 0.62;
    pill(s, 8.08, y, 1.42, r[0], [C.teal, C.gold, C.blue, C.violet, C.green][i]);
    s.addText(r[1], { x: 9.72, y: y + 0.1, w: 2.18, h: 0.12, fontFace: "Calibri", fontSize: 8.8, color: C.ink, margin: 0, fit: "shrink" });
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 7.28, y: 4.55, w: 4.82, h: 0.78, rectRadius: 0.06, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Decision tree đơn giản: nhận diện intent -> chọn pipeline -> chỉnh top_k/alpha/prompt", {
    x: 7.58, y: 4.83, w: 4.25, h: 0.16, fontFace: "Calibri", fontSize: 9.6, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
  band(s, "Router giúp hệ thống chọn cách tìm và cách trả lời phù hợp với loại câu hỏi, thay vì một cấu hình cho mọi tình huống.", 5.72);
  source(s, "config/intents.yaml; pipelines/");
  speaker(s, [
    "Dùng slide này khi được hỏi vì sao cần Semantic Router.",
    "Mỗi loại câu hỏi có top_k, alpha và prompt khác nhau; câu hỏi pháp lý cần nhiều context hơn câu hỏi định nghĩa.",
    "Router giúp hệ thống linh hoạt mà không cần thay đổi core cho từng câu hỏi.",
  ]);
}

// A5 Cache
{
  const s = base("A5. Cache 4 tầng", "Phụ lục", true);
  const layers = [
    ["Exact hash", "câu hỏi giống hệt"],
    ["Semantic cache", "cosine ≥ 0.88"],
    ["Embedding LRU", "20.000 entries"],
    ["Rerank LRU", "50.000 entries"],
  ];
  layers.forEach((l, i) => {
    const w = 3.2 + i * 1.4;
    const x = 6.5 - w / 2;
    const y = 1.45 + i * 0.72;
    const color = [C.teal, C.blue, C.gold, C.violet][i];
    s.addShape(pptx.ShapeType.roundRect, { x, y, w, h: 0.55, rectRadius: 0.05, fill: { color: i % 2 ? "EAF2FF" : "EAF4F4" }, line: { color, width: 1.1 } });
    s.addText(l[0], { x: x + 0.25, y: y + 0.17, w: 2.1, h: 0.1, fontFace: "Cambria", fontSize: 9.8, bold: true, color, margin: 0, fit: "shrink" });
    s.addText(l[1], { x: x + w - 2.35, y: y + 0.18, w: 2.05, h: 0.1, fontFace: "Calibri", fontSize: 8.6, color: C.ink, align: "right", margin: 0, fit: "shrink" });
  });
  stat(s, 1.15, 4.65, 2.55, "24h", "TTL", C.teal, "CACHE_TTL_SECONDS");
  stat(s, 4.25, 4.65, 2.55, "25-35%", "cache hit ước tính", C.blue, "báo cáo");
  stat(s, 7.35, 4.65, 2.55, "4", "parallel workers", C.gold, "search");
  band(s, "Cache tăng tốc câu hỏi lặp/tương đương, nhưng câu trả lời vẫn cần citation để kiểm chứng.", 5.98, C.gold);
  source(s, "core/cache.py; core/config_values.py");
  speaker(s, [
    "Giải thích cache giúp giảm thời gian phản hồi cho câu hỏi lặp hoặc gần nghĩa.",
    "Nhấn mạnh cache không thay thế kiểm chứng: câu trả lời vẫn cần citation/source card.",
    "Nếu được hỏi về độ an toàn, nêu TTL và threshold giúp kiểm soát vòng đời và mức tương đồng của cache.",
  ]);
}

// A6 Models
{
  const s = base("A6. Model stack local", "Phụ lục", true);
  card(s, 0.88, 1.55, 3.55, 2.05, "LLM", "vi-qwen2-1.5b-rag-q4_k_m\n~986 MB\nSinh câu trả lời tiếng Việt.", { badge: "1", badgeColor: C.teal, shadow: true });
  card(s, 4.9, 1.55, 3.55, 2.05, "Embedding", "vietnamese-bi-encoder\n~540 MB\nVector semantic cho FAISS.", { badge: "2", badgeColor: C.blue, shadow: true });
  card(s, 8.92, 1.55, 3.55, 2.05, "Reranker", "bge-reranker-v2-m3\n~2.1 GB\nCrossEncoder rerank passages.", { badge: "3", badgeColor: C.gold, shadow: true });
  stat(s, 1.15, 4.62, 2.5, "~3.6 GB", "tổng model chính", C.teal, "báo cáo");
  stat(s, 4.25, 4.62, 2.5, "GGUF", "LLM lượng tử hóa", C.gold, "Q4_K_M");
  stat(s, 7.35, 4.62, 2.5, "Config", "đổi model qua .env", C.blue, "v2.5.1 Gemma");
  source(s, "models/; docs/CHANGELOG.md; model_performance.json");
  speaker(s, [
    "Trình bày model stack theo ba vai trò: LLM sinh câu trả lời, embedding tạo vector, reranker chọn passage.",
    "Nhấn mạnh các model chạy local, phù hợp yêu cầu không gửi dữ liệu ra ngoài.",
    "Việc đổi model qua cấu hình giúp nâng cấp sau này mà không phải viết lại pipeline chính.",
  ]);
}

// A7 QA and tests
{
  const s = base("A7. Chất lượng phần mềm và kiểm chứng", "Phụ lục", true);
  s.addShape(pptx.ShapeType.roundRect, { x: 0.92, y: 1.32, w: 11.45, h: 1.62, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  stat(s, 1.15, 1.62, 2.25, "497", "test functions", C.blue, "33 files");
  stat(s, 3.85, 1.62, 2.25, "88", "route endpoints", C.teal, "routes/");
  stat(s, 6.55, 1.62, 2.25, "DOMPurify", "XSS protection", C.gold, "static/libs");
  stat(s, 9.25, 1.62, 2.25, "Docker", "deployment", C.green, "docker-compose");
  card(s, 0.95, 3.42, 3.5, 1.35, "Regression mới", "CHANGELOG ghi full pytest: 495 passed, 2 skipped; targeted: 75 passed, 1 skipped.", { badge: "T", badgeColor: C.blue });
  card(s, 4.95, 3.42, 3.5, 1.35, "Debug dashboard", "Trace từng bước pipeline, export JSON, phân tích bottleneck.", { badge: "D", badgeColor: C.teal });
  card(s, 8.95, 3.42, 3.35, 1.35, "Logging dashboard", "Theo dõi CPU/memory, retrieval, LLM generation, quality analysis.", { badge: "L", badgeColor: C.gold });
  band(s, "Minh chứng chính: hệ thống có test, debug, logging và deployment để triển khai có kiểm soát.", 5.85, C.gold);
  source(s, "docs/CHANGELOG.md; tests/; routes/; static/");
  speaker(s, [
    "Dùng slide này để chứng minh mức độ hoàn thiện phần mềm, không chỉ là mô hình AI chạy thử.",
    "Nêu số lượng test, routes, XSS protection và Docker như các bằng chứng cụ thể trong repo.",
    "Debug dashboard và logging dashboard hỗ trợ kiểm tra khi triển khai thực tế.",
  ]);
}

// A8 API and deployment
{
  const s = base("A8. API và triển khai", "Phụ lục", true);
  const api = [["/ask", "RAG query sync"], ["/ask/stream", "SSE streaming"], ["/kbs", "Knowledge Base"], ["/api/v1/health", "Health check"], ["/api/v1/metrics", "Prometheus"]];
  api.forEach((a, i) => {
    s.addShape(pptx.ShapeType.roundRect, { x: 0.95, y: 1.45 + i * 0.55, w: 5.1, h: 0.36, rectRadius: 0.05, fill: { color: i % 2 ? C.white : "EAF4F4" }, line: { color: C.line } });
    s.addText(a[0], { x: 1.15, y: 1.55 + i * 0.55, w: 1.75, h: 0.12, fontFace: "Calibri", fontSize: 9, bold: true, color: C.blue, margin: 0 });
    s.addText(a[1], { x: 3.1, y: 1.55 + i * 0.55, w: 2.4, h: 0.12, fontFace: "Calibri", fontSize: 9, color: C.ink, margin: 0 });
  });
  card(s, 7.1, 1.55, 2.35, 1.35, "Standalone", "Python 3.10-3.11\npip install requirements\npython index_and_run.py", { badge: "1", badgeColor: C.teal });
  card(s, 9.95, 1.55, 2.35, 1.35, "Docker", "docker-compose up -d\nprofile monitoring\nPrometheus metrics", { badge: "2", badgeColor: C.gold });
  card(s, 7.1, 3.55, 5.2, 1.35, "Hardware", "Tối thiểu 4 cores/16GB RAM; khuyến nghị 8+ cores/32GB RAM; GPU tùy chọn.", { badge: "H", badgeColor: C.blue });
  source(s, "docs/API_REFERENCE.md; docs/INSTALLATION.md; Dockerfile; docker-compose.yml");
  speaker(s, [
    "Slide này trả lời câu hỏi triển khai thế nào và tích hợp qua đâu.",
    "Nêu hai cách chạy: standalone để thử nghiệm, Docker để đóng gói ổn định hơn.",
    "Phần hardware giúp đặt kỳ vọng đúng về hạ tầng CPU/RAM.",
  ]);
}

// A9 Discussion Q&A
{
  const s = base("A9. Câu hỏi trao đổi nhanh", "Phụ lục", true);
  const qa = [
    ["Dữ liệu có ra ngoài không?", "Không. Tài liệu, model, index và inference ở máy chủ nội bộ/LAN."],
    ["Không GPU có dùng được không?", "Có. Thiết kế CPU-only; GPU chỉ là tùy chọn tăng tốc."],
    ["Nếu tài liệu thay đổi?", "Upload/cập nhật KB và rebuild index, không cần re-train LLM."],
    ["Làm sao kiểm chứng câu trả lời?", "Citation/source cards và debug trace từng bước."],
    ["Rủi ro lớn nhất?", "Production diện rộng cần authentication/RBAC/rate limiting/audit log."],
  ];
  qa.forEach((q, i) => card(s, 0.78 + (i % 2) * 6.0, 1.38 + Math.floor(i / 2) * 1.5, 5.45, 1.05, q[0], q[1], { badge: "?", badgeColor: [C.teal, C.blue, C.gold, C.green, C.red][i], bodySize: 10.2 }));
  speaker(s, [
    "Dùng slide này để trả lời nhanh các câu hỏi thường gặp.",
    "Giữ câu trả lời ngắn, sau đó mở slide phụ lục tương ứng nếu cần giải thích sâu hơn.",
    "Luôn kết thúc bằng thông điệp minh bạch: sản phẩm đã chạy được, còn production diện rộng cần bổ sung bảo mật và vận hành.",
  ]);
}

const md = `# Nguồn NotebookLM - HVHQ RAG Assistant v5

## Mục tiêu

Tạo bộ slide dự thi 40 slide, kết hợp mạch trình bày ngắn gọn với nội dung báo cáo kỹ thuật đầy đủ từ \`create-hvhq-rag-competition-slides.js\`. Bản v5 giữ ngôn ngữ trang trọng, tăng font chữ ở mức an toàn, tối ưu khoảng trống trên slide và đã nhúng speaker notes để hỗ trợ thuyết trình.

## Thông điệp cốt lõi

- AI nội bộ cho tri thức Học viện Hải quân.
- Hỏi bằng tiếng Việt, trả lời có nguồn, chạy offline trên CPU.
- Sản phẩm phù hợp môi trường bảo mật, không phụ thuộc cloud.
- Có bằng chứng chạy thật: UI, API, Knowledge Base, debug trace, monitoring, tests.
- Trình bày trung thực: nhấn vào phù hợp, khả thi, kiểm chứng; không phóng đại năng lực model.

## Cấu trúc deck v5 - 40 slide

### Main deck 30 slide

1. Cover: AI nội bộ, offline, citation, CPU-only.
2. Tóm tắt giá trị đề tài: An toàn, Tin cậy, Khả thi.
3. Nội dung báo cáo.
4. Bài toán thực tế: tri thức có sẵn nhưng khó khai thác.
5. Trước và sau khi áp dụng hệ thống.
6. Định vị sản phẩm trong môi trường nội bộ bảo mật.
7. Tổng quan giải pháp: UI, Knowledge Base, LLM local, citation.
8. Đối tượng sử dụng và phạm vi áp dụng.
9. Ba giá trị cốt lõi.
10. Mô hình áp dụng theo Knowledge Base.
11. Quy trình người dùng.
12. Kịch bản minh họa 6 bước.
13. Minh chứng giao diện có callout.
14. Chuỗi bằng chứng và debug trace.
15. Kiến trúc hệ thống 5 lớp.
16. RAG giải thích dễ hiểu.
17. RAG pipeline.
18. Knowledge Base pipeline.
19. Chuỗi năng lực tích hợp.
20. Ranh giới bảo mật LAN/offline.
21. Hiệu quả kinh tế.
22. Mức độ đáp ứng các tiêu chí đánh giá.
23. Kế hoạch thử nghiệm.
24. Ma trận rủi ro.
25. API và triển khai.
26. Monitoring/logging.
27. Minh chứng hiệu năng.
28. Khả năng mở rộng/Multi-KB.
29. Kế hoạch phát triển sau cuộc thi.
30. Kết luận.

### Phụ lục kỹ thuật 10 slide

31. Trang chuyển phần phụ lục kỹ thuật.
32. A1 Kiến trúc 5 tầng chi tiết.
33. A2 Pipeline Knowledge Base.
34. A3 Hybrid Search + Reranking.
35. A4 Semantic Router 5 pipeline.
36. A5 Cache 4 tầng.
37. A6 Model stack local.
38. A7 Chất lượng phần mềm và kiểm chứng.
39. A8 API và triển khai.
40. A9 Câu hỏi trao đổi nhanh.

## Prompt NotebookLM đề xuất

Hãy tạo bộ slide tiếng Việt chuyên nghiệp cho cuộc thi Sáng tạo KH&CN. Giữ văn phong trang trọng, trực tiếp, ngắn gọn. Mỗi slide có một thông điệp chính, không quá 4 cụm nội dung, có hình ảnh hoặc sơ đồ. Không đưa lời dẫn sân khấu hoặc ghi chú nội bộ lên mặt slide. Ưu tiên minh chứng từ hệ thống hiện có: ảnh UI, pipeline RAG, pipeline Knowledge Base, API, monitoring, debug trace, số liệu test và hiệu năng.

## Brief chi tiết theo cụm slide

### Cụm 1 - Mở vấn đề và định vị sản phẩm

- Slide 1 Cover: đặt sản phẩm ở trung tâm. Visual: logo Học viện, nền navy, 3 nhãn An toàn - Tin cậy - Khả thi.
- Slide 2 Tóm tắt giá trị đề tài: nêu 3 giá trị chính. Visual: 3 stat/card lớn, nhấn offline CPU, citation, triển khai nội bộ.
- Slide 3 Nội dung báo cáo: 4 phần: bài toán, cách hệ thống hoạt động, minh chứng sản phẩm, giá trị và triển khai.
- Slide 4 Bài toán thực tế: mô tả tri thức nằm trong nhiều văn bản, người dùng mất thời gian tra cứu, khó kiểm chứng nguồn.
- Slide 5 Trước và sau: so sánh tra cứu thủ công với hỏi đáp có căn cứ. Visual: bảng 2 cột hoặc mũi tên chuyển đổi.
- Slide 6 Định vị sản phẩm: nhấn phù hợp môi trường nội bộ bảo mật, không cần cloud, có thể chạy trong LAN.

### Cụm 2 - Sản phẩm và người dùng

- Slide 7 Tổng quan giải pháp: trình bày 4 thành phần: Web UI, Knowledge Base, LLM local, Citation.
- Slide 8 Đối tượng sử dụng: cán bộ quản lý, giảng viên, học viên, đơn vị chuyên môn. Visual: 4 card theo nhóm người dùng.
- Slide 9 Giá trị cốt lõi: nhanh hơn, tin cậy hơn, an toàn hơn. Visual: 3 card lớn và một câu kết luận ngắn.
- Slide 10 Mô hình áp dụng: mỗi đơn vị là một Knowledge Base riêng, dùng chung core hệ thống. Visual: workflow đơn vị -> chuẩn hóa -> build index -> sử dụng.
- Slide 11 Quy trình người dùng: chọn KB, nhập câu hỏi, nhận trả lời, kiểm chứng, theo dõi. Visual: pipeline ngang kèm 2 ảnh giao diện.

### Cụm 3 - Demo hệ thống hoạt động

- Slide 12 Kịch bản minh họa: 6 bước demo từ chọn KB đến kiểm chứng câu trả lời.
- Slide 13 Demo UI: dùng screenshot giao diện chat. Thêm callout vào khu vực chọn KB, câu hỏi, answer streaming, source cards.
- Slide 14 Chuỗi bằng chứng: trình bày evidence gồm query, retrieved passages, rerank score, generated answer, citations, trace JSON.
- Kịch bản demo nên dùng câu hỏi cụ thể: "Khi nào được miễn điều kiện ngoại ngữ? Trích nguồn giúp tôi."
- Khi demo, nhấn ba điểm: câu trả lời tiếng Việt, có nguồn đối chiếu, có debug trace để truy vết.

### Cụm 4 - Kiến trúc và pipeline

- Slide 15 Kiến trúc 5 lớp: UI, API, RAG Engine, Core Engine, Data/Index/Logs. Visual: sơ đồ tầng từ báo cáo.
- Slide 16 RAG dễ hiểu: chia thành Tìm, Chọn, Viết, Kiểm chứng để người không chuyên vẫn hiểu.
- Slide 17 RAG pipeline: Question -> Router -> Retrieve -> Rerank -> Generate -> Cite. Visual: các node nối mũi tên.
- Slide 18 Knowledge Base pipeline: tài liệu -> parse -> chunk -> embed -> index -> API. Visual: sơ đồ KB build và 3 card Legal chunking, Metadata, Rebuild KB.
- Slide 19 Chuỗi năng lực tích hợp: nhấn sáng tạo ở tích hợp đúng bài toán, không chỉ ở một thuật toán riêng lẻ.

### Cụm 5 - An toàn, giá trị và triển khai

- Slide 20 Bảo mật: offline, LAN, local model, local index, không phụ thuộc cloud. Visual: boundary diagram LAN.
- Slide 21 Hiệu quả kinh tế: tiết kiệm thời gian tra cứu, tái sử dụng tri thức, giảm phụ thuộc hạ tầng ngoài.
- Slide 22 Mức độ đáp ứng tiêu chí: tính mới, tính hiệu quả, khả năng áp dụng, mức hoàn thiện sản phẩm.
- Slide 23 Kế hoạch thử nghiệm: 4-6 tuần theo giai đoạn: chuẩn hóa KB, chạy pilot, đo hiệu quả, mở rộng.
- Slide 24 Ma trận rủi ro: nêu rủi ro trung thực và hướng xử lý: authentication, RBAC, rate limiting, audit log.
- Slide 25 API/deployment: trình bày các endpoint chính, standalone mode, Docker, yêu cầu phần cứng.
- Slide 26 Monitoring/logging: ảnh dashboard, metrics CPU/RAM/retrieval/LLM, trace export.
- Slide 27 Minh chứng hiệu năng: TTFT P50/P95, E2E time, token/s, cache hit; ghi rõ đây là số liệu đo trong điều kiện CPU/local.
- Slide 28 Khả năng mở rộng: Multi-KB, model thay thế, API-first, observability.
- Slide 29 Kế hoạch phát triển: 4 giai đoạn sau cuộc thi, từ pilot 4-6 tuần đến mở rộng nhiều KB.
- Slide 30 Kết luận: khép lại bằng ba giá trị An toàn - Tin cậy - Khả thi.

### Phụ lục kỹ thuật

- A1 Kiến trúc 5 tầng chi tiết: dùng khi cần giải thích module.
- A2 Pipeline Knowledge Base: dùng khi hỏi cách cập nhật tài liệu.
- A3 Hybrid Search + Reranking: giải thích vì sao kết hợp FAISS và BM25.
- A4 Semantic Router: 5 pipeline theo intent general/legal/technical/comparison/definition.
- A5 Cache 4 tầng: exact hash, semantic cache, embedding LRU, rerank LRU.
- A6 Model stack local: LLM GGUF, embedding, reranker, config.
- A7 Chất lượng phần mềm: tests, routes, DOMPurify, Docker, regression.
- A8 API/deployment: endpoint, install, Docker, hardware.
- A9 Câu hỏi trao đổi nhanh: dùng làm trang dự phòng khi trao đổi sâu.

## Visual checklist cho NotebookLM

- Bắt buộc có ít nhất 1 visual mỗi slide: screenshot, diagram, stat card, process flow, matrix hoặc icon card.
- Không dùng slide chỉ có bullet text.
- Hạn chế chữ: mỗi slide tối đa 1 câu headline, 3-4 ý phụ, 1 kết luận nhỏ nếu cần.
- Dùng palette navy/teal/gold/blue trên nền sáng để tạo cảm giác công nghệ nhưng trang trọng.
- Font an toàn: title lớn, card title rõ, body không quá nhỏ; nếu chữ dài thì chia card thay vì ép một dòng.
- Hình ảnh ưu tiên: UI thật, dashboard thật, sơ đồ pipeline thật, không dùng stock image chung chung.

## Nguyên tắc thiết kế v5

- Tăng font an toàn: title 27pt mặc định; body/card/stat tăng nhẹ 5-8%.
- Tận dụng khoảng trống bằng card lớn, stat lớn, workflow ngang, bảng ngắn.
- Dùng \`fit: shrink\` cho text dài để tránh overflow.
- Không đưa speaker notes lên mặt slide.
- Không dùng các cụm ghi chú nội bộ hoặc khẩu ngữ trên mặt slide.
- Main deck đủ trình bày; phụ lục chỉ dùng khi cần trao đổi kỹ thuật sâu.
- Speaker notes đã được nhúng trong PPTX; mỗi slide có 2-3 ý dẫn để người trình bày dễ đi đúng mạch.

## Hình ảnh dùng trong deck

| Hình | File |
|---|---|
| Logo | static/logo.png |
| Screenshot home dark | plans/reports/ui-test-260114-1951/01-home.png |
| Analytics dashboard | plans/reports/ui-test-260114-1951/02-analytics.png |
| Demo chat | baocaothuyetminh/_extracted_report/media/image4.png |
| Debug dashboard | baocaothuyetminh/_extracted_report/media/image6.png |
| Kiến trúc 5 tầng | baocaothuyetminh/_extracted_report/media/image2.png |
| KB build | baocaothuyetminh/_extracted_report/media/image3.png |
| Semantic router | baocaothuyetminh/_extracted_report/media/image7.png |

## Số liệu nên trình bày

- 88 route endpoints trong routes/.
- 497 test functions trong 33 test files.
- 2 KB hiện có: chucdanh, daotao.
- TTFT P50 khoảng 7,6s; P95 khoảng 18,4s theo báo cáo.
- E2E debug đơn giản khoảng 17,62s; phức tạp khoảng 38,20s.
- Token generation trình bày thận trọng: khoảng ~11-14 tok/s trên CPU.
- Cache hit ước tính 25-35%.
- Reranker top score 0.97-0.99 ở debug sessions.

## Mermaid diagram gợi ý

\`\`\`mermaid
flowchart LR
  User[Người dùng trong LAN] --> UI[Web UI]
  UI --> API[FastAPI]
  API --> RAG[RAG Engine]
  RAG --> Search[FAISS + BM25]
  Search --> Rerank[BGE Reranker]
  Rerank --> LLM[LLM local CPU]
  LLM --> Answer[Câu trả lời + citation]
\`\`\`

\`\`\`mermaid
flowchart LR
  Doc[Tài liệu nội bộ] --> Parse[Parse]
  Parse --> Chunk[Chunk theo Điều/Khoản/Điểm]
  Chunk --> Embed[Embedding tiếng Việt]
  Embed --> Index[FAISS + BM25 + metadata]
  Index --> KB[Knowledge Base truy vấn]
\`\`\`

\`\`\`mermaid
sequenceDiagram
  participant User as Người dùng
  participant UI as Web UI
  participant API as /ask/stream
  participant Search as Hybrid Search
  participant LLM as LLM local
  User->>UI: Hỏi bằng tiếng Việt
  UI->>API: POST câu hỏi + KB
  API->>Search: Tìm passage liên quan
  Search->>LLM: Context + prompt
  LLM-->>UI: Streaming answer
  API-->>UI: Sources + debug metadata
\`\`\`

## Demo script gợi ý

1. Mở giao diện web trong LAN.
2. Chọn Knowledge Base: chucdanh hoặc daotao.
3. Nhập câu hỏi: "Khi nào được miễn điều kiện ngoại ngữ? Trích nguồn giúp tôi."
4. Cho thấy streaming answer.
5. Chỉ rõ source card/citation.
6. Mở debug trace để chứng minh pipeline có truy vết.
7. Kết thúc bằng tiêu chí: an toàn, tin cậy, khả thi, nhân rộng.

## Lời dẫn ngắn

- "Sản phẩm không thay thế trách nhiệm kiểm tra văn bản; sản phẩm rút ngắn đường đi từ câu hỏi đến căn cứ."
- "Điểm khác biệt là câu trả lời có nguồn, có trace và chạy trong môi trường nội bộ."
- "Mỗi đơn vị có thể mở rộng bằng Knowledge Base riêng, không cần viết lại core hệ thống."
- "Rủi ro production đã được nêu rõ: authentication/RBAC/rate limiting/audit log là bước tiếp theo."

## Ưu tiên nếu thiếu thời gian

- 10 phút: slide 1-7, 12-15, 20-24, 30.
- 15 phút: thêm slide 8-11, 17-19, 25-29.
- Hỏi sâu kỹ thuật: dùng phụ lục 31-40.
`;

fs.writeFileSync(MD_OUT, md, "utf8");

(async () => {
  await pptx.writeFile({ fileName: PPTX_OUT });
  console.log(`Created PPTX: ${PPTX_OUT}`);
  console.log(`Created MD: ${MD_OUT}`);
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
