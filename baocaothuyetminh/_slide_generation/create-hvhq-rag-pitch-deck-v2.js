const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..");
const OUT_DIR = path.join(ROOT, "baocaothuyetminh");
const MEDIA_DIR = path.join(OUT_DIR, "_extracted_report", "media");
const UI_DIR = path.join(ROOT, "plans", "reports", "ui-test-260114-1951");

const PPTX_OUT = path.join(OUT_DIR, "hvhq-rag-pitch-deck-cuoc-thi-2026-v2.pptx");
const MD_OUT = path.join(OUT_DIR, "hvhq-rag-notebooklm-pitch-source-v2.md");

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
pptx.subject = "Pitch deck du thi Sang tao KHCN 2026 - HVHQ RAG Assistant";
pptx.title = "HVHQ RAG Assistant - Pitch deck cuoc thi 2026";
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
  slide.addText(appendix ? "HVHQ RAG Assistant | Appendix kỹ thuật" : "HVHQ RAG Assistant | Pitch deck dự thi Sáng tạo KH&CN 2026", {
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
      fontFace: "Calibri", fontSize: 8.6, bold: true, color: appendix ? C.blue : C.tealDark, margin: 0, fit: "shrink",
    });
  }
  s.addText(title, {
    x: 0.55, y: 0.68, w: 12.2, h: 0.56,
    fontFace: "Cambria", fontSize: 25, bold: true, color: C.navy, margin: 0, fit: "shrink",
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
    fontFace: "Cambria", fontSize: opts.titleSize || 15, bold: true,
    color: opts.titleColor || C.navy, margin: 0, fit: "shrink",
  });
  slide.addText(body, {
    x: x + 0.22,
    y: y + (h < 0.95 ? 0.48 : 0.68),
    w: w - 0.44,
    h: Math.max(0.14, h - (h < 0.95 ? 0.58 : 0.84)),
    fontFace: "Calibri", fontSize: opts.bodySize || 11.2,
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
    fontFace: "Cambria", fontSize: 25, bold: true, color, margin: 0, fit: "shrink",
  });
  slide.addText(label, {
    x: x + 0.16, y: y + 0.62, w: w - 0.32, h: 0.24,
    fontFace: "Calibri", fontSize: 10.2, bold: true, color: C.ink, margin: 0, fit: "shrink",
  });
  if (note) {
    slide.addText(note, {
      x: x + 0.16, y: y + 0.88, w: w - 0.32, h: 0.18,
      fontFace: "Calibri", fontSize: 8.4, color: C.muted, margin: 0, fit: "shrink",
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
    fontFace: "Calibri", fontSize: 13.5, bold: true, color: C.navy, align: "center", margin: 0, fit: "shrink",
  });
}

function arrow(slide, x, y, w, color = C.muted) {
  slide.addShape(pptx.ShapeType.line, { x, y, w, h: 0, line: { color, width: 1.2, endArrowType: "triangle" } });
}

function pill(slide, x, y, w, text, color) {
  slide.addShape(pptx.ShapeType.roundRect, { x, y, w, h: 0.34, rectRadius: 0.08, fill: { color }, line: { color } });
  slide.addText(text, {
    x: x + 0.06, y: y + 0.095, w: w - 0.12, h: 0.12,
    fontFace: "Calibri", fontSize: 8.6, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink",
  });
}

function source(slide, text) {
  slide.addText("Nguồn: " + text, {
    x: 0.75, y: 6.88, w: 11.85, h: 0.16,
    fontFace: "Calibri", fontSize: 7.5, italic: true, color: C.muted, align: "right", margin: 0,
  });
}

function step(slide, x, y, w, h, n, title, body, color) {
  slide.addShape(pptx.ShapeType.roundRect, {
    x, y, w, h, rectRadius: 0.08,
    fill: { color: C.white }, line: { color, width: 1.1 },
  });
  slide.addShape(pptx.ShapeType.ellipse, { x: x + 0.14, y: y + 0.16, w: 0.36, h: 0.36, fill: { color }, line: { color } });
  slide.addText(n, { x: x + 0.14, y: y + 0.225, w: 0.36, h: 0.12, fontSize: 8, bold: true, color: C.white, align: "center", margin: 0 });
  slide.addText(title, { x: x + 0.62, y: y + 0.14, w: w - 0.76, h: 0.24, fontFace: "Cambria", fontSize: 12, bold: true, color: C.navy, margin: 0, fit: "shrink" });
  slide.addText(body, { x: x + 0.22, y: y + 0.55, w: w - 0.44, h: h - 0.68, fontFace: "Calibri", fontSize: 9.6, color: C.ink, margin: 0.02, fit: "shrink", align: "center" });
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
  s.addText("Pitch deck v2 | 2026", { x: 7.55, y: 5.42, w: 5.25, h: 0.24, fontFace: "Calibri", fontSize: 10.5, color: "BFD7EA", align: "center", margin: 0 });
  s.addText(String(slideNo), { x: 12.1, y: 7.16, w: 0.6, h: 0.18, fontFace: "Calibri", fontSize: 9, color: "BFD7EA", align: "right", margin: 0 });
}

