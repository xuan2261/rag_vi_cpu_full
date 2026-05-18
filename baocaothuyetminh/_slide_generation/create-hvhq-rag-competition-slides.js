const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..");
const OUT_DIR = path.join(ROOT, "baocaothuyetminh");
const MEDIA_DIR = path.join(OUT_DIR, "_extracted_report", "media");
const UI_DIR = path.join(ROOT, "plans", "reports", "ui-test-260114-1951");

const PPTX_OUT = path.join(OUT_DIR, "hvhq-rag-bao-cao-cuoc-thi-2026.pptx");
const MD_OUT = path.join(OUT_DIR, "hvhq-rag-notebooklm-slide-source.md");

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
pptx.author = "Nhóm tác giả HVHQ RAG";
pptx.company = "Học viện Hải quân";
pptx.subject = "Báo cáo dự thi Sáng tạo KH&CN - Chatbot AI nội bộ HVHQ";
pptx.title = "Chatbot AI nội bộ hỗ trợ tra cứu thông tin trên mạng LAN tại Học viện Hải quân";
pptx.lang = "vi-VN";
pptx.theme = {
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  lang: "vi-VN",
};
pptx.defineLayout({ name: "LAYOUT_WIDE", width: 13.333, height: 7.5 });

const C = {
  navy: "0B1F33",
  navy2: "102A43",
  ink: "1F2937",
  muted: "64748B",
  light: "F7FAFC",
  ice: "EAF4F4",
  line: "D8E3E7",
  teal: "1F8A83",
  teal2: "0F766E",
  gold: "D8A31A",
  amber: "F3C65A",
  red: "B42318",
  green: "2F855A",
  blue: "2563EB",
  violet: "6D5BD0",
  white: "FFFFFF",
};

const W = 13.333;
const H = 7.5;
let slideNo = 0;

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

function addImageFit(slide, file, x, y, w, h, opts = {}) {
  if (!exists(file)) {
    slide.addShape(pptx.ShapeType.roundRect, {
      x,
      y,
      w,
      h,
      rectRadius: 0.08,
      fill: { color: "F1F5F9" },
      line: { color: C.line, width: 1 },
    });
    slide.addText("Ảnh chưa có", {
      x,
      y: y + h / 2 - 0.12,
      w,
      h: 0.3,
      align: "center",
      fontFace: "Calibri",
      fontSize: 12,
      color: C.muted,
    });
    return;
  }
  const s = pngSize(file);
  const r = Math.min(w / s.w, h / s.h);
  const iw = s.w * r;
  const ih = s.h * r;
  const ix = x + (w - iw) / 2;
  const iy = y + (h - ih) / 2;
  if (opts.frame) {
    slide.addShape(pptx.ShapeType.roundRect, {
      x: x - 0.03,
      y: y - 0.03,
      w: w + 0.06,
      h: h + 0.06,
      rectRadius: 0.08,
      fill: { color: opts.frameColor || C.white },
      line: { color: opts.lineColor || C.line, width: 1 },
      shadow: opts.shadow ? { type: "outer", color: "000000", opacity: 0.12, blur: 1, angle: 45, distance: 1 } : undefined,
    });
  }
  slide.addImage({ path: file, x: ix, y: iy, w: iw, h: ih });
}

function addFooter(slide, label = "HVHQ RAG Assistant | Báo cáo dự thi Sáng tạo KH&CN 2026") {
  slide.addShape(pptx.ShapeType.line, {
    x: 0.55,
    y: 7.13,
    w: 12.25,
    h: 0,
    line: { color: C.line, width: 0.5 },
  });
  slide.addText(label, {
    x: 0.55,
    y: 7.18,
    w: 10.6,
    h: 0.18,
    fontFace: "Calibri",
    fontSize: 8.5,
    color: C.muted,
  });
  slide.addText(String(slideNo), {
    x: 12.15,
    y: 7.16,
    w: 0.6,
    h: 0.22,
    fontFace: "Calibri",
    fontSize: 9,
    color: C.muted,
    align: "right",
  });
}

function addHeader(slide, title, kicker = "") {
  slide.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.22, fill: { color: C.teal } });
  if (kicker) {
    slide.addText(kicker.toUpperCase(), {
      x: 0.58,
      y: 0.48,
      w: 2.7,
      h: 0.22,
      fontFace: "Calibri",
      fontSize: 8.5,
      bold: true,
      color: C.teal2,
      charSpace: 0,
    });
  }
  slide.addText(title, {
    x: 0.55,
    y: 0.68,
    w: 12.1,
    h: 0.48,
    fontFace: "Cambria",
    fontSize: 25,
    bold: true,
    color: C.navy,
    margin: 0,
    fit: "shrink",
  });
}

function addNotes(slide, note) {
  // Keep speaker notes in the NotebookLM Markdown instead of embedding many
  // notes slides. This maximizes compatibility with older PowerPoint builds.
  void slide;
  void note;
}

function slideBase(title, kicker) {
  const slide = pptx.addSlide();
  slideNo += 1;
  slide.background = { color: C.light };
  addHeader(slide, title, kicker);
  addFooter(slide);
  return slide;
}

function card(slide, x, y, w, h, title, body, options = {}) {
  const fill = options.fill || C.white;
  const line = options.line || C.line;
  slide.addShape(pptx.ShapeType.roundRect, {
    x,
    y,
    w,
    h,
    rectRadius: 0.08,
    fill: { color: fill },
    line: { color: line, width: 1 },
    shadow: options.shadow ? { type: "outer", color: "000000", opacity: 0.10, blur: 1, angle: 45, distance: 1 } : undefined,
  });
  if (options.badge) {
    slide.addShape(pptx.ShapeType.ellipse, { x: x + 0.18, y: y + 0.18, w: 0.42, h: 0.42, fill: { color: options.badgeColor || C.teal }, line: { color: options.badgeColor || C.teal } });
    slide.addText(options.badge, { x: x + 0.18, y: y + 0.255, w: 0.42, h: 0.18, align: "center", fontSize: 9.5, bold: true, color: C.white, margin: 0 });
  }
  slide.addText(title, {
    x: x + 0.22 + (options.badge ? 0.52 : 0),
    y: y + 0.18,
    w: w - 0.42 - (options.badge ? 0.52 : 0),
    h: 0.38,
    fontFace: "Cambria",
    fontSize: options.titleSize || 15,
    bold: true,
    color: options.titleColor || C.navy,
    margin: 0,
    fit: "shrink",
  });
  slide.addText(body, {
    x: x + 0.22,
    y: y + 0.68,
    w: w - 0.44,
    h: h - 0.86,
    fontFace: "Calibri",
    fontSize: options.bodySize || 11.5,
    color: options.bodyColor || C.ink,
    breakLine: false,
    fit: "shrink",
    margin: 0.02,
    valign: "top",
  });
}

function stat(slide, x, y, w, value, label, color = C.teal, note = "") {
  slide.addShape(pptx.ShapeType.roundRect, {
    x,
    y,
    w,
    h: 1.18,
    rectRadius: 0.08,
    fill: { color: C.white },
    line: { color: "DDE7EC", width: 1 },
  });
  slide.addText(value, { x: x + 0.15, y: y + 0.12, w: w - 0.3, h: 0.48, fontFace: "Cambria", fontSize: 25, bold: true, color, margin: 0, fit: "shrink" });
  slide.addText(label, { x: x + 0.15, y: y + 0.62, w: w - 0.3, h: 0.25, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.ink, margin: 0, fit: "shrink" });
  if (note) slide.addText(note, { x: x + 0.15, y: y + 0.88, w: w - 0.3, h: 0.22, fontFace: "Calibri", fontSize: 8.5, color: C.muted, margin: 0, fit: "shrink" });
}

function processStep(slide, x, y, w, h, n, title, sub, color = C.teal) {
  slide.addShape(pptx.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.08, fill: { color: C.white }, line: { color, width: 1.2 } });
  slide.addShape(pptx.ShapeType.ellipse, { x: x + 0.12, y: y + 0.15, w: 0.38, h: 0.38, fill: { color }, line: { color } });
  slide.addText(n, { x: x + 0.12, y: y + 0.225, w: 0.38, h: 0.14, align: "center", fontSize: 8.5, bold: true, color: C.white, margin: 0 });
  slide.addText(title, { x: x + 0.6, y: y + 0.13, w: w - 0.72, h: 0.22, fontFace: "Cambria", fontSize: 11.5, bold: true, color: C.navy, margin: 0, fit: "shrink" });
  slide.addText(sub, { x: x + 0.6, y: y + 0.42, w: w - 0.72, h: h - 0.52, fontFace: "Calibri", fontSize: 8.8, color: C.muted, margin: 0.02, fit: "shrink" });
}

function quoteBand(slide, text, y = 5.95) {
  slide.addShape(pptx.ShapeType.roundRect, { x: 0.75, y, w: 11.85, h: 0.68, rectRadius: 0.08, fill: { color: "FFF7D6" }, line: { color: "EAC44F", width: 1 } });
  slide.addText(text, { x: 0.98, y: y + 0.14, w: 11.38, h: 0.38, fontFace: "Calibri", fontSize: 14, bold: true, color: C.navy, align: "center", margin: 0, fit: "shrink" });
}

function addMiniSource(slide, source) {
  slide.addText("Nguồn: " + source, {
    x: 0.72,
    y: 6.88,
    w: 11.8,
    h: 0.16,
    fontFace: "Calibri",
    fontSize: 7.5,
    italic: true,
    color: C.muted,
    align: "right",
    margin: 0,
  });
}

