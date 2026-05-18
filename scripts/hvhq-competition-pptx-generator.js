// ============================================================
// Chatbot AI HVHQ - Slide Generation Script v2 (Expanded)
// Cuộc thi Sáng tạo KH&CN lần thứ 3 năm 2026
// Phiên bản: Ngôn ngữ đơn giản - Bổ sung sơ đồ kiến trúc chi tiết
// ============================================================
const pptxgen = require('pptxgenjs');

const pres = new pptxgen();
pres.layout = 'LAYOUT_16x9';
pres.title = 'Chatbot AI HVHQ - Báo cáo Cuộc thi Sáng tạo KH&CN';
pres.author = 'Nhóm tác giả - HVHQ';

// ============================================================
// THEME COLORS (Navy Gold Navy)
// ============================================================
const C = {
  navy: '1B2A4A', navyDark: '0F1A2E', navyMid: '243B5A',
  accent: 'C8A951', accent2: '3A7BD5', white: 'FFFFFF',
  lightBlue: 'D4E4F7', lightGray: 'F0F4F8', gray: '6B7280',
  grayLight: '9CA3AF', dark: '1F2937', red: 'DC2626',
  green: '059669', orange: 'D97706',
};

const mkShadow = (opacity = 0.12) => ({
  type: 'outer', color: '000000',
  blur: 6, offset: 3, angle: 135, opacity
});

function addSectionSlide(title, subtitle) {
  const slide = pres.addSlide();
  slide.background = { color: C.navy };
  slide.addShape(pres.ShapeType.rect, { x: 0, y: 2.4, w: 10, h: 0.06, fill: { color: C.accent } });
  slide.addText(title, { x: 0.5, y: 1.8, w: 9, h: 0.8, fontSize: 42, bold: true, color: C.white, fontFace: 'Arial Black', align: 'center' });
  if (subtitle) slide.addText(subtitle, { x: 0.5, y: 2.7, w: 9, h: 0.5, fontSize: 20, color: C.lightBlue, align: 'center', fontFace: 'Arial' });
  return slide;
}

function addContentSlide(title) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };
  slide.addShape(pres.ShapeType.rect, { x: 0, y: 0, w: 10, h: 0.08, fill: { color: C.accent } });
  slide.addShape(pres.ShapeType.rect, { x: 0, y: 0.08, w: 10, h: 0.82, fill: { color: C.navy } });
  slide.addText(title, { x: 0.4, y: 0.15, w: 9.2, h: 0.65, fontSize: 22, bold: true, color: C.white, fontFace: 'Arial Black', valign: 'middle' });
  slide.addShape(pres.ShapeType.rect, { x: 0, y: 5.55, w: 10, h: 0.075, fill: { color: C.navy } });
  return slide;
}

function addPageNum(slide, num, total) {
  slide.addText(num + ' / ' + total, { x: 9, y: 5.56, w: 0.9, h: 0.07, fontSize: 9, color: C.grayLight, align: 'right', fontFace: 'Arial' });
}

const TOTAL = 36;