// 2 Executive thesis
{
  const s = base("Luận điểm thuyết trình trong 30 giây", "Executive summary");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.85, y: 1.45, w: 11.65, h: 1.15, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Sản phẩm biến kho tài liệu nội bộ thành trợ lý hỏi đáp có căn cứ, vận hành trong LAN, không phụ thuộc cloud.", { x: 1.2, y: 1.82, w: 10.95, h: 0.34, fontFace: "Cambria", fontSize: 20, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink" });
  card(s, 0.88, 3.1, 2.75, 1.7, "Đúng bài toán", "Tra cứu quy chế, chức danh, đào tạo, văn bản nội bộ bằng câu hỏi tiếng Việt tự nhiên.", { badge: "1", badgeColor: C.teal, shadow: true });
  card(s, 3.9, 3.1, 2.75, 1.7, "Đúng môi trường", "Offline/LAN, dữ liệu không rời máy chủ, phù hợp yêu cầu bảo mật.", { badge: "2", badgeColor: C.gold, shadow: true });
  card(s, 6.92, 3.1, 2.75, 1.7, "Đúng hạ tầng", "Chạy CPU-only; GPU là tùy chọn, không là điều kiện bắt buộc.", { badge: "3", badgeColor: C.blue, shadow: true });
  card(s, 9.94, 3.1, 2.55, 1.7, "Đúng hướng nhân rộng", "Mỗi đơn vị chỉ cần thay Knowledge Base và build index.", { badge: "4", badgeColor: C.green, shadow: true });
  band(s, "Thông điệp cần ban giám khảo nhớ: An toàn - Có nguồn - Khả thi triển khai.");
}

// 3 Pain
{
  const s = base("Vấn đề đau: tri thức có sẵn nhưng khó khai thác", "Problem");
  card(s, 0.82, 1.45, 3.55, 2.05, "Tài liệu phân tán", "Quy chế, nội quy, giáo trình, văn bản pháp quy nằm ở nhiều file và định dạng khác nhau.", { badge: "1", badgeColor: C.red, shadow: true });
  card(s, 4.88, 1.45, 3.55, 2.05, "Tìm kiếm thủ công chậm", "Ctrl+F phụ thuộc keyword chính xác, không hiểu câu hỏi tự nhiên, khó tổng hợp nhiều điều khoản.", { badge: "2", badgeColor: C.gold, shadow: true });
  card(s, 8.94, 1.45, 3.55, 2.05, "AI cloud không phù hợp", "Câu hỏi và tài liệu phải gửi ra server bên ngoài, không phù hợp môi trường tài liệu nội bộ/quân sự.", { badge: "3", badgeColor: C.blue, shadow: true });
  stat(s, 1.1, 4.55, 2.35, "15-30 phút", "tra cứu thủ công/lần", C.red, "theo báo cáo");
  stat(s, 4.1, 4.55, 2.35, "0 Internet", "yêu cầu vận hành", C.teal, "LAN/offline");
  stat(s, 7.1, 4.55, 2.35, "0 GPU", "điều kiện bắt buộc", C.gold, "CPU phổ thông");
  stat(s, 10.1, 4.55, 2.35, "Có nguồn", "điều kiện tin cậy", C.blue, "citation");
}

// 4 Before after
{
  const s = base("Before/After: thay đổi cách tra cứu tri thức", "Impact story");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.82, y: 1.55, w: 5.65, h: 4.35, rectRadius: 0.08, fill: { color: "FFF1F0" }, line: { color: "F3B0A7" } });
  s.addShape(pptx.ShapeType.roundRect, { x: 6.86, y: 1.55, w: 5.65, h: 4.35, rectRadius: 0.08, fill: { color: "E6FFFA" }, line: { color: C.teal } });
  s.addText("Trước", { x: 1.1, y: 1.88, w: 5.1, h: 0.35, fontFace: "Cambria", fontSize: 20, bold: true, color: C.red, align: "center", margin: 0 });
  s.addText("Sau", { x: 7.15, y: 1.88, w: 5.1, h: 0.35, fontFace: "Cambria", fontSize: 20, bold: true, color: C.tealDark, align: "center", margin: 0 });
  ["Mở nhiều file", "Tìm keyword", "Tự đọc, tự tổng hợp", "Khó chứng minh nguồn"].forEach((t, i) => {
    pill(s, 1.55, 2.65 + i * 0.55, 3.7, t, C.red);
  });
  ["Hỏi bằng tiếng Việt", "RAG tìm passage liên quan", "LLM tổng hợp câu trả lời", "Trả citation/source card"].forEach((t, i) => {
    pill(s, 7.58, 2.65 + i * 0.55, 3.7, t, C.teal);
  });
  arrow(s, 6.25, 3.7, 0.55, C.muted);
  band(s, "Giá trị không nằm ở việc thay người đọc tài liệu, mà ở việc rút ngắn đường đi từ câu hỏi đến căn cứ.");
}