// 1. Cover
{
  const s = pptx.addSlide();
  slideNo += 1;
  s.background = { color: C.navy };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: H, fill: { color: C.navy } });
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.18, fill: { color: C.gold } });
  addImageFit(s, img.logo, 0.62, 0.42, 0.78, 1.0);
  s.addText("HỌC VIỆN HẢI QUÂN", { x: 1.52, y: 0.46, w: 4.2, h: 0.28, fontFace: "Calibri", fontSize: 11, bold: true, color: "DDEBFF", margin: 0 });
  s.addText("SÁNG TẠO KH&CN CHO CÁN BỘ, GIẢNG VIÊN TRẺ VÀ HỌC VIÊN LẦN THỨ BA", {
    x: 1.52,
    y: 0.78,
    w: 7.4,
    h: 0.26,
    fontFace: "Calibri",
    fontSize: 8.5,
    color: "BFD7EA",
    margin: 0,
  });
  s.addText("Chatbot AI nội bộ hỗ trợ tra cứu\nthông tin trên mạng LAN", {
    x: 0.75,
    y: 1.55,
    w: 6.55,
    h: 1.16,
    fontFace: "Cambria",
    fontSize: 31,
    bold: true,
    color: C.white,
    breakLine: false,
    fit: "shrink",
    margin: 0,
  });
  s.addText("Giải pháp RAG tiếng Việt chạy offline trên CPU, phục vụ khai thác tri thức nội bộ Học viện Hải quân", {
    x: 0.78,
    y: 2.74,
    w: 6.9,
    h: 0.72,
    fontFace: "Calibri",
    fontSize: 15,
    color: "DDEBFF",
    margin: 0,
    fit: "shrink",
  });
  s.addShape(pptx.ShapeType.roundRect, { x: 0.78, y: 3.72, w: 5.95, h: 0.55, rectRadius: 0.08, fill: { color: "143B5D" }, line: { color: "305D7C" } });
  s.addText("Đại úy Bùi Thanh Xuân | Đại úy Nguyễn Thế Anh | Thiếu tá Hồ Thị Sương", {
    x: 0.98,
    y: 3.9,
    w: 5.55,
    h: 0.18,
    fontFace: "Calibri",
    fontSize: 9.5,
    color: C.white,
    align: "center",
    margin: 0,
    fit: "shrink",
  });
  stat(s, 0.78, 4.75, 1.75, "Offline", "Không gửi dữ liệu ra ngoài", C.gold);
  stat(s, 2.75, 4.75, 1.75, "CPU", "Không bắt buộc GPU", C.teal);
  stat(s, 4.72, 4.75, 1.75, "88", "API endpoints hiện có", "4AA3DF");
  addImageFit(s, img.chatDemo, 7.55, 1.25, 5.25, 4.1, { frame: true, frameColor: "143B5D", lineColor: "2A5574", shadow: true });
  s.addText("Bản báo cáo thuyết trình | 2026", { x: 7.55, y: 5.55, w: 5.25, h: 0.28, fontFace: "Calibri", fontSize: 11, color: "BFD7EA", align: "center", margin: 0 });
  s.addText("1", { x: 12.1, y: 7.16, w: 0.6, h: 0.2, fontFace: "Calibri", fontSize: 9, color: "BFD7EA", align: "right" });
  addNotes(s, "Mở đầu bằng thông điệp: đây không chỉ là chatbot, mà là nền tảng khai thác tri thức nội bộ an toàn, tiết kiệm, vận hành được ngay trong mạng LAN.");
}

// 2. Agenda
{
  const s = slideBase("Lộ trình trình bày", "Mở đầu");
  const items = [
    ["1", "Vấn đề thực tế", "Vì sao Học viện cần một công cụ hỏi đáp nội bộ, bảo mật, tiếng Việt tốt."],
    ["2", "Giải pháp đề xuất", "Kiến trúc RAG offline trên CPU, có trích dẫn nguồn và quản lý nhiều KB."],
    ["3", "Demo vận hành", "Từ tài liệu thô đến câu trả lời: build index, hỏi đáp, streaming, debug."],
    ["4", "Hiệu quả và nhân rộng", "Chỉ tiêu kỹ thuật, hiệu quả kinh tế, khả năng triển khai trong Quân chủng."],
  ];
  items.forEach((it, i) => card(s, 0.75 + i * 3.05, 1.75, 2.68, 3.35, it[1], it[2], { badge: it[0], badgeColor: [C.red, C.teal, C.blue, C.gold][i], bodySize: 12.4, shadow: true }));
  quoteBand(s, "Hệ thống Chatbot AI nội bộ giải quyết bài toán tra cứu thực tế, an toàn, hiệu quả và sẵn sàng triển khai.");
  addNotes(s, "Dẫn dắt ban giám khảo theo bốn cụm câu hỏi: cần thiết không, làm thế nào, đã chạy ra sao, giá trị nằm ở đâu.");
}

// 3. Problem
{
  const s = slideBase("Bài toán thực tế tại đơn vị", "Tính cấp thiết");
  card(s, 0.72, 1.52, 3.65, 2.05, "Kho tài liệu lớn và phân tán", "Quy chế, nội quy, giáo trình, văn bản pháp quy nằm ở nhiều định dạng PDF/DOCX/TXT. Tra cứu thủ công khó tổng hợp theo ngữ nghĩa.", { badge: "1", badgeColor: C.red, shadow: true });
  card(s, 4.82, 1.52, 3.65, 2.05, "Ctrl+F không hiểu câu hỏi", "Tìm keyword chỉ đúng khi người dùng nhớ đúng từ khóa. Câu hỏi tự nhiên như \"khi nào được miễn ngoại ngữ\" cần hiểu ngữ cảnh.", { badge: "2", badgeColor: C.gold, shadow: true });
  card(s, 8.92, 1.52, 3.65, 2.05, "AI thương mại không phù hợp bảo mật", "ChatGPT/Gemini/Claude phải gửi dữ liệu lên server ngoài. Điều này không phù hợp với tài liệu nội bộ và môi trường quân sự.", { badge: "3", badgeColor: C.blue, shadow: true });
  stat(s, 1.1, 4.42, 2.45, "15-30 phút", "tra cứu thủ công mỗi lần", C.red, "theo mô tả báo cáo");
  stat(s, 4.1, 4.42, 2.45, "0 Internet", "yêu cầu vận hành mục tiêu", C.teal, "LAN/offline");
  stat(s, 7.1, 4.42, 2.45, "0 GPU", "yêu cầu hạ tầng mục tiêu", C.gold, "CPU phổ thông");
  stat(s, 10.1, 4.42, 2.45, "Có nguồn", "mỗi câu trả lời cần trích dẫn", C.blue, "giảm hallucination");
  addNotes(s, "Nhấn mạnh: bài toán không phải chỉ là hỏi đáp, mà là tra cứu tri thức nội bộ trong điều kiện bảo mật và hạ tầng hạn chế.");
}


// 4. Alternatives gap
{
  const s = slideBase("Khoảng trống của các giải pháp hiện có", "So sánh");
  const cols = [
    ["Cloud AI", "Trả lời mạnh nhưng dữ liệu rời khỏi mạng nội bộ; phụ thuộc Internet, API key, chính sách nhà cung cấp.", C.red],
    ["Tìm kiếm keyword", "An toàn và rẻ, nhưng không hiểu ngữ nghĩa, không tổng hợp điều/khoản, không hội thoại.", C.gold],
    ["RAG GPU", "Có thể mạnh nhưng chi phí GPU và vận hành cao; khó nhân rộng tại đơn vị cơ sở.", C.blue],
    ["HVHQ RAG", "Offline, CPU-only, tiếng Việt, hybrid search + rerank, có citation và debug trace.", C.teal],
  ];
  cols.forEach((c, i) => card(s, 0.72 + i * 3.05, 1.52, 2.75, 3.55, c[0], c[1], { fill: i === 3 ? "E6FFFA" : C.white, line: c[2], badge: i === 3 ? "✓" : "!", badgeColor: c[2], titleColor: c[2], bodySize: 11.5, shadow: true }));
  s.addShape(pptx.ShapeType.roundRect, { x: 0.85, y: 5.58, w: 11.65, h: 0.74, rectRadius: 0.08, fill: { color: "E6FFFA" }, line: { color: C.teal } });
  s.addText("Định vị sản phẩm: chatbot AI nội bộ chuyên cho môi trường bảo mật, không cạnh tranh bằng quy mô model, mà bằng khả năng triển khai thực tế và kiểm soát nguồn tri thức.", {
    x: 1.08,
    y: 5.8,
    w: 11.2,
    h: 0.28,
    fontFace: "Calibri",
    fontSize: 13.2,
    bold: true,
    color: C.navy,
    align: "center",
    fit: "shrink",
  });
  addNotes(s, "Đây là slide định vị. Tránh nói sản phẩm mạnh hơn các LLM thương mại; nói sản phẩm phù hợp hơn với bài toán của Học viện.");
}

// 5. Solution overview
{
  const s = slideBase("Giải pháp: Chatbot AI HVHQ chạy trong mạng LAN", "Tổng quan sản phẩm");
  addImageFit(s, img.homeDark, 0.72, 1.42, 6.25, 3.55, { frame: true, shadow: true });
  card(s, 7.35, 1.48, 2.45, 1.55, "1. Hỏi bằng tiếng Việt", "Người dùng đặt câu hỏi tự nhiên qua trình duyệt trong mạng LAN.", { badge: "A", badgeColor: C.teal });
  card(s, 10.05, 1.48, 2.45, 1.55, "2. Tìm trong KB nội bộ", "Hệ thống truy xuất từ tài liệu được duyệt, không dùng dữ liệu ngoài.", { badge: "B", badgeColor: C.blue });
  card(s, 7.35, 3.35, 2.45, 1.55, "3. Sinh câu trả lời", "LLM local tổng hợp nội dung, ưu tiên tiếng Việt, streaming SSE.", { badge: "C", badgeColor: C.gold });
  card(s, 10.05, 3.35, 2.45, 1.55, "4. Trả nguồn trích dẫn", "Nguồn file, điều/khoản/trang giúp người dùng kiểm chứng.", { badge: "D", badgeColor: C.green });
  quoteBand(s, "Từ \"tìm tài liệu\" chuyển thành \"hỏi tri thức nội bộ có căn cứ\".", 5.62);
  addMiniSource(s, "README.md; báo cáo thuyết minh; static/index.html");
  addNotes(s, "Slide này giới thiệu trải nghiệm người dùng. Nêu rõ đây là web app nội bộ, không cần cài client phức tạp.");
}

// 6. Value proposition
{
  const s = slideBase("Ba giá trị cốt lõi của hệ thống Chatbot AI", "Giá trị mang lại");
  const y = 1.65;
  card(s, 0.85, y, 3.55, 3.65, "An toàn thông tin", "Mọi model, index, tài liệu và logs nằm trên máy chủ nội bộ. Không phụ thuộc cloud, không gửi nội dung ra ngoài mạng LAN.", { badge: "1", badgeColor: C.teal, fill: "E6FFFA", shadow: true });
  card(s, 4.88, y, 3.55, 3.65, "Hiệu quả khai thác tri thức", "RAG tìm đúng đoạn tài liệu, reranker chọn nguồn liên quan, câu trả lời có citation giúp kiểm chứng và giảm sai lệch.", { badge: "2", badgeColor: C.gold, fill: "FFF7D6", shadow: true });
  card(s, 8.9, y, 3.55, 3.65, "Chi phí triển khai thấp", "Chạy CPU, không cần GPU bắt buộc, không mất phí API hàng tháng; phù hợp triển khai nhiều đơn vị với KB riêng.", { badge: "3", badgeColor: C.blue, fill: "EAF2FF", shadow: true });
  // quoteBand removed (brainstorm P7: reduce repetition)
  addNotes(s, "Dùng slide này làm mạch xuyên suốt: mỗi phần sau đều chứng minh một trong ba giá trị này.");
}