// 5 Positioning
{
  const s = base("Định vị sản phẩm: phù hợp hơn, không phóng đại hơn", "Positioning");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.95, y: 1.5, w: 11.3, h: 4.2, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line } });
  s.addText("Mức phù hợp môi trường bảo mật", { x: 4.1, y: 5.25, w: 4.2, h: 0.2, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.muted, align: "center", margin: 0 });
  s.addText("Khả năng hiểu ngữ nghĩa tăng dần", { x: 1.75, y: 1.38, w: 2.8, h: 0.18, fontFace: "Calibri", fontSize: 9.6, bold: true, color: C.muted, margin: 0 });
  s.addShape(pptx.ShapeType.line, { x: 2.0, y: 5.0, w: 9.3, h: 0, line: { color: C.muted, width: 1, endArrowType: "triangle" } });
  s.addShape(pptx.ShapeType.line, { x: 2.0, y: 1.85, w: 0, h: 3.15, line: { color: C.muted, width: 1 } });
  card(s, 2.35, 3.92, 2.08, 0.98, "Ctrl+F", "Không hiểu ngữ nghĩa", { bodySize: 8.2, titleSize: 12, line: C.gold });
  card(s, 4.9, 2.62, 2.15, 0.92, "RAG GPU", "Tốt nhưng chi phí và hạ tầng cao", { bodySize: 8.2, titleSize: 12, line: C.blue });
  card(s, 3.4, 1.68, 2.35, 0.92, "Cloud AI", "Mạnh nhưng dữ liệu ra ngoài", { bodySize: 8.2, titleSize: 12, line: C.red });
  card(s, 8.4, 1.9, 2.65, 1.0, "HVHQ RAG", "Offline, CPU, tiếng Việt, có citation", { bodySize: 9.4, titleSize: 14, fill: "E6FFFA", line: C.teal, shadow: true });
  band(s, "Luận điểm trung thực: không phải model lớn nhất, mà là giải pháp phù hợp nhất với bài toán nội bộ.", 6.05, C.gold);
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
}

// 7 Demo storyboard
{
  const s = base("Demo nên kể như một câu chuyện 6 bước", "Demo storyline");
  const items = [
    ["Chọn KB", "`chucdanh` hoặc `daotao`"],
    ["Chọn model", "LLM và embedding local"],
    ["Nhập câu hỏi", "\"khi nào được miễn điều kiện ngoại ngữ?\""],
    ["Truy xuất", "router, cache, hybrid search, rerank"],
    ["Sinh trả lời", "streaming SSE từng token"],
    ["Kiểm chứng", "citation + source cards + debug trace"],
  ];
  items.forEach((it, i) => {
    const row = i < 3 ? 0 : 1;
    const col = i % 3;
    step(s, 0.78 + col * 4.08, 1.55 + row * 2.02, 3.55, 1.28, String(i + 1), it[0], it[1], [C.teal, C.gold, C.blue, C.violet, C.green, C.red][i]);
  });
  band(s, "Mục tiêu demo: ban giám khảo thấy hệ thống chạy thật và mỗi câu trả lời có đường kiểm chứng.", 6.0, C.gold);
}

// 8 Demo callouts
{
  const s = base("Demo trực quan: câu hỏi, câu trả lời, nguồn", "Demo proof");
  imageFit(s, img.chatDemo, 0.62, 1.35, 8.15, 4.65, { frame: true, shadow: true });
  [["1", 5.05, 2.55, "Câu hỏi tự nhiên"], ["2", 3.0, 3.23, "Câu trả lời theo Điều 7"], ["3", 5.35, 5.35, "Nguồn để kiểm chứng"]].forEach(([n, x, y, txt], i) => {
    const color = [C.blue, C.teal, C.green][i];
    s.addShape(pptx.ShapeType.ellipse, { x, y, w: 0.42, h: 0.42, fill: { color }, line: { color } });
    s.addText(n, { x, y: y + 0.08, w: 0.42, h: 0.12, fontFace: "Calibri", fontSize: 9, bold: true, color: C.white, align: "center", margin: 0 });
    arrow(s, x + 0.45, y + 0.21, 0.8, color);
    card(s, 9.15, 1.55 + i * 1.36, 3.1, 1.0, txt, i === 0 ? "Người dùng hỏi bằng ngôn ngữ tự nhiên, không cần nhớ keyword chính xác." : i === 1 ? "Hệ thống tổng hợp ngắn gọn, có căn cứ từ tài liệu." : "Source cards giúp cán bộ kiểm tra lại văn bản gốc.", { badge: n, badgeColor: color, bodySize: 9.5 });
  });
  source(s, "Hình 4 trong báo cáo thuyết minh; KB chucdanh");
}

// 9 Evidence chain
{
  const s = base("Bằng chứng chạy thật: không còn là hộp đen AI", "Evidence chain");
  const chain = [
    ["Question", "câu hỏi người dùng"],
    ["Retrieved passages", "đoạn tài liệu tìm được"],
    ["Prompt", "ngữ cảnh đưa vào LLM"],
    ["Answer", "câu trả lời streaming"],
    ["Citation", "nguồn kiểm chứng"],
  ];
  chain.forEach((c, i) => {
    const x = 0.75 + i * 2.45;
    card(s, x, 1.7, 2.05, 1.15, c[0], c[1], { badge: String(i + 1), badgeColor: [C.teal, C.gold, C.blue, C.violet, C.green][i], bodySize: 9.4 });
    if (i < chain.length - 1) arrow(s, x + 2.05, 2.25, 0.38, C.muted);
  });
  imageFit(s, img.debug, 0.88, 3.45, 5.6, 2.25, { frame: true, shadow: true });
  card(s, 6.9, 3.45, 2.55, 2.25, "Debug trace", "Ghi timestamp và duration từng bước: request_start, query_preprocessing, hybrid_search, rerank, llm_generation.", { badge: "D", badgeColor: C.teal, bodySize: 10.2 });
  card(s, 9.75, 3.45, 2.55, 2.25, "Export JSON", "Có dữ liệu để kiểm tra, replay, so sánh trước/sau tối ưu.", { badge: "J", badgeColor: C.gold, bodySize: 10.2 });
  source(s, "routes/debug.py; báo cáo thuyết minh");
}

// 10 Simple architecture
{
  const s = base("Kiến trúc đơn giản để giám khảo dễ nắm", "Architecture");
  const boxes = [
    ["Web UI", "chat, KB selector, streaming"],
    ["FastAPI", "ask, kbs, models, debug"],
    ["RAG Engine", "search, cache, router, validator"],
    ["Models + Index", "LLM, embedding, reranker, FAISS/BM25"],
  ];
  boxes.forEach((b, i) => {
    const x = 0.85 + i * 3.05;
    card(s, x, 2.0, 2.55, 1.35, b[0], b[1], { badge: String(i + 1), badgeColor: [C.teal, C.blue, C.gold, C.green][i], shadow: true });
    if (i < boxes.length - 1) arrow(s, x + 2.57, 2.68, 0.45, C.muted);
  });
  stat(s, 1.25, 4.35, 2.25, "88", "route endpoints", C.teal, "routes/");
  stat(s, 4.25, 4.35, 2.25, "497", "test functions", C.blue, "33 test files");
  stat(s, 7.25, 4.35, 2.25, "2 KB", "chucdanh, daotao", C.gold, "data/index");
  stat(s, 10.25, 4.35, 2.25, "Docker", "sẵn sàng đóng gói", C.green, "docker-compose");
  source(s, "README.md; routes/; tests/; data/; index/");
}

// 11 RAG in plain language
{
  const s = base("RAG giải thích bằng ngôn ngữ dễ hiểu", "How it works");
  const y = 1.65;
  card(s, 0.82, y, 2.7, 2.25, "1. Tìm", "Hệ thống đọc câu hỏi và tìm các đoạn tài liệu có liên quan trong KB nội bộ.", { badge: "1", badgeColor: C.teal, fill: "E6FFFA", shadow: true });
  card(s, 3.86, y, 2.7, 2.25, "2. Chọn", "Reranker chọn đoạn tốt nhất, loại đoạn nhiễu, giữ nguồn rõ ràng.", { badge: "2", badgeColor: C.gold, fill: "FFF7D6", shadow: true });
  card(s, 6.9, y, 2.7, 2.25, "3. Viết", "LLM local tổng hợp câu trả lời tiếng Việt từ đoạn đã chọn.", { badge: "3", badgeColor: C.blue, fill: "EAF2FF", shadow: true });
  card(s, 9.94, y, 2.45, 2.25, "4. Kiểm chứng", "Trả citation/source để người dùng đối chiếu văn bản gốc.", { badge: "4", badgeColor: C.green, fill: "ECFDF3", shadow: true });
  band(s, "Khác LLM thuần: hệ thống không dựa vào trí nhớ của model; nó tìm tài liệu trước rồi mới trả lời.", 4.75);
}

// 12 Innovation
{
  const s = base("Điểm sáng tạo nằm ở tích hợp đúng bài toán", "Innovation");
  const items = [
    ["RAG offline tiếng Việt", "LLM + embedding + reranker đều chạy local."],
    ["Legal chunking", "Giữ Điều/Khoản/Điểm để citation rõ."],
    ["Hybrid Search", "FAISS hiểu nghĩa, BM25 bắt keyword/số điều."],
    ["Semantic Router", "5 pipeline theo intent, không one-size-fits-all."],
    ["Response Validator", "Kiểm tra citation, format, hallucination risk."],
    ["Debug trace", "Theo dõi pipeline để kiểm chứng và tối ưu."],
  ];
  items.forEach((it, i) => {
    card(s, 0.72 + (i % 3) * 4.1, 1.48 + Math.floor(i / 3) * 1.92, 3.6, 1.38, it[0], it[1], { badge: String(i + 1), badgeColor: [C.teal, C.gold, C.blue, C.violet, C.green, C.red][i], bodySize: 10, shadow: true });
  });
  band(s, "Sáng tạo không phải ở việc dùng thuật ngữ mới, mà ở việc đóng gói thành sản phẩm chạy được trong môi trường thật.", 5.78, C.gold);
}