// 7. Users and context
{
  const s = slideBase("Đối tượng sử dụng và phạm vi áp dụng", "Ứng dụng");
  const personas = [
    ["Cán bộ, giảng viên", "Tra cứu quy chế, tiêu chuẩn chức danh, văn bản pháp quy nội bộ."],
    ["Học viên", "Tự học, hỏi nội quy, quy chế đào tạo, câu hỏi ôn tập ngoài giờ."],
    ["Bộ phận hành chính", "Trả lời câu hỏi lặp lại về biểu mẫu, thủ tục, công văn."],
    ["Đơn vị kỹ thuật", "Tra cứu tài liệu kỹ thuật, hướng dẫn bảo trì, quy trình thao tác."],
  ];
  personas.forEach((p, i) => card(s, 0.75 + (i % 2) * 4.05, 1.52 + Math.floor(i / 2) * 2.05, 3.65, 1.55, p[0], p[1], { badge: String(i + 1), badgeColor: [C.teal, C.blue, C.gold, C.green][i], shadow: true }));
  s.addShape(pptx.ShapeType.roundRect, { x: 9.15, y: 1.62, w: 3.15, h: 3.8, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Mô hình triển khai", { x: 9.45, y: 1.92, w: 2.55, h: 0.35, fontFace: "Cambria", fontSize: 18, bold: true, color: C.white, align: "center", margin: 0 });
  ["Máy chủ nội bộ", "Mạng LAN", "Nhiều KB độc lập", "Trình duyệt web"].forEach((t, i) => {
    s.addShape(pptx.ShapeType.roundRect, { x: 9.55, y: 2.52 + i * 0.58, w: 2.35, h: 0.36, rectRadius: 0.06, fill: { color: ["143B5D", "1F8A83", "D8A31A", "2563EB"][i] }, line: { color: ["143B5D", "1F8A83", "D8A31A", "2563EB"][i] } });
    s.addText(t, { x: 9.7, y: 2.61 + i * 0.58, w: 2.05, h: 0.14, fontFace: "Calibri", fontSize: 9.2, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink" });
  });
  // quoteBand removed (brainstorm P7: reduce repetition)
  addNotes(s, "Nêu rõ khả năng nhân rộng: không phải xây lại hệ thống, chỉ thay knowledge base theo đơn vị/chuyên ngành.");
}

// 8. Architecture
{
  const s = slideBase("Kiến trúc hệ thống 5 tầng", "Kiến trúc");
  addImageFit(s, img.architecture, 0.7, 1.35, 11.95, 4.05, { frame: true, shadow: true });
  s.addShape(pptx.ShapeType.roundRect, { x: 0.95, y: 5.78, w: 11.45, h: 0.54, rectRadius: 0.08, fill: { color: "EAF4F4" }, line: { color: C.teal } });
  s.addText("Frontend static → FastAPI routes → Core Engine → Pipelines/Adapters → Models/Index/Data", {
    x: 1.15,
    y: 5.94,
    w: 11.05,
    h: 0.18,
    fontFace: "Calibri",
    fontSize: 12.3,
    bold: true,
    color: C.navy,
    align: "center",
    margin: 0,
    fit: "shrink",
  });
  addMiniSource(s, "Hình trích từ báo cáo thuyết minh; đối chiếu core/app_factory.py và routes/");
  addNotes(s, "Giải thích Separation of Concerns: route chỉ nhận request, Core Engine xử lý RAG, models và index tách riêng.");
}

// 9. RAG pipeline
{
  const s = slideBase("Pipeline hỏi đáp RAG: từ câu hỏi đến câu trả lời có nguồn", "Workflow");
  addImageFit(s, img.ragPipeline, 0.75, 1.45, 11.85, 2.95, { frame: true, shadow: true });
  const steps = [
    ["Validate + History", "kiểm tra input, lấy hội thoại"],
    ["Router + Cache", "chọn pipeline, cache hit trả nhanh"],
    ["Hybrid Search", "FAISS + BM25 song song"],
    ["Rerank + LLM", "BGE rerank, LLM sinh trả lời"],
    ["Citation", "trả nguồn và metadata"],
  ];
  steps.forEach((st, i) => processStep(s, 0.85 + i * 2.45, 4.9, 2.1, 0.82, String(i + 1), st[0], st[1], [C.teal, C.gold, C.blue, C.violet, C.green][i]));
  quoteBand(s, "Điểm khác biệt: hệ thống không trả lời bằng trí nhớ của LLM, mà trả lời sau khi đọc lại tài liệu nội bộ.", 6.02);
  addMiniSource(s, "README.md; docs/system-architecture.md; báo cáo thuyết minh");
  addNotes(s, "Nhấn mạnh Retrieval-Augmented Generation: tìm trước, đọc bằng LLM sau, có nguồn chứng minh.");
}

// 10. KB pipeline
{
  const s = slideBase("Xây dựng Knowledge Base: từ tài liệu thô đến index truy vấn", "Pipeline dữ liệu");
  addImageFit(s, img.kbBuild, 0.7, 1.48, 12.0, 2.2, { frame: true, shadow: true });
  card(s, 0.85, 4.18, 3.0, 1.45, "1. Nhận tài liệu", "Hỗ trợ PDF/DOCX/TXT. Hiện repo có KB `chucdanh` và `daotao`.", { badge: "1", badgeColor: C.teal });
  card(s, 4.0, 4.18, 3.0, 1.45, "2. Chunk thông minh", "Với văn bản pháp luật, giữ đơn vị Điều/Khoản/Điểm để trích dẫn chính xác.", { badge: "2", badgeColor: C.gold });
  card(s, 7.15, 4.18, 2.55, 1.45, "3. Tạo vector", "Embedding tiếng Việt tạo vector semantic; lưu FAISS.", { badge: "3", badgeColor: C.blue });
  card(s, 9.85, 4.18, 2.75, 1.45, "4. Lưu BM25", "Index keyword chạy song song với semantic search.", { badge: "4", badgeColor: C.green });
  addMiniSource(s, "data/; index/; core/chunking.py; báo cáo thuyết minh");
  addNotes(s, "Giải thích vì sao chunk theo điều khoản quan trọng: nếu cắt sai thì câu trả lời có thể thiếu căn cứ hoặc citation mơ hồ.");
}

// 11. Hybrid search
{
  const s = slideBase("Hybrid Search + BGE Reranking: tăng khả năng tìm đúng", "Kỹ thuật cốt lõi");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.85, y: 1.55, w: 2.45, h: 1.15, rectRadius: 0.08, fill: { color: "EAF2FF" }, line: { color: C.blue } });
  s.addText("FAISS\nsemantic search", { x: 1.05, y: 1.85, w: 2.05, h: 0.45, align: "center", fontFace: "Cambria", fontSize: 15, bold: true, color: C.blue, margin: 0, fit: "shrink" });
  s.addShape(pptx.ShapeType.roundRect, { x: 0.85, y: 3.05, w: 2.45, h: 1.15, rectRadius: 0.08, fill: { color: "FFF7D6" }, line: { color: C.gold } });
  s.addText("BM25\nkeyword search", { x: 1.05, y: 3.35, w: 2.05, h: 0.45, align: "center", fontFace: "Cambria", fontSize: 15, bold: true, color: "8A5A00", margin: 0, fit: "shrink" });
  s.addShape(pptx.ShapeType.roundRect, { x: 4.45, y: 2.18, w: 2.25, h: 1.18, rectRadius: 0.08, fill: { color: "E6FFFA" }, line: { color: C.teal } });
  s.addText("RRF Fusion\nhợp nhất ứng viên", { x: 4.62, y: 2.48, w: 1.9, h: 0.42, align: "center", fontFace: "Cambria", fontSize: 14, bold: true, color: C.teal2, margin: 0, fit: "shrink" });
  s.addShape(pptx.ShapeType.roundRect, { x: 7.72, y: 2.18, w: 2.25, h: 1.18, rectRadius: 0.08, fill: { color: "F1EDFF" }, line: { color: C.violet } });
  s.addText("BGE Reranker\nxếp hạng lại top-15", { x: 7.9, y: 2.47, w: 1.9, h: 0.43, align: "center", fontFace: "Cambria", fontSize: 13.5, bold: true, color: C.violet, margin: 0, fit: "shrink" });
  s.addShape(pptx.ShapeType.roundRect, { x: 10.75, y: 2.18, w: 1.88, h: 1.18, rectRadius: 0.08, fill: { color: "ECFDF3" }, line: { color: C.green } });
  s.addText("Context\ncó nguồn", { x: 10.95, y: 2.5, w: 1.48, h: 0.38, align: "center", fontFace: "Cambria", fontSize: 14, bold: true, color: C.green, margin: 0, fit: "shrink" });
  [
    [3.3, 2.12, 1.1],
    [3.3, 3.62, 1.1],
    [6.7, 2.77, 1.02],
    [9.97, 2.77, 0.76],
  ].forEach(([x, y, w]) => {
    s.addShape(pptx.ShapeType.line, { x, y, w, h: 0, line: { color: C.muted, width: 1.1, endArrowType: "triangle" } });
  });
  stat(s, 1.1, 5.08, 2.4, "0.85", "HYBRID_ALPHA mặc định", C.teal, "core/config_values.py");
  stat(s, 4.1, 5.08, 2.4, "0.5", "BM25_BOOST", C.gold, "cân bằng keyword");
  stat(s, 7.1, 5.08, 2.4, "15", "candidates qua reranker", C.violet, "RERANKER_MAX_CANDIDATES");
  stat(s, 10.1, 5.08, 2.4, "0.2", "ngưỡng min_score báo cáo", C.green, "lọc passage yếu");
  addNotes(s, "Nêu trực quan: semantic bắt ý nghĩa, BM25 bắt thuật ngữ/chữ số điều khoản, reranker là trọng tài cuối.");
}

// 12. Semantic router
{
  const s = slideBase("Semantic Router: không xử lý mọi câu hỏi bằng một công thức", "AI nâng cao");
  addImageFit(s, img.router, 0.9, 1.28, 7.65, 3.25, { frame: true, shadow: true });
  card(s, 9.0, 1.4, 3.0, 0.88, "Legal", "alpha=0.70, top_k=8, template pháp lý, ưu tiên citation chính xác.", { badge: "L", badgeColor: C.gold, bodySize: 9.5 });
  card(s, 9.0, 2.45, 3.0, 0.88, "Technical", "alpha=0.80, top_k=6, giải thích quy trình kỹ thuật từng bước.", { badge: "T", badgeColor: C.blue, bodySize: 9.5 });
  card(s, 9.0, 3.5, 3.0, 0.88, "Comparison", "top_k=10 để lấy đủ thông tin hai đối tượng cần so sánh.", { badge: "C", badgeColor: C.violet, bodySize: 9.5 });
  s.addShape(pptx.ShapeType.roundRect, { x: 0.95, y: 5.15, w: 11.35, h: 0.92, rectRadius: 0.08, fill: { color: "EAF4F4" }, line: { color: C.teal } });
  s.addText("Ví dụ: \"giảng viên chính cần điều kiện gì?\" → intent legal → LegalPipeline → lấy nhiều nguồn hơn, yêu cầu trích dẫn điều khoản rõ hơn.", {
    x: 1.18,
    y: 5.43,
    w: 10.9,
    h: 0.28,
    fontFace: "Calibri",
    fontSize: 13.2,
    bold: true,
    color: C.navy,
    align: "center",
    margin: 0,
    fit: "shrink",
  });
  addMiniSource(s, "core/semantic_router.py; config/intents.yaml; pipelines/");
  addNotes(s, "Nhấn mạnh đây là cách đưa domain knowledge vào pipeline mà không cần re-train model.");
}

// 13. Cache
{
  const s = slideBase("Cache 4 tầng: giảm độ trễ cho câu hỏi lặp lại", "Hiệu năng");
  const layers = [
    ["Exact hash", "Câu hỏi giống hệt", C.teal],
    ["Semantic cache", "Cosine ≥ 0.88", C.blue],
    ["Embedding LRU", "20.000 entries", C.gold],
    ["Rerank LRU", "50.000 entries", C.violet],
  ];
  layers.forEach((l, i) => {
    const x = 0.85 + i * 3.05;
    s.addShape(pptx.ShapeType.roundRect, { x, y: 2.0, w: 2.55, h: 1.25, rectRadius: 0.08, fill: { color: C.white }, line: { color: l[2], width: 1.2 }, shadow: { type: "outer", color: "000000", opacity: 0.08, blur: 1, angle: 45, distance: 1 } });
    s.addText(String(i + 1), { x: x + 0.14, y: 2.18, w: 0.32, h: 0.18, fontFace: "Calibri", fontSize: 9, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink", fill: { color: l[2] } });
    s.addShape(pptx.ShapeType.ellipse, { x: x + 0.15, y: 2.15, w: 0.32, h: 0.32, fill: { color: l[2] }, line: { color: l[2] } });
    s.addText(String(i + 1), { x: x + 0.15, y: 2.21, w: 0.32, h: 0.12, fontSize: 8, bold: true, color: C.white, align: "center", margin: 0 });
    s.addText(l[0], { x: x + 0.55, y: 2.15, w: 1.8, h: 0.25, fontFace: "Cambria", fontSize: 13.5, bold: true, color: l[2], margin: 0, fit: "shrink" });
    s.addText(l[1], { x: x + 0.25, y: 2.62, w: 2.05, h: 0.28, fontFace: "Calibri", fontSize: 10.5, color: C.ink, align: "center", margin: 0, fit: "shrink" });
  });
  stat(s, 1.05, 4.42, 2.55, "24h", "TTL cache", C.teal, "CACHE_TTL_SECONDS");
  stat(s, 4.05, 4.42, 2.55, "25-35%", "cache hit ước tính", C.blue, "báo cáo thuyết minh");
  stat(s, 7.05, 4.42, 2.55, "4 workers", "parallel search", C.gold, "ThreadPoolExecutor");
  stat(s, 10.05, 4.42, 2.55, "Nhanh hơn", "khi câu hỏi tương tự", C.green, "trả lại kết quả đã kiểm chứng");
  // quoteBand removed (brainstorm P7)
  addMiniSource(s, "core/cache.py; core/config_values.py; báo cáo thuyết minh");
  addNotes(s, "Giải thích cache semantic: nếu hỏi gần nghĩa, hệ thống có thể trả kết quả trước đó khi vượt threshold.");
}

// 14. Security
{
  const s = slideBase("Bảo mật được đặt từ kiến trúc, không phải bổ sung sau", "An toàn thông tin");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.95, y: 1.5, w: 4.0, h: 4.2, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Vùng mạng LAN nội bộ", { x: 1.25, y: 1.82, w: 3.4, h: 0.32, fontFace: "Cambria", fontSize: 17, bold: true, color: C.white, align: "center", margin: 0 });
  ["Tài liệu", "Index FAISS/BM25", "Model AI", "Logs & debug trace"].forEach((t, i) => {
    s.addShape(pptx.ShapeType.roundRect, { x: 1.35, y: 2.45 + i * 0.62, w: 3.2, h: 0.38, rectRadius: 0.06, fill: { color: ["143B5D", "1F8A83", "D8A31A", "2563EB"][i] }, line: { color: ["143B5D", "1F8A83", "D8A31A", "2563EB"][i] } });
    s.addText(t, { x: 1.52, y: 2.56 + i * 0.62, w: 2.86, h: 0.13, fontFace: "Calibri", fontSize: 9.2, color: C.white, bold: true, align: "center", margin: 0, fit: "shrink" });
  });
  s.addShape(pptx.ShapeType.line, { x: 5.25, y: 3.55, w: 2.0, h: 0, line: { color: C.red, width: 1.4, dash: "dash" } });
  s.addText("Không gửi dữ liệu", { x: 5.35, y: 3.18, w: 1.8, h: 0.22, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.red, align: "center", margin: 0 });
  s.addShape(pptx.ShapeType.roundRect, { x: 7.55, y: 1.5, w: 4.5, h: 4.2, rectRadius: 0.08, fill: { color: "FEE4E2" }, line: { color: C.red } });
  s.addText("Rủi ro bị loại bỏ", { x: 7.95, y: 1.82, w: 3.7, h: 0.32, fontFace: "Cambria", fontSize: 17, bold: true, color: C.red, align: "center", margin: 0 });
  ["API cloud nước ngoài", "Quota/billing ngoài kiểm soát", "Lộ API key", "Dữ liệu huấn luyện bên thứ ba"].forEach((t, i) => {
    s.addText("• " + t, { x: 8.0, y: 2.55 + i * 0.55, w: 3.55, h: 0.18, fontFace: "Calibri", fontSize: 12.3, color: C.ink, margin: 0, fit: "shrink" });
  });
  // quoteBand removed (brainstorm P7)
  addMiniSource(s, "README.md; docs/API_REFERENCE.md; báo cáo thuyết minh");
  addNotes(s, "Trả lời trước câu hỏi của giám khảo: hệ thống hiện chưa có authentication production; roadmap v2.6 bổ sung API key/OAuth/RBAC/rate limiting.");
}

// 15. Model stack
{
  const s = slideBase("Bộ model AI chạy local trên CPU", "Mô hình");
  const models = [
    ["LLM", "vi-qwen2-1.5b-rag-q4_k_m", "~986 MB", "Sinh câu trả lời tiếng Việt, tối ưu RAG"],
    ["Embedding", "vietnamese-bi-encoder", "~540 MB", "Vector 768 chiều cho semantic search"],
    ["Reranker", "bge-reranker-v2-m3", "~2.1 GB", "CrossEncoder xếp hạng lại passage"],
  ];
  models.forEach((m, i) => {
    card(s, 0.85 + i * 4.05, 1.55, 3.55, 2.55, m[0], `${m[1]}\n\nKích thước: ${m[2]}\nVai trò: ${m[3]}`, { badge: String(i + 1), badgeColor: [C.teal, C.blue, C.gold][i], bodySize: 11.5, shadow: true });
  });
  stat(s, 1.2, 4.72, 2.4, "~3.6 GB", "tổng model chính", C.teal, "theo báo cáo");
  stat(s, 4.2, 4.72, 2.4, "CPU-only", "GPU không bắt buộc", C.blue, "triển khai phổ thông");
  stat(s, 7.2, 4.72, 2.4, "GGUF", "LLM lượng tử hóa", C.gold, "Q4_K_M");
  stat(s, 10.2, 4.72, 2.4, "Config swap", "đổi model qua cấu hình", C.violet, "v2.5.1 hỗ trợ Gemma");
  addMiniSource(s, "models/; model_performance.json; docs/CHANGELOG.md");
  addNotes(s, "Nếu giám khảo hỏi vì sao model nhỏ: vì RAG dựa vào tài liệu, model chỉ tổng hợp, không phải nhớ toàn bộ tri thức.");
}

// 16. Engineering quality
{
  const s = slideBase("Không chỉ là prototype: codebase đã tổ chức theo chuẩn production", "Chất lượng kỹ thuật");
  stat(s, 0.9, 1.55, 2.45, "88", "route endpoints", C.teal, "rg trên routes/");
  stat(s, 3.9, 1.55, 2.45, "497", "test functions", C.blue, "33 test files");
  stat(s, 6.9, 1.55, 2.45, "47+", "Python modules", C.gold, "docs/codebase-summary");
  stat(s, 9.9, 1.55, 2.45, "Docker", "sẵn sàng đóng gói", C.green, "docker-compose");
  const bullets = [
    ["Dependency Injection", "RAGContext giữ service nặng, route không tự khởi tạo model."],
    ["Hot-reload prompt", "templates.yaml reload qua API, không cần restart server."],
    ["Debug trace", "ghi từng bước pipeline để phân tích lỗi và hiệu năng."],
    ["Offline libraries", "Chart.js, Marked, DOMPurify lưu local, không phụ thuộc CDN."],
  ];
  bullets.forEach((b, i) => card(s, 0.95 + (i % 2) * 5.9, 3.32 + Math.floor(i / 2) * 1.25, 5.35, 0.9, b[0], b[1], { badge: String(i + 1), badgeColor: [C.teal, C.blue, C.gold, C.green][i], bodySize: 9.8 }));
  addMiniSource(s, "docs/codebase-summary.md; docs/CHANGELOG.md; core/; routes/; tests/");
  addNotes(s, "Đây là slide tạo niềm tin: sản phẩm có kiểm thử, module rõ, có logging/debug, không phải code demo một file.");
}

// 17. Demo flow overview
{
  const s = slideBase("Demo hệ thống: 7 bước từ tài liệu đến câu trả lời", "Demo");
  const steps = [
    ["1", "Nạp tài liệu", "PDF/DOCX/TXT vào data/<kb>"],
    ["2", "Build index", "chunk, embedding, FAISS, BM25"],
    ["3", "Chọn KB", "người dùng chọn chucdanh/daotao"],
    ["4", "Đặt câu hỏi", "tiếng Việt tự nhiên"],
    ["5", "Truy xuất", "router, cache, hybrid search, rerank"],
    ["6", "Sinh trả lời", "LLM local streaming SSE"],
    ["7", "Kiểm chứng", "citation, source cards, debug trace"],
  ];
  steps.forEach((st, i) => {
    const row = i < 4 ? 0 : 1;
    const col = i < 4 ? i : i - 4;
    processStep(s, 0.75 + col * 3.05, 1.55 + row * 2.0, 2.55, 1.12, st[0], st[1], st[2], [C.teal, C.blue, C.gold, C.violet, C.green, C.red, C.navy2][i]);
  });
  addImageFit(s, img.chatDemo, 9.95, 3.5, 2.45, 1.75, { frame: true, shadow: true });
  // quoteBand removed (brainstorm P7)
  addNotes(s, "Slide này đặt kỳ vọng demo. Nếu trình diễn live bị chậm do CPU, có thể dùng screenshot và debug session đã ghi lại.");
}

// 18. Demo chat
{
  const s = slideBase("Demo 1: hỏi đáp văn bản chức danh với citation", "Demo trực quan");
  addImageFit(s, img.chatDemo, 0.65, 1.35, 8.15, 4.5, { frame: true, shadow: true });
  card(s, 9.1, 1.55, 3.0, 1.0, "Câu hỏi", "\"khi nào thì được miễn điều kiện ngoại ngữ?\"", { badge: "Q", badgeColor: C.blue, bodySize: 11.5 });
  card(s, 9.1, 2.75, 3.0, 1.35, "Hệ thống trả lời", "Tổng hợp các trường hợp miễn điều kiện, nêu rõ Điều 7 và liệt kê điều kiện cụ thể.", { badge: "A", badgeColor: C.teal, bodySize: 10.5 });
  card(s, 9.1, 4.35, 3.0, 1.2, "Kiểm chứng thông tin", "Người dùng dễ dàng đối chiếu câu trả lời với tài liệu gốc thông qua trích dẫn rõ ràng.", { badge: "✓", badgeColor: C.green, bodySize: 10.5 });
  addMiniSource(s, "Hình 4 trong báo cáo thuyết minh; KB chucdanh");
  addNotes(s, "Khi thuyết trình, đọc câu hỏi và chỉ vào phần citation/source cards. Không cần đọc hết câu trả lời trên màn hình.");
}

// 19. Demo trace
{
  const s = slideBase("Demo 2: Theo dõi và giám sát quá trình xử lý (Debug Trace)", "Minh bạch hệ thống");
  addImageFit(s, img.debug, 0.65, 1.35, 7.75, 4.35, { frame: true, shadow: true });
  card(s, 8.72, 1.52, 3.7, 1.05, "Trace từng bước", "request_start → query_preprocessing → hybrid_search → rerank → llm_generation.", { badge: "1", badgeColor: C.teal, bodySize: 10.5 });
  card(s, 8.72, 2.8, 3.7, 1.05, "Đo thời gian thật", "Mỗi bước có timestamp và duration, hỗ trợ tìm bottleneck CPU.", { badge: "2", badgeColor: C.gold, bodySize: 10.5 });
  card(s, 8.72, 4.08, 3.7, 1.05, "Có thể export JSON", "Debug session có thể lưu, replay, so sánh sau mỗi lần tối ưu.", { badge: "3", badgeColor: C.blue, bodySize: 10.5 });
  // quoteBand removed (brainstorm P7)
  addMiniSource(s, "Hình 6 trong báo cáo; routes/debug.py");
  addNotes(s, "Đây là điểm rất quan trọng cho ban giám khảo kỹ thuật: hệ thống không mơ hồ, có trace để kiểm chứng.");
}

// 20. Logging
{
  const s = slideBase("Monitoring và logging: nền tảng vận hành lâu dài", "Vận hành");
  addImageFit(s, img.logging, 0.75, 1.35, 7.8, 4.35, { frame: true, shadow: true });
  card(s, 8.9, 1.65, 3.35, 1.08, "Theo dõi tài nguyên", "CPU, memory, trạng thái hệ thống và thời điểm cập nhật.", { badge: "M", badgeColor: C.teal, bodySize: 10.5 });
  card(s, 8.9, 2.95, 3.35, 1.08, "Cấu hình logging", "Bật/tắt nhóm log: model loading, retrieval, LLM generation, quality analysis.", { badge: "L", badgeColor: C.gold, bodySize: 10.5 });
  card(s, 8.9, 4.25, 3.35, 1.08, "Xuất báo cáo", "Có nút export report để phục vụ kiểm tra và cải tiến định kỳ.", { badge: "R", badgeColor: C.blue, bodySize: 10.5 });
  addMiniSource(s, "Hình 5 trong báo cáo; routes/logging_metrics_routes.py");
  addNotes(s, "Nói rõ đây là điều kiện để triển khai production: phải biết hệ thống đang khỏe hay yếu, bước nào chậm, lỗi nào lặp lại.");
}

// 21. Performance
{
  const s = slideBase("Kết quả thử nghiệm: đo được, truy vết được", "Chỉ tiêu");
  stat(s, 0.85, 1.52, 2.35, "17.62s", "E2E câu hỏi đơn giản", C.teal, "debug session 2");
  stat(s, 3.45, 1.52, 2.35, "38.20s", "E2E câu hỏi phức tạp", C.blue, "debug session 1");
  stat(s, 6.05, 1.52, 2.35, "0.97-0.99", "top reranker score", C.gold, "passage liên quan nhất");
  stat(s, 8.65, 1.52, 2.35, "~11-14", "tokens/giây trên CPU", C.green, "chuẩn hóa từ debug");
  stat(s, 11.25, 1.52, 1.3, "0", "GPU bắt buộc", C.red, "CPU-only");
  const rows = [
    ["TTFT P50", "< 10 giây", "~7,6 giây"],
    ["TTFT P95", "< 20 giây", "~18,4 giây"],
    ["Cache hit", "> 30%", "25-35%"],
    ["Test tự động", "> 300", "497 test functions"],
    ["API endpoints", "> 50", "88 route endpoints"],
  ];
  s.addShape(pptx.ShapeType.roundRect, { x: 1.15, y: 3.35, w: 11.0, h: 2.3, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line } });
  s.addText("Chỉ tiêu", { x: 1.42, y: 3.62, w: 2.2, h: 0.22, fontFace: "Cambria", fontSize: 13, bold: true, color: C.navy, margin: 0 });
  s.addText("Mục tiêu", { x: 5.25, y: 3.62, w: 2.0, h: 0.22, fontFace: "Cambria", fontSize: 13, bold: true, color: C.navy, margin: 0 });
  s.addText("Kết quả dùng trong slide", { x: 8.0, y: 3.62, w: 3.4, h: 0.22, fontFace: "Cambria", fontSize: 13, bold: true, color: C.navy, margin: 0 });
  rows.forEach((r, i) => {
    const y = 4.03 + i * 0.32;
    s.addText(r[0], { x: 1.42, y, w: 3.1, h: 0.18, fontFace: "Calibri", fontSize: 10.2, color: C.ink, margin: 0 });
    s.addText(r[1], { x: 5.25, y, w: 2.1, h: 0.18, fontFace: "Calibri", fontSize: 10.2, color: C.muted, margin: 0 });
    s.addText(r[2], { x: 8.0, y, w: 3.6, h: 0.18, fontFace: "Calibri", fontSize: 10.2, bold: true, color: C.teal2, margin: 0 });
  });
  addMiniSource(s, "Báo cáo thuyết minh; core/config_values.py; routes/; tests/");
  addNotes(s, "Trình bày thận trọng: thời gian CPU phụ thuộc model, context, độ dài câu trả lời. Ưu điểm là đo được và không cần GPU.");
}


// 22. Innovations
{
  const s = slideBase("Điểm mới và sáng tạo của sản phẩm", "Sáng tạo");
  const items = [
    ["Offline RAG tiếng Việt", "Tích hợp LLM + embedding + reranker local, phù hợp môi trường bảo mật."],
    ["Legal chunking", "Giữ Điều/Khoản/Điểm làm đơn vị tri thức để citation rõ và đúng pháp lý."],
    ["Hybrid + rerank", "Kết hợp semantic, keyword, RRF và BGE cross-encoder cho tiếng Việt."],
    ["Semantic Router", "5 pipeline chuyên biệt theo intent, không dùng one-size-fits-all."],
    ["Response Validator", "Kiểm tra citation, format, hallucination risk và phản hồi bất thường."],
    ["Debug trace", "Ghi lại pipeline theo thời gian để phân tích và cải tiến liên tục."],
  ];
  items.forEach((it, i) => card(s, 0.75 + (i % 3) * 4.05, 1.5 + Math.floor(i / 3) * 2.1, 3.55, 1.55, it[0], it[1], { badge: String(i + 1), badgeColor: [C.teal, C.gold, C.blue, C.violet, C.green, C.red][i], shadow: true, bodySize: 10.3 }));
  quoteBand(s, "Sáng tạo nằm ở cách đóng gói các kỹ thuật RAG hiện đại thành một hệ thống nội bộ chạy được trên CPU.", 5.95);
  addMiniSource(s, "Báo cáo thuyết minh; core/chunking.py; core/response_validator.py; config/intents.yaml");
  addNotes(s, "Không cần nói sản phẩm phát minh toàn bộ RAG; nói điểm sáng tạo là tích hợp đúng bài toán quân sự, tiếng Việt, CPU, citation.");
}

// 23. Economic impact
{
  const s = slideBase("Hiệu quả kinh tế: giảm chi phí phụ thuộc cloud/GPU", "Tính hiệu quả");
  const compare = [
    ["Bản quyền AI/API", "500-2.000 USD/tháng", "0 đồng API"],
    ["GPU chuyên dụng", "3.000-15.000 USD/thiết bị", "Không bắt buộc"],
    ["Internet/cloud", "Cần duy trì ổn định", "LAN/offline"],
    ["Bảo mật bổ sung", "VPN, DLP, hợp đồng xử lý dữ liệu", "Dữ liệu không rời server"],
  ];
  s.addShape(pptx.ShapeType.roundRect, { x: 0.8, y: 1.48, w: 12.0, h: 3.35, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line } });
  s.addText("Khoản mục", { x: 1.05, y: 1.75, w: 2.2, h: 0.2, fontFace: "Cambria", fontSize: 12.5, bold: true, color: C.navy, margin: 0 });
  s.addText("Giải pháp thương mại", { x: 4.25, y: 1.75, w: 3.3, h: 0.2, fontFace: "Cambria", fontSize: 12.5, bold: true, color: C.red, margin: 0 });
  s.addText("Chatbot AI HVHQ", { x: 8.6, y: 1.75, w: 3.2, h: 0.2, fontFace: "Cambria", fontSize: 12.5, bold: true, color: C.teal2, margin: 0 });
  compare.forEach((r, i) => {
    const y = 2.22 + i * 0.55;
    s.addText(r[0], { x: 1.05, y, w: 2.6, h: 0.18, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.ink, margin: 0 });
    s.addText(r[1], { x: 4.25, y, w: 3.8, h: 0.18, fontFace: "Calibri", fontSize: 10.5, color: C.red, margin: 0, fit: "shrink" });
    s.addText(r[2], { x: 8.6, y, w: 3.45, h: 0.18, fontFace: "Calibri", fontSize: 10.5, bold: true, color: C.teal2, margin: 0, fit: "shrink" });
  });
  stat(s, 1.25, 5.25, 2.7, "15-30 triệu", "ước tính server CPU 8 lõi, RAM 32GB", C.teal, "báo cáo");
  stat(s, 4.55, 5.25, 2.7, "150-250W", "điện năng vận hành", C.gold, "báo cáo");
  stat(s, 7.85, 5.25, 2.7, "Không API", "không phí theo lượt hỏi", C.blue, "offline local");
  addMiniSource(s, "Bảng hiệu quả kinh tế trong báo cáo thuyết minh");
  addNotes(s, "Không cần khẳng định tiết kiệm tuyệt đối mọi trường hợp; nhấn mạnh cấu trúc chi phí dễ kiểm soát và phù hợp đơn vị.");
}

// 24. Feasibility
{
  const s = slideBase("Tính khả thi triển khai", "Triển khai");
  card(s, 0.85, 1.5, 3.55, 2.0, "Phương án 1: standalone", "Cài Python 3.10-3.11, pip install requirements, copy models, build index, chạy index_and_run.py.", { badge: "1", badgeColor: C.teal, shadow: true });
  card(s, 4.88, 1.5, 3.55, 2.0, "Phương án 2: Docker", "Dùng Dockerfile/docker-compose.yml để đóng gói thống nhất, dễ sao chép giữa các máy chủ.", { badge: "2", badgeColor: C.blue, shadow: true });
  card(s, 8.9, 1.5, 3.55, 2.0, "Điều kiện hạ tầng", "Tối thiểu 4 cores/16GB; khuyến nghị 8+ cores/32GB RAM; GPU chỉ là tùy chọn.", { badge: "3", badgeColor: C.gold, shadow: true });
  const tasks = [
    ["Chuẩn bị máy chủ", "CPU, RAM, SSD, LAN"],
    ["Cấu hình .env", "model paths, port, cache"],
    ["Nạp tài liệu", "data/<kb>"],
    ["Build index", "FAISS + BM25"],
    ["Bàn giao vận hành", "UI, API, logging"],
  ];
  tasks.forEach((t, i) => processStep(s, 0.85 + i * 2.42, 4.25, 2.0, 0.9, String(i + 1), t[0], t[1], [C.teal, C.blue, C.gold, C.violet, C.green][i]));
  addMiniSource(s, "README.md; docs/INSTALLATION.md; Dockerfile; docker-compose.yml");
  addNotes(s, "Nhấn mạnh thời gian setup báo cáo: 30-60 phút sau khi đã có model và dữ liệu.");
}

// 25. Scalability
{
  const s = slideBase("Khả năng phát triển và nhân rộng", "Mở rộng");
  s.addShape(pptx.ShapeType.roundRect, { x: 0.95, y: 1.42, w: 11.4, h: 1.05, rectRadius: 0.08, fill: { color: C.navy }, line: { color: C.navy } });
  s.addText("Một nền tảng RAG chung, nhiều knowledge base riêng", { x: 1.22, y: 1.72, w: 10.85, h: 0.28, fontFace: "Cambria", fontSize: 20, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink" });
  const kb = [
    ["HVHQ", "quy chế, chức danh, đào tạo"],
    ["Đơn vị kỹ thuật", "hướng dẫn bảo trì, sửa chữa"],
    ["Hành chính", "biểu mẫu, thủ tục, công văn"],
    ["Huấn luyện", "giáo án, quy trình, điều lệnh"],
  ];
  kb.forEach((k, i) => card(s, 0.9 + i * 3.05, 3.05, 2.65, 1.5, k[0], k[1], { badge: String(i + 1), badgeColor: [C.teal, C.blue, C.gold, C.green][i], shadow: true }));
  // quoteBand removed (brainstorm P7)
  addMiniSource(s, "Bảng đối tượng áp dụng trong báo cáo; data/; index/");
  addNotes(s, "Đây là điểm thuyết phục cấp quản lý: giá trị không chỉ cho một demo, mà là khung công nghệ có thể dùng lại.");
}

// 26. Roadmap
{
  const s = slideBase("Lộ trình sau cuộc thi", "Roadmap");
  const milestones = [
    ["v2.5.x", "Hoàn thiện chất lượng câu trả lời, chuẩn hóa citation, test stream regression.", "Hoàn thành"],
    ["v2.6", "Authentication, API key/OAuth2, rate limiting, audit log, RBAC.", "Planned"],
    ["v3.0", "GPU acceleration tùy chọn, multi-language, summarization/question generation.", "Planned"],
    ["Nhân rộng", "Đóng gói tài liệu vận hành, bộ KB mẫu, quy trình cập nhật tri thức.", "Đề xuất"],
  ];
  milestones.forEach((m, i) => {
    const x = 0.9 + i * 3.05;
    s.addShape(pptx.ShapeType.roundRect, { x, y: 1.65, w: 2.6, h: 3.65, rectRadius: 0.08, fill: { color: i === 0 ? "E6FFFA" : C.white }, line: { color: [C.teal, C.gold, C.blue, C.green][i], width: 1.2 } });
    s.addText(m[0], { x: x + 0.18, y: 1.92, w: 2.25, h: 0.35, fontFace: "Cambria", fontSize: 18, bold: true, color: [C.teal, C.gold, C.blue, C.green][i], align: "center", margin: 0, fit: "shrink" });
    s.addText(m[2], { x: x + 0.45, y: 2.42, w: 1.7, h: 0.28, fontFace: "Calibri", fontSize: 10, bold: true, color: C.white, align: "center", margin: 0, fit: "shrink", fill: { color: [C.teal, C.gold, C.blue, C.green][i] } });
    s.addText(m[1], { x: x + 0.22, y: 2.95, w: 2.18, h: 1.38, fontFace: "Calibri", fontSize: 10.5, color: C.ink, align: "center", margin: 0.02, fit: "shrink" });
  });
  // quoteBand removed (brainstorm P7)
  addMiniSource(s, "docs/project-roadmap.md; docs/CHANGELOG.md");
  addNotes(s, "Roadmap phải thẳng thắn: authentication/rate limiting là planned, chưa tuyên bố đã hoàn tất production security đầy đủ.");
}

// 27. Judge Q&A
{
  const s = slideBase("Giải đáp một số vấn đề kỹ thuật và vận hành", "Thảo luận mở rộng");
  const qa = [
    ["Dữ liệu có ra ngoài không?", "Không. Tài liệu, model, index và inference đều ở máy chủ nội bộ/LAN."],
    ["Không GPU thì có dùng được không?", "Có. Thử nghiệm dùng CPU; GPU chỉ là tùy chọn để tăng tốc ở roadmap."],
    ["Làm sao kiểm chứng câu trả lời?", "RAG trả citation/source; debug dashboard lưu trace từng bước."],
    ["Nếu tài liệu thay đổi?", "Upload/cập nhật KB và rebuild index; không cần re-train LLM."],
    ["Rủi ro hiện tại?", "Authentication/rate limiting là kế hoạch v2.6; khi production cần bật kiểm soát truy cập."],
  ];
  qa.forEach((q, i) => card(s, 0.75 + (i % 2) * 6.0, 1.4 + Math.floor(i / 2) * 1.55, 5.45, 1.05, q[0], q[1], { badge: "?", badgeColor: [C.teal, C.blue, C.gold, C.green, C.red][i], bodySize: 10.5 }));
  addNotes(s, "Slide này có thể dùng cuối phần trình bày hoặc để chuẩn bị trả lời. Điểm quan trọng là minh bạch phần đã làm và phần planned.");
}

// 28. Closing
{
  const s = pptx.addSlide();
  slideNo += 1;
  s.background = { color: C.navy };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: H, fill: { color: C.navy } });
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.18, fill: { color: C.gold } });
  addImageFit(s, img.logo, 0.78, 0.58, 0.72, 0.92);
  s.addText("Kết luận", { x: 1.7, y: 0.72, w: 2.5, h: 0.36, fontFace: "Calibri", fontSize: 14, bold: true, color: "BFD7EA", margin: 0 });
  s.addText("Chatbot AI HVHQ biến kho tài liệu nội bộ thành tri thức có thể hỏi, kiểm chứng và nhân rộng", {
    x: 0.85,
    y: 1.52,
    w: 11.6,
    h: 1.05,
    fontFace: "Cambria",
    fontSize: 32,
    bold: true,
    color: C.white,
    align: "center",
    margin: 0,
    fit: "shrink",
  });
  const takeaways = [
    ["An toàn", "Offline, LAN, dữ liệu không rời đơn vị"],
    ["Hiệu quả", "Tìm đúng, trả lời có citation, có debug trace"],
    ["Khả thi", "CPU-only, Docker/standalone, chi phí thấp"],
  ];
  takeaways.forEach((t, i) => {
    s.addShape(pptx.ShapeType.roundRect, { x: 1.15 + i * 3.8, y: 3.35, w: 3.15, h: 1.55, rectRadius: 0.08, fill: { color: ["143B5D", "1F8A83", "D8A31A"][i] }, line: { color: ["143B5D", "1F8A83", "D8A31A"][i] } });
    s.addText(t[0], { x: 1.35 + i * 3.8, y: 3.72, w: 2.75, h: 0.28, fontFace: "Cambria", fontSize: 18, bold: true, color: C.white, align: "center", margin: 0 });
    s.addText(t[1], { x: 1.35 + i * 3.8, y: 4.16, w: 2.75, h: 0.36, fontFace: "Calibri", fontSize: 11, color: "EAF4F4", align: "center", margin: 0, fit: "shrink" });
  });
  s.addText("Xin trân trọng cảm ơn Ban giám khảo!", {
    x: 0.9,
    y: 5.72,
    w: 11.5,
    h: 0.45,
    fontFace: "Cambria",
    fontSize: 22,
    bold: true,
    color: C.gold,
    align: "center",
    margin: 0,
  });
  s.addText("Nhóm tác giả: Đại úy Bùi Thanh Xuân | Đại úy Nguyễn Thế Anh | Thiếu tá Hồ Thị Sương", {
    x: 0.9,
    y: 6.32,
    w: 11.5,
    h: 0.24,
    fontFace: "Calibri",
    fontSize: 11,
    color: "DDEBFF",
    align: "center",
    margin: 0,
  });
  s.addText(String(slideNo), { x: 12.1, y: 7.16, w: 0.6, h: 0.2, fontFace: "Calibri", fontSize: 9, color: "BFD7EA", align: "right" });
  addNotes(s, "Kết thúc bằng ba từ khóa: an toàn, hiệu quả, khả thi. Đề nghị được pilot/nhân rộng trong môi trường phù hợp.");
}