// 13 Security
{
  const s = base("An toàn thông tin: lợi thế cạnh tranh lớn nhất", "Security");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.92, y: 1.55, w: 4.4, h: 4.25, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Trong LAN nội bộ", { x: 1.2, y: 1.9, w: 3.85, h: 0.28, fontFace: "Cambria", fontSize: 18, bold: true, color: C.white, align: "center", margin: 0 });
  ["Tài liệu", "Index", "Model", "Logs", "Debug trace"].forEach((t, i) => pill(s, 1.55, 2.55 + i * 0.52, 3.1, t, [C.teal, C.blue, C.gold, C.green, C.violet][i]));
  s.addShape(pptx.ShapeType.roundRect, { x: 7.9, y: 1.55, w: 4.4, h: 4.25, rectRadius: 0.08, fill: { color: "FEE4E2" }, line: { color: C.red } });
  s.addText("Không phụ thuộc", { x: 8.2, y: 1.9, w: 3.85, h: 0.28, fontFace: "Cambria", fontSize: 18, bold: true, color: C.red, align: "center", margin: 0 });
  ["Cloud AI/API", "Internet", "API key bên ngoài", "Quota/billing", "Dữ liệu bên thứ ba"].forEach((t, i) => pill(s, 8.55, 2.55 + i * 0.52, 3.1, t, C.red));
  arrow(s, 5.65, 3.65, 1.85, C.red);
  s.addText("Không gửi dữ liệu", { x: 5.72, y: 3.25, w: 1.68, h: 0.2, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.red, align: "center", margin: 0 });
  band(s, "Minh bạch: authentication/RBAC/rate limiting là hạng mục cần hoàn thiện khi production diện rộng.", 6.05, C.gold);
}

// 14 Economics
{
  const s = base("Hiệu quả kinh tế: kiểm soát chi phí từ kiến trúc", "Economic value");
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
}

// 15 Criteria mapping
{
  const s = base("Đối chiếu trực tiếp với tiêu chí chấm giải", "Judging criteria");
  const rows = [
    ["Tính mới", "RAG tiếng Việt offline, CPU-only, có citation trong môi trường LAN."],
    ["Tính sáng tạo", "Legal chunking + hybrid search + semantic router + validator + debug trace."],
    ["Tính khả thi", "Đã có UI, API, model local, index, Docker, tests, dashboard."],
    ["Hiệu quả", "Giảm thời gian tra cứu, giảm phụ thuộc cloud/GPU, tăng kiểm chứng nguồn."],
    ["Nhân rộng", "Nhiều Knowledge Base độc lập; mỗi đơn vị thay dữ liệu, không viết lại core."],
  ];
  rows.forEach((r, i) => {
    const y = 1.42 + i * 0.9;
    s.addShape(pptx.ShapeType.roundRect, { x: 0.88, y, w: 11.55, h: 0.66, rectRadius: 0.06, fill: { color: i % 2 ? C.white : "EAF4F4" }, line: { color: C.line } });
    s.addText(r[0], { x: 1.18, y: y + 0.19, w: 2.1, h: 0.16, fontFace: "Cambria", fontSize: 12.5, bold: true, color: [C.teal, C.gold, C.blue, C.green, C.violet][i], margin: 0 });
    s.addText(r[1], { x: 3.45, y: y + 0.17, w: 8.5, h: 0.18, fontFace: "Calibri", fontSize: 11.2, color: C.ink, margin: 0, fit: "shrink" });
  });
  band(s, "Slide này nên dùng gần cuối để khóa thông điệp: sản phẩm đáp ứng đúng tiêu chí cuộc thi.", 6.1, C.gold);
}

// 16 Pilot plan
{
  const s = base("Đề xuất triển khai thử nghiệm sau cuộc thi", "Pilot plan");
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
}

// 17 Risks
{
  const s = base("Rủi ro còn lại và cách kiểm soát", "Honest risks");
  const risks = [
    ["Authentication chưa production", "Roadmap v2.6: API key/OAuth2/RBAC/rate limiting/audit log."],
    ["Latency CPU phụ thuộc câu hỏi", "Dùng cache, giới hạn context, có GPU tùy chọn khi cần tăng tốc."],
    ["Chất lượng phụ thuộc tài liệu", "Chuẩn hóa KB, chunk theo điều khoản, kiểm thử câu hỏi mẫu."],
    ["Hallucination vẫn có thể xảy ra", "Citation bắt buộc, Response Validator, source cards, cảnh báo kiểm tra nguồn."],
  ];
  risks.forEach((r, i) => card(s, 0.78 + (i % 2) * 6.0, 1.55 + Math.floor(i / 2) * 1.75, 5.45, 1.2, r[0], r[1], { badge: "!", badgeColor: [C.red, C.gold, C.blue, C.green][i], bodySize: 10.2, shadow: true }));
  band(s, "Thẳng thắn về rủi ro giúp tăng độ tin cậy: sản phẩm đã chạy được, nhưng production diện rộng cần khóa thêm bảo mật và vận hành.", 5.65, C.gold);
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
  s.addText("Xin trân trọng cảm ơn Ban giám khảo!", { x: 0.9, y: 5.85, w: 11.5, h: 0.35, fontFace: "Cambria", fontSize: 22, bold: true, color: C.gold, align: "center", margin: 0 });
  s.addText("Nhóm tác giả: Đại úy Bùi Thanh Xuân | Đại úy Nguyễn Thế Anh | Thiếu tá Hồ Thị Sương", { x: 0.9, y: 6.35, w: 11.5, h: 0.2, fontFace: "Calibri", fontSize: 10.5, color: "DDEBFF", align: "center", margin: 0 });
  s.addText(String(slideNo), { x: 12.1, y: 7.16, w: 0.6, h: 0.18, fontFace: "Calibri", fontSize: 9, color: "BFD7EA", align: "right", margin: 0 });
}

// Appendix separator
{
  const s = pptx.addSlide();
  slideNo += 1;
  s.background = { color: "F3F7FA" };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: H, fill: { color: "F3F7FA" } });
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.18, fill: { color: C.navy2 } });
  s.addText("APPENDIX KỸ THUẬT", { x: 0.9, y: 2.25, w: 11.5, h: 0.45, fontFace: "Calibri", fontSize: 16, bold: true, color: C.blue, align: "center", margin: 0 });
  s.addText("Dành cho phần hỏi sâu của ban giám khảo", { x: 0.9, y: 2.92, w: 11.5, h: 0.58, fontFace: "Cambria", fontSize: 30, bold: true, color: C.navy, align: "center", margin: 0, fit: "shrink" });
  s.addText("Kiến trúc chi tiết | Pipeline KB | Hybrid Search | Router | Cache | Model | API/Test | Q&A", { x: 1.2, y: 4.05, w: 10.9, h: 0.28, fontFace: "Calibri", fontSize: 12.2, color: C.muted, align: "center", margin: 0, fit: "shrink" });
  footer(s, true);
}

// A1 Architecture deep
{
  const s = base("A1. Kiến trúc 5 tầng chi tiết", "Appendix", true);
  imageFit(s, img.architecture, 0.7, 1.35, 11.95, 4.55, { frame: true, shadow: true });
  source(s, "Hình trích từ báo cáo thuyết minh; core/app_factory.py; routes/");
}

// A2 KB build
{
  const s = base("A2. Pipeline xây dựng Knowledge Base", "Appendix", true);
  imageFit(s, img.kbBuild, 0.7, 1.45, 12.0, 2.25, { frame: true, shadow: true });
  card(s, 0.82, 4.2, 2.8, 1.35, "Input", "PDF/DOCX/TXT trong `data/<kb>`", { badge: "1", badgeColor: C.teal });
  card(s, 3.85, 4.2, 2.8, 1.35, "Chunking", "Giữ Điều/Khoản/Điểm cho văn bản pháp luật.", { badge: "2", badgeColor: C.gold });
  card(s, 6.88, 4.2, 2.8, 1.35, "Index", "FAISS semantic + BM25 keyword + metadata.", { badge: "3", badgeColor: C.blue });
  card(s, 9.9, 4.2, 2.65, 1.35, "API", "`/kbs`, `/build-index`, upload tài liệu.", { badge: "4", badgeColor: C.green });
  source(s, "data/; index/; routes/knowledge_base.py");
}

// A3 Hybrid deep
{
  const s = base("A3. Hybrid Search + Reranking", "Appendix", true);
  step(s, 0.78, 1.65, 2.4, 1.4, "1", "FAISS", "semantic similarity", C.blue);
  step(s, 0.78, 3.45, 2.4, 1.4, "2", "BM25", "keyword / điều khoản", C.gold);
  step(s, 4.05, 2.55, 2.4, 1.4, "3", "RRF Fusion", "hợp nhất ứng viên", C.teal);
  step(s, 7.28, 2.55, 2.4, 1.4, "4", "BGE Reranker", "xếp hạng top passages", C.violet);
  step(s, 10.48, 2.55, 1.8, 1.4, "5", "Context", "nguồn tốt nhất", C.green);
  arrow(s, 3.2, 2.35, 0.75); arrow(s, 3.2, 4.15, 0.75); arrow(s, 6.45, 3.25, 0.78); arrow(s, 9.68, 3.25, 0.78);
  stat(s, 1.05, 5.35, 2.35, "0.85", "HYBRID_ALPHA", C.teal, "core/config_values.py");
  stat(s, 4.05, 5.35, 2.35, "0.5", "BM25_BOOST", C.gold, "cân bằng keyword");
  stat(s, 7.05, 5.35, 2.35, "15", "RERANKER_MAX_CANDIDATES", C.violet, "top candidates");
  stat(s, 10.05, 5.35, 2.35, "0.88", "CACHE_SEMANTIC_THRESHOLD", C.blue, "semantic cache");
}