const notebookMd = `# Nguồn nội dung tạo slide NotebookLM - Chatbot AI HVHQ

## 1. Mục tiêu deck

Tạo bộ slide tiếng Việt để tham gia cuộc thi **SÁNG TẠO KH&CN CHO CÁN BỘ, GIẢNG VIÊN TRẺ VÀ HỌC VIÊN LẦN THỨ BA**.

Sản phẩm: **Xây dựng phần mềm Chatbot AI nội bộ hỗ trợ tra cứu thông tin trên mạng LAN tại Học viện Hải quân**.

Thông điệp chính:

1. **An toàn:** toàn bộ hệ thống RAG chạy offline trong LAN, dữ liệu không rời máy chủ nội bộ.
2. **Hiệu quả:** hỏi đáp tiếng Việt dựa trên tài liệu nội bộ, có trích dẫn nguồn, giảm tra cứu thủ công.
3. **Khả thi:** CPU-only, không cần GPU bắt buộc, không mất phí API cloud, có Docker/standalone.
4. **Có thật và kiểm chứng được:** có UI, API, debug dashboard, logging dashboard, FAISS/BM25 index, model local, tests.

## 2. Nguồn đã dùng

- \`README.md\`: tổng quan dự án, tính năng, API, cấu trúc.
- \`baocaothuyetminh/BaoCaoThuyetMinh_HVHQ_RAG_Xuan_NoiDung_2026.docx\`: báo cáo thuyết minh chính.
- \`baocaothuyetminh/_extracted_report/media/\`: hình trích từ báo cáo.
- \`docs/system-architecture.md\`: kiến trúc hệ thống và luồng query.
- \`docs/codebase-summary.md\`: thống kê module, route, test.
- \`docs/project-roadmap.md\`: roadmap hiện tại.
- \`docs/CHANGELOG.md\`: thay đổi mới, test validation.
- \`core/config_values.py\`: cấu hình thực tế như PORT, HYBRID_ALPHA, CTX_LEN, MAX_TOKENS.
- \`routes/\`, \`tests/\`: đối chiếu route endpoints và test functions.

## 3. Hình ảnh cần đưa vào slide

| Hình | Đường dẫn | Dùng cho |
|---|---|---|
| Logo HVHQ | \`static/logo.png\` | Cover, closing |
| Pipeline RAG | \`baocaothuyetminh/_extracted_report/media/image1.png\` | Slide pipeline hỏi đáp |
| Kiến trúc 5 tầng | \`baocaothuyetminh/_extracted_report/media/image2.png\` | Slide kiến trúc |
| Build Knowledge Base | \`baocaothuyetminh/_extracted_report/media/image3.png\` | Slide pipeline dữ liệu |
| Chat demo có câu trả lời | \`baocaothuyetminh/_extracted_report/media/image4.png\` | Slide demo hỏi đáp |
| Logging dashboard | \`baocaothuyetminh/_extracted_report/media/image5.png\` | Slide monitoring |
| Enhanced RAG Debug Dashboard | \`baocaothuyetminh/_extracted_report/media/image6.png\` | Slide debug trace |
| Semantic Router | \`baocaothuyetminh/_extracted_report/media/image7.png\` | Slide router |
| UI dark theme | \`plans/reports/ui-test-260114-1951/01-home.png\` | Slide tổng quan sản phẩm |

## 4. Outline slide đề xuất

### Slide 1 - Cover

Tiêu đề: **Chatbot AI nội bộ hỗ trợ tra cứu thông tin trên mạng LAN**

Phụ đề: Giải pháp RAG tiếng Việt chạy offline trên CPU, phục vụ khai thác tri thức nội bộ Học viện Hải quân.

Tác giả: Đại úy Bùi Thanh Xuân; Đại úy Nguyễn Thế Anh; Thiếu tá Hồ Thị Sương.

Visual:

- Logo Học viện Hải quân.
- Screenshot giao diện hỏi đáp.
- 3 nhãn: Offline, CPU-only, có citation.

Speaker note:

> Chúng tôi trình bày một giải pháp AI nội bộ, không phụ thuộc cloud, chạy trên mạng LAN, dùng để biến kho tài liệu của Học viện thành một hệ thống hỏi đáp có nguồn kiểm chứng.

### Slide 2 - Lộ trình trình bày

4 phần:

1. Vấn đề thực tế.
2. Giải pháp đề xuất.
3. Demo vận hành.
4. Hiệu quả và nhân rộng.

Visual: 4 card ngang, mỗi card có số thứ tự.

### Slide 3 - Bài toán thực tế

Nội dung chính:

- Tài liệu nội bộ lớn, phân tán ở PDF/DOCX/TXT.
- Tra cứu thủ công bằng Ctrl+F không hiểu ngữ nghĩa.
- AI thương mại không phù hợp yêu cầu bảo mật.
- Nhiều câu hỏi nghiệp vụ lặp lại gây tải cho cán bộ phụ trách.

Số liệu nên nêu:

- Tra cứu thủ công có thể mất 15-30 phút/lần.
- Yêu cầu mục tiêu: không Internet, không GPU bắt buộc, có nguồn trích dẫn.

### Slide 4 - Khoảng trống giải pháp hiện có

So sánh:

| Phương án | Hạn chế |
|---|---|
| Cloud AI | dữ liệu rời mạng nội bộ, phụ thuộc Internet/API |
| Keyword search | không hiểu ngữ nghĩa, khó tổng hợp điều khoản |
| RAG dùng GPU | chi phí cao, khó nhân rộng |
| HVHQ RAG | offline, CPU, tiếng Việt, citation, debug trace |

Thông điệp:

> Sản phẩm không cạnh tranh bằng quy mô model; sản phẩm phù hợp hơn với bài toán bảo mật và hạ tầng của đơn vị.

### Slide 5 - Tổng quan giải pháp

Luồng người dùng:

1. Người dùng hỏi bằng tiếng Việt trong trình duyệt.
2. Hệ thống tìm trong knowledge base nội bộ.
3. LLM local sinh câu trả lời.
4. Câu trả lời đi kèm nguồn trích dẫn.

Visual: screenshot UI dark hoặc screenshot chat demo.

### Slide 6 - Ba giá trị cốt lõi

1. **An toàn thông tin:** dữ liệu, model, index, log nằm trên máy chủ nội bộ.
2. **Hiệu quả tri thức:** câu trả lời có citation, giảm hallucination.
3. **Chi phí thấp:** CPU-only, không API cloud, có thể nhân rộng.

### Slide 7 - Đối tượng sử dụng

Đối tượng:

- Cán bộ, giảng viên: tra cứu quy chế, tiêu chuẩn chức danh, văn bản pháp quy.
- Học viên: tự học, hỏi nội quy, quy chế đào tạo.
- Bộ phận hành chính: quy trình, biểu mẫu, thủ tục.
- Đơn vị kỹ thuật: tài liệu kỹ thuật, bảo trì, sửa chữa.

Visual: sơ đồ "máy chủ nội bộ → LAN → người dùng".

### Slide 8 - Kiến trúc hệ thống 5 tầng

Dùng hình: \`image2.png\`.

Giải thích:

- Frontend static: chat UI, analytics, debug dashboard, logging UI.
- FastAPI: 14 routes, hiện repo có 88 route endpoints.
- Core Engine: RAGConfig, RAGContext, Hybrid Search, Cache, Router, Prompt Manager, Conversation Memory, Validator.
- Models: vi-qwen2, vietnamese-bi-encoder, bge-reranker.
- Index/Data: FAISS, BM25, PDF/DOCX/TXT.

### Slide 9 - Pipeline hỏi đáp RAG

Dùng hình: \`image1.png\`.

Luồng:

1. Validate input và lấy lịch sử hội thoại.
2. Semantic Router chọn pipeline.
3. Cache 4 tầng kiểm tra câu hỏi tương đương.
4. Hybrid Search FAISS + BM25.
5. RRF fusion và BGE reranking.
6. Format context và render prompt.
7. LLM local sinh câu trả lời streaming.
8. Response Validator kiểm tra citation/hallucination risk.
9. Trả câu trả lời kèm nguồn.

Mermaid:

\`\`\`mermaid
flowchart LR
  Q[Câu hỏi] --> V[Validate + History]
  V --> R[Semantic Router]
  R --> C{Cache hit?}
  C -- Có --> A[Trả câu trả lời đã kiểm chứng]
  C -- Không --> H[Hybrid Search: FAISS + BM25]
  H --> F[RRF Fusion]
  F --> B[BGE Reranker]
  B --> P[Prompt Template]
  P --> L[LLM local CPU]
  L --> X[Response Validator]
  X --> O[Câu trả lời + citation]
\`\`\`

### Slide 10 - Pipeline xây dựng Knowledge Base

Dùng hình: \`image3.png\`.

Các bước:

1. Nạp PDF/DOCX/TXT vào \`data/<kb>\`.
2. Trích xuất text.
3. Chunk thông minh, đặc biệt theo Điều/Khoản/Điểm cho văn bản pháp luật.
4. Embedding bằng vietnamese-bi-encoder.
5. Lưu FAISS semantic index.
6. Lưu BM25 keyword index.
7. Metadata lưu nguồn file, trang, điều/khoản để citation.

### Slide 11 - Hybrid Search + Reranking

Giải thích:

- FAISS tìm theo ngữ nghĩa.
- BM25 tìm theo keyword, số điều/khoản, thuật ngữ chính xác.
- RRF Fusion hợp nhất ứng viên.
- BGE Reranker xếp hạng lại top candidates.

Thông số hiện tại:

- \`HYBRID_ALPHA=0.85\`.
- \`BM25_BOOST=0.5\`.
- \`RERANKER_MAX_CANDIDATES=15\`.
- \`CACHE_SEMANTIC_THRESHOLD=0.88\`.

### Slide 12 - Semantic Router

Dùng hình: \`image7.png\`.

5 intent/pipeline:

| Intent | Pipeline | Config |
|---|---|---|
| general | GeneralPipeline | alpha=0.75, top_k=5 |
| legal | LegalPipeline | alpha=0.70, top_k=8 |
| technical | TechnicalPipeline | alpha=0.80, top_k=6 |
| comparison | ComparisonPipeline | alpha=0.75, top_k=10 |
| definition | DefinitionPipeline | alpha=0.85, top_k=4 |

Ví dụ:

> "giảng viên chính cần điều kiện gì?" → legal → LegalPipeline → ưu tiên citation điều khoản.

### Slide 13 - Cache 4 tầng

4 tầng:

1. Exact hash cache.
2. Semantic cache với cosine similarity ≥ 0.88.
3. Embedding LRU cache: 20.000 entries.
4. Rerank LRU cache: 50.000 entries.

Giá trị:

- Câu hỏi lặp/tương đương có thể trả nhanh.
- Ước tính cache hit 25-35%.
- TTL 24 giờ.

### Slide 14 - Bảo mật by design

Thông điệp:

- Không gửi tài liệu/câu hỏi ra ngoài mạng LAN.
- Không phụ thuộc API cloud, không API key, không quota.
- Input validation/Pydantic và DOMPurify giúp giảm rủi ro XSS/prompt injection cơ bản.
- Lưu ý minh bạch: authentication/rate limiting/RBAC là roadmap v2.6, cần bổ sung khi triển khai production nhiều nhóm người dùng.

### Slide 15 - Bộ model AI local

| Thành phần | Model | Vai trò |
|---|---|---|
| LLM | vi-qwen2-1.5b-rag-q4_k_m | sinh câu trả lời tiếng Việt |
| Embedding | vietnamese-bi-encoder | tạo vector semantic |
| Reranker | bge-reranker-v2-m3 | xếp hạng lại passages |

Ghi chú:

- Tổng model chính khoảng 3,6GB theo báo cáo.
- Repo hiện có thêm các model tùy chọn như Gemma-4-E2B, Qwen3, Arcee-VyLinh.

### Slide 16 - Chất lượng kỹ thuật

Số liệu đối chiếu repo hiện tại:

- 88 route endpoints trong \`routes/\`.
- 497 test functions trong 33 test files.
- Core modules tách riêng: config, context, search, cache, router, prompt manager, conversation memory, response validator.
- Có Dockerfile và docker-compose.
- Có docs kỹ thuật đầy đủ.

### Slide 17 - Demo hệ thống 7 bước

Kịch bản demo:

1. Chọn knowledge base \`chucdanh\`.
2. Chọn LLM local và embedding model.
3. Bật streaming.
4. Nhập câu hỏi: "khi nào thì được miễn điều kiện ngoại ngữ?"
5. Hệ thống route vào pipeline phù hợp.
6. Tìm nguồn trong KB.
7. Trả câu trả lời kèm citation và source cards.

### Slide 18 - Demo hỏi đáp có citation

Dùng hình: \`image4.png\`.

Nội dung nói:

- Câu hỏi tự nhiên bằng tiếng Việt.
- Hệ thống trả lời theo Điều 7.
- Câu trả lời liệt kê các trường hợp miễn ngoại ngữ.
- Source cards phía dưới giúp kiểm chứng.

### Slide 19 - Demo debug trace

Dùng hình: \`image6.png\`.

Nội dung nói:

- Debug Dashboard hiển thị session success.
- Trace từng bước có timestamp.
- Có thể export JSON/raw data/formatted view.
- Giúp chứng minh pipeline chạy thật, không chỉ là ảnh demo.

### Slide 20 - Logging và monitoring

Dùng hình: \`image5.png\`.

Nội dung nói:

- Theo dõi CPU/memory.
- Bật/tắt nhóm log như retrieval performance, LLM generation, quality analysis.
- Export report để phục vụ vận hành lâu dài.

### Slide 21 - Kết quả thử nghiệm

Số liệu nên trình bày thận trọng:

- Debug session đơn giản: E2E khoảng 17,62s.
- Debug session phức tạp: E2E khoảng 38,20s.
- Reranker top score: 0.97-0.99 cho passages liên quan nhất.
- Token generation nên trình bày là khoảng **~11-14 tok/s trên CPU**. Lý do: báo cáo có chỗ ghi 141/144 tok/s, nhưng tính từ tokens/time trong bảng debug thì khoảng 11 tok/s; text báo cáo và README dùng khoảng ~14 tok/s.
- Cache hit ước tính: 25-35%.
- TTFT P50 khoảng 7,6s, P95 khoảng 18,4s theo báo cáo.

### Slide 22 - Điểm mới sáng tạo

6 điểm:

1. RAG tiếng Việt offline, CPU-only.
2. Chunking văn bản pháp luật theo Điều/Khoản/Điểm.
3. Hybrid Search + RRF + BGE Reranking.
4. Semantic Router 5 pipeline.
5. Prompt Templates hot-reload.
6. Response Validator + Debug Trace.

### Slide 23 - Hiệu quả kinh tế

So sánh:

| Khoản mục | Giải pháp cloud/GPU | Chatbot AI HVHQ |
|---|---|---|
| API AI | 500-2.000 USD/tháng | 0 đồng API |
| GPU | 3.000-15.000 USD/thiết bị | không bắt buộc |
| Internet | cần ổn định | không cần Internet |
| Bảo mật dữ liệu | cần giải pháp bổ sung | offline từ kiến trúc |

Thông điệp:

> Chi phí chính là phần cứng CPU/RAM một lần và nhân lực cập nhật KB; không có chi phí theo lượt hỏi.

### Slide 24 - Tính khả thi triển khai

2 phương án:

- Standalone: Python 3.10-3.11, \`pip install -r requirements.txt\`, copy model, build index, chạy server.
- Docker: \`docker-compose up -d\`.

Yêu cầu:

- Tối thiểu 4 cores/16GB RAM.
- Khuyến nghị 8+ cores/32GB RAM.
- SSD 50GB+ nếu nhiều KB và logs.
- LAN nội bộ cho nhiều người dùng.

### Slide 25 - Nhân rộng

Ý tưởng:

- Học viện: quy chế, chức danh, đào tạo.
- Đơn vị kỹ thuật: tài liệu bảo trì, sửa chữa.
- Hành chính: biểu mẫu, công văn, thủ tục.
- Huấn luyện: giáo án, quy trình, điều lệnh.

Thông điệp:

> Nhân rộng bằng cách thay knowledge base, không cần viết lại core code.

### Slide 26 - Roadmap

Hiện trạng:

- v2.5.x đã hoàn thiện chất lượng câu trả lời, citation, stream regression.

Kế hoạch:

- v2.6: API key/OAuth2, rate limiting, audit log, RBAC.
- v3.0: GPU acceleration tùy chọn, multi-language, summarization/question generation.
- Pilot: chọn một đơn vị/KB mẫu để vận hành 4-6 tuần, đo số lượt hỏi, thời gian tiết kiệm, câu hỏi thường gặp.

### Slide 27 - Câu hỏi ban giám khảo có thể đặt

1. Dữ liệu có ra ngoài không?  
   Trả lời: Không, toàn bộ pipeline nằm trong LAN/máy chủ nội bộ.

2. Không GPU thì có dùng được không?  
   Trả lời: Có, hệ thống thiết kế CPU-only; GPU là tùy chọn tăng tốc.

3. Làm sao kiểm chứng câu trả lời?  
   Trả lời: Có source citation và debug trace.

4. Nếu tài liệu thay đổi?  
   Trả lời: Cập nhật KB và rebuild index, không cần re-train LLM.

5. Rủi ro hiện tại?  
   Trả lời: Authentication/rate limiting/RBAC cần bổ sung ở v2.6 trước khi production diện rộng.

### Slide 28 - Kết luận

3 takeaways:

- **An toàn:** offline, LAN, dữ liệu không rời đơn vị.
- **Hiệu quả:** hỏi đáp có citation, giảm tra cứu thủ công.
- **Khả thi:** CPU-only, chi phí thấp, có thể nhân rộng.

Câu kết:

> Chatbot AI HVHQ biến kho tài liệu nội bộ thành tri thức có thể hỏi, kiểm chứng và nhân rộng.

## 5. Mermaid diagram bổ sung cho NotebookLM

### Kiến trúc tổng thể

\`\`\`mermaid
flowchart TB
  U[Người dùng trong LAN] --> F[Frontend static: Chat UI, Analytics, Debug, Logging]
  F --> API[FastAPI routes: ask, kbs, models, debug, analytics, api/v1]
  API --> C[Core Engine: RAGContext, Search, Cache, Router, Prompt, Validator]
  C --> P[Pipelines: general, legal, technical, comparison, definition]
  C --> M[Local Models: LLM, Embedding, Reranker]
  C --> I[Index: FAISS semantic + BM25 keyword + metadata]
  I --> D[Data: PDF, DOCX, TXT trong knowledge base]
\`\`\`

### Demo vận hành

\`\`\`mermaid
sequenceDiagram
  participant User as Người dùng
  participant UI as Web UI
  participant API as FastAPI /ask/stream
  participant R as Semantic Router
  participant S as Hybrid Search
  participant B as BGE Reranker
  participant L as LLM local
  participant V as Response Validator
  User->>UI: Nhập câu hỏi tiếng Việt
  UI->>API: POST /ask/stream
  API->>R: Classify intent
  R->>S: Chọn pipeline + search config
  S->>S: FAISS + BM25 + RRF
  S->>B: Rerank passages
  B->>L: Context + prompt template
  L-->>UI: Streaming tokens
  L->>V: Validate answer/citation
  V-->>UI: Answer + sources + metadata
\`\`\`

## 6. Lưu ý khi NotebookLM tự tạo slide

- Không dùng slide thuần text. Mỗi slide cần có ít nhất một visual: screenshot, sơ đồ, bảng, stat card, timeline hoặc process flow.
- Không phóng đại số liệu tốc độ. Dùng dải **~11-14 tok/s** cho token generation CPU.
- Với security, nói rõ hiện trạng: offline là điểm mạnh; authentication/rate limiting/RBAC là roadmap v2.6.
- Với performance, phân biệt TTFT, E2E, reranker time, LLM time. Không gom tất cả thành một con số.
- Giữ thuật ngữ English kỹ thuật: RAG, FAISS, BM25, Reranker, Semantic Router, Prompt Template, Response Validator, Knowledge Base, Docker, API.
- Phong cách trình bày nên trang trọng, kỹ thuật, phù hợp ban giám khảo: navy/teal/gold, nhiều sơ đồ và số liệu kiểm chứng.
`;

fs.writeFileSync(MD_OUT, notebookMd, "utf8");

(async () => {
  await pptx.writeFile({ fileName: PPTX_OUT });
  console.log(`Created PPTX: ${PPTX_OUT}`);
  console.log(`Created MD: ${MD_OUT}`);
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