// A4 Router
{
  const s = base("A4. Semantic Router 5 pipeline", "Appendix", true);
  imageFit(s, img.router, 0.8, 1.28, 7.5, 3.25, { frame: true, shadow: true });
  const rows = [
    ["general", "alpha=0.75, top_k=5"],
    ["legal", "alpha=0.70, top_k=8"],
    ["technical", "alpha=0.80, top_k=6"],
    ["comparison", "alpha=0.75, top_k=10"],
    ["definition", "alpha=0.85, top_k=4"],
  ];
  rows.forEach((r, i) => {
    pill(s, 8.8, 1.45 + i * 0.56, 1.55, r[0], [C.teal, C.gold, C.blue, C.violet, C.green][i]);
    s.addText(r[1], { x: 10.55, y: 1.55 + i * 0.56, w: 1.85, h: 0.12, fontFace: "Calibri", fontSize: 8.8, color: C.ink, margin: 0, fit: "shrink" });
  });
  band(s, "Router giúp hệ thống chọn cách tìm và cách trả lời phù hợp với loại câu hỏi.", 5.45);
  source(s, "config/intents.yaml; pipelines/");
}

// A5 Cache
{
  const s = base("A5. Cache 4 tầng", "Appendix", true);
  const layers = [
    ["Exact hash", "câu hỏi giống hệt"],
    ["Semantic cache", "cosine ≥ 0.88"],
    ["Embedding LRU", "20.000 entries"],
    ["Rerank LRU", "50.000 entries"],
  ];
  layers.forEach((l, i) => card(s, 0.82 + i * 3.05, 1.75, 2.55, 1.45, l[0], l[1], { badge: String(i + 1), badgeColor: [C.teal, C.blue, C.gold, C.violet][i], shadow: true }));
  stat(s, 1.15, 4.25, 2.55, "24h", "TTL", C.teal, "CACHE_TTL_SECONDS");
  stat(s, 4.25, 4.25, 2.55, "25-35%", "cache hit ước tính", C.blue, "báo cáo");
  stat(s, 7.35, 4.25, 2.55, "4", "parallel workers", C.gold, "search");
  band(s, "Cache tăng tốc câu hỏi lặp/tương đương, nhưng câu trả lời vẫn cần citation để kiểm chứng.", 5.9, C.gold);
  source(s, "core/cache.py; core/config_values.py");
}

// A6 Models
{
  const s = base("A6. Model stack local", "Appendix", true);
  card(s, 0.88, 1.55, 3.55, 2.05, "LLM", "vi-qwen2-1.5b-rag-q4_k_m\n~986 MB\nSinh câu trả lời tiếng Việt.", { badge: "1", badgeColor: C.teal, shadow: true });
  card(s, 4.9, 1.55, 3.55, 2.05, "Embedding", "vietnamese-bi-encoder\n~540 MB\nVector semantic cho FAISS.", { badge: "2", badgeColor: C.blue, shadow: true });
  card(s, 8.92, 1.55, 3.55, 2.05, "Reranker", "bge-reranker-v2-m3\n~2.1 GB\nCrossEncoder rerank passages.", { badge: "3", badgeColor: C.gold, shadow: true });
  stat(s, 1.15, 4.62, 2.5, "~3.6 GB", "tổng model chính", C.teal, "báo cáo");
  stat(s, 4.25, 4.62, 2.5, "GGUF", "LLM lượng tử hóa", C.gold, "Q4_K_M");
  stat(s, 7.35, 4.62, 2.5, "Config", "đổi model qua .env", C.blue, "v2.5.1 Gemma");
  source(s, "models/; docs/CHANGELOG.md; model_performance.json");
}

// A7 QA and tests
{
  const s = base("A7. Chất lượng phần mềm và kiểm chứng", "Appendix", true);
  stat(s, 0.95, 1.55, 2.25, "497", "test functions", C.blue, "33 files");
  stat(s, 3.65, 1.55, 2.25, "88", "route endpoints", C.teal, "routes/");
  stat(s, 6.35, 1.55, 2.25, "DOMPurify", "XSS protection", C.gold, "static/libs");
  stat(s, 9.05, 1.55, 2.25, "Docker", "deployment", C.green, "docker-compose");
  card(s, 0.95, 3.55, 3.5, 1.35, "Regression mới", "CHANGELOG ghi full pytest: 495 passed, 2 skipped; targeted: 75 passed, 1 skipped.", { badge: "T", badgeColor: C.blue });
  card(s, 4.95, 3.55, 3.5, 1.35, "Debug dashboard", "Trace từng bước pipeline, export JSON, phân tích bottleneck.", { badge: "D", badgeColor: C.teal });
  card(s, 8.95, 3.55, 3.35, 1.35, "Logging dashboard", "Theo dõi CPU/memory, retrieval, LLM generation, quality analysis.", { badge: "L", badgeColor: C.gold });
  source(s, "docs/CHANGELOG.md; tests/; routes/; static/");
}

// A8 API and deployment
{
  const s = base("A8. API và triển khai", "Appendix", true);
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
}

// A9 Judge Q&A
{
  const s = base("A9. Câu hỏi phản biện nhanh", "Appendix", true);
  const qa = [
    ["Dữ liệu có ra ngoài không?", "Không. Tài liệu, model, index và inference ở máy chủ nội bộ/LAN."],
    ["Không GPU có dùng được không?", "Có. Thiết kế CPU-only; GPU chỉ là tùy chọn tăng tốc."],
    ["Nếu tài liệu thay đổi?", "Upload/cập nhật KB và rebuild index, không cần re-train LLM."],
    ["Làm sao kiểm chứng câu trả lời?", "Citation/source cards và debug trace từng bước."],
    ["Rủi ro lớn nhất?", "Production diện rộng cần authentication/RBAC/rate limiting/audit log."],
  ];
  qa.forEach((q, i) => card(s, 0.78 + (i % 2) * 6.0, 1.38 + Math.floor(i / 2) * 1.5, 5.45, 1.05, q[0], q[1], { badge: "?", badgeColor: [C.teal, C.blue, C.gold, C.green, C.red][i], bodySize: 10.2 }));
}

const md = `# NotebookLM source - HVHQ RAG Pitch Deck v2

## Mục tiêu

Tạo deck thi giải theo cấu trúc **Main Pitch + Appendix kỹ thuật**.

Thông điệp cần giữ:

- AI nội bộ cho tri thức Học viện Hải quân.
- Hỏi bằng tiếng Việt, trả lời có nguồn, chạy offline trên CPU.
- Sản phẩm phù hợp môi trường bảo mật, không phụ thuộc cloud.

## Cấu trúc deck mới

### Main Pitch 18 slide

1. Cover: AI nội bộ, offline, citation, CPU-only.
2. Luận điểm 30 giây: kho tài liệu -> trợ lý hỏi đáp có căn cứ.
3. Vấn đề đau: tài liệu phân tán, Ctrl+F yếu, AI cloud không phù hợp.
4. Before/After: tra cứu thủ công -> hỏi đáp có nguồn.
5. Định vị: HVHQ RAG phù hợp hơn cloud AI/keyword/RAG GPU.
6. Giải pháp trong một hình: UI, KB, LLM local, citation.
7. Demo storyboard 6 bước.
8. Screenshot demo có callout.
9. Evidence chain: question -> passage -> prompt -> answer -> citation.
10. Kiến trúc đơn giản: Web UI -> FastAPI -> RAG Engine -> Models/Index.
11. RAG bằng ngôn ngữ dễ hiểu: tìm, chọn, viết, kiểm chứng.
12. Điểm sáng tạo: offline RAG, legal chunking, hybrid search, router, validator, debug.
13. Security: dữ liệu nằm trong LAN, không phụ thuộc cloud.
14. Economic value: không API cloud, không GPU bắt buộc.
15. Đối chiếu tiêu chí chấm giải.
16. Pilot plan 4-6 tuần.
17. Rủi ro và kiểm soát.
18. Kết luận: An toàn, Tin cậy, Khả thi.

### Appendix kỹ thuật 9 slide

19. Appendix separator.
20. A1 Kiến trúc 5 tầng chi tiết.
21. A2 Pipeline Knowledge Base.
22. A3 Hybrid Search + Reranking.
23. A4 Semantic Router.
24. A5 Cache 4 tầng.
25. A6 Model stack local.
26. A7 QA/tests/debug/logging.
27. A8 API và triển khai.
28. A9 Câu hỏi phản biện nhanh.

## Hình ảnh cần có

| Hình | File |
|---|---|
| Logo | static/logo.png |
| Screenshot home dark | plans/reports/ui-test-260114-1951/01-home.png |
| Demo chat | baocaothuyetminh/_extracted_report/media/image4.png |
| Debug dashboard | baocaothuyetminh/_extracted_report/media/image6.png |
| Kiến trúc 5 tầng | baocaothuyetminh/_extracted_report/media/image2.png |
| KB build | baocaothuyetminh/_extracted_report/media/image3.png |
| Semantic router | baocaothuyetminh/_extracted_report/media/image7.png |

## Số liệu nên dùng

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
  U[Người dùng trong LAN] --> UI[Web UI]
  UI --> API[FastAPI]
  API --> RAG[RAG Engine]
  RAG --> S[FAISS + BM25]
  S --> B[BGE Reranker]
  B --> L[LLM local CPU]
  L --> A[Câu trả lời + citation]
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
  API-->>UI: Sources + metadata
\`\`\`

## Lưu ý thuyết trình

- Main deck không sa vào tham số như HYBRID_ALPHA quá sớm.
- Dùng appendix khi ban giám khảo hỏi sâu.
- Không phóng đại: nói sản phẩm phù hợp hơn với môi trường nội bộ, không nói mạnh hơn cloud LLM.
- Minh bạch rủi ro: authentication/RBAC/rate limiting là hạng mục production tiếp theo.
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
