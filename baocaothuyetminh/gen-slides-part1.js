const pptxgen = require("pptxgenjs");
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "HVHQ";

const P = "#1E2761", S = "#CADCFC", A = "#F96167", W = "#FFFFFF", BG = "#0D1B3E";
const hd = "Georgia", bd = "Calibri";

// SLIDE 1 - Title
let s = pres.addSlide();
s.background = {fill: BG};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:1.2,fill:{color:"1E2761"}});
s.addText("CHATBOT AI HVHQ", {x:0.8,y:1.5,w:11,h:1.2,fontSize:42,fontFace:hd,color:W,bold:true});
s.addText("Hệ thống trợ lý AI hỏi đáp thông minh\nchạy hoàn toàn offline trên CPU — tiếng Việt", {x:0.8,y:2.8,w:10,h:1,fontSize:20,fontFace:bd,color:S});
s.addText("Cuộc thi Sáng tạo KH&CN cho Cán bộ, Giảng viên trẻ và Học viên\nLần thứ Ba — 2026", {x:0.8,y:4.2,w:10,h:0.8,fontSize:16,fontFace:bd,color:A});
s.addText("Nhóm tác giả: Đ/u Bùi Thanh Xuân • Đ/u Nguyễn Thế Anh • Th/tá Hồ Thị Sương\nKhoa Kỹ thuật Cơ sở — Học viện Hải quân Việt Nam", {x:0.8,y:5.4,w:10,h:0.8,fontSize:14,fontFace:bd,color:"8899BB"});
s.addShape(pres.ShapeType.rect, {x:0,y:6.8,w:"100%",h:0.7,fill:{color:"F96167"}});

// SLIDE 2 - Agenda
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("NỘI DUNG TRÌNH BÀY", {x:0.5,y:0.1,w:10,h:0.7,fontSize:28,fontFace:hd,color:W,bold:true});
const agenda = ["1. Tính cấp thiết","2. Mục tiêu","3. Mô tả sản phẩm & Demo","4. Tính sáng tạo","5. Tính khả thi","6. Tính hiệu quả","7. Lộ trình phát triển"];
agenda.forEach((t,i) => {
  s.addShape(pres.ShapeType.roundRect, {x:1.5,y:1.2+i*0.7,w:9,h:0.55,fill:{color:i%2===0?"E8ECF5":"F5F7FC"},rectRadius:0.1});
  s.addText(t, {x:1.8,y:1.2+i*0.7,w:8,h:0.55,fontSize:18,fontFace:bd,color:P});
});

// SLIDE 3 - Tính cấp thiết
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("1. TÍNH CẤP THIẾT", {x:0.5,y:0.1,w:10,h:0.7,fontSize:28,fontFace:hd,color:W,bold:true});
const problems = [
  ["📚","Khối lượng tài liệu lớn","PDF, DOCX, TXT — không có công cụ tra cứu thống nhất"],
  ["🔍","Tra cứu thủ công","Ctrl+F từng file, không hiểu ngữ nghĩa — mất 15-30 phút"],
  ["🔒","Thiếu AI phù hợp quân sự","Chưa có AI tiếng Việt offline, chạy CPU, bảo mật tuyệt đối"],
  ["👥","Phụ thuộc nhân lực","Câu hỏi lặp lại tạo gánh nặng cho cán bộ nghiệp vụ"]
];
problems.forEach((p,i) => {
  const y = 1.3 + i*1.2;
  s.addShape(pres.ShapeType.roundRect, {x:0.5,y:y,w:12,h:1,fill:{color:"F5F7FC"},rectRadius:0.15});
  s.addText(p[0], {x:0.7,y:y+0.1,w:0.8,h:0.8,fontSize:30,fontFace:bd});
  s.addText(p[1], {x:1.6,y:y+0.05,w:4,h:0.4,fontSize:16,fontFace:hd,color:P,bold:true});
  s.addText(p[2], {x:1.6,y:y+0.5,w:10,h:0.4,fontSize:13,fontFace:bd,color:"555555"});
});

// SLIDE 4 - So sánh giải pháp
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("HẠN CHẾ GIẢI PHÁP HIỆN CÓ", {x:0.5,y:0.1,w:10,h:0.7,fontSize:26,fontFace:hd,color:W,bold:true});
const rows = [
  [{text:"Tiêu chí",options:{bold:true,color:W,fill:{color:P}}},{text:"ChatGPT/Gemini",options:{bold:true,color:W,fill:{color:P}}},{text:"Chatbot AI HVHQ",options:{bold:true,color:W,fill:{color:P}}}],
  ["Kết nối Internet","Bắt buộc ❌","Offline hoàn toàn ✅"],
  ["Kiến thức nội bộ","Không có ❌","Dựa trên tài liệu ✅"],
  ["GPU đắt tiền","8-24GB VRAM ❌","CPU phổ thông ✅"],
  ["Tiếng Việt quân sự","Hạn chế ❌","Fine-tuned ✅"],
  ["Cập nhật tài liệu","Re-train $$$ ❌","Thêm file, rebuild ✅"],
  ["Chi phí/tháng","500-2.000 USD ❌","0 đồng ✅"]
];
s.addTable(rows, {x:0.5,y:1.2,w:12,h:5,fontSize:14,fontFace:bd,border:{pt:1,color:"CCCCCC"},colW:[3,4.5,4.5],align:"center",valign:"middle",rowH:[0.5,0.6,0.6,0.6,0.6,0.6,0.6]});

// SLIDE 5 - Mục tiêu KPI
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("2. MỤC TIÊU — CHỈ TIÊU KỸ THUẬT", {x:0.5,y:0.1,w:11,h:0.7,fontSize:26,fontFace:hd,color:W,bold:true});
const kpi = [
  [{text:"Chỉ tiêu",options:{bold:true,color:W,fill:{color:P}}},{text:"Mục tiêu",options:{bold:true,color:W,fill:{color:P}}},{text:"Kết quả",options:{bold:true,color:W,fill:{color:P}}}],
  ["TTFT P50","< 10 giây","~7,6 giây ✅"],
  ["TTFT P95","< 20 giây","~18,4 giây ✅"],
  ["E2E P50","< 40 giây","~38 giây ✅"],
  ["Tốc độ sinh token","> 10 tok/s","~14 tok/s ✅"],
  ["Unit tests","> 300 test","343 test ✅"],
  ["API endpoints","> 50","88 endpoint ✅"],
  ["Offline, không GPU","Bắt buộc","Đáp ứng ✅"]
];
s.addTable(kpi, {x:1,y:1.2,w:11,h:4.5,fontSize:15,fontFace:bd,border:{pt:1,color:"CCCCCC"},colW:[4,3.5,3.5],align:"center",valign:"middle"});
s.addText("✅ TẤT CẢ CHỈ TIÊU ĐÃ ĐẠT VÀ VƯỢT", {x:1,y:5.9,w:11,h:0.5,fontSize:20,fontFace:hd,color:A,bold:true,align:"center"});

// SLIDE 6 - Phát triển Agile
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("QUÁ TRÌNH PHÁT TRIỂN — AGILE 4 GIAI ĐOẠN", {x:0.5,y:0.1,w:11,h:0.7,fontSize:24,fontFace:hd,color:W,bold:true});
const phases = [
  {v:"v1.x",t:"Q3/2025",n:"Nguyên mẫu",d:"Core RAG, FAISS+BM25, FastAPI",c:"065A82"},
  {v:"v2.0-2.2",t:"12/2025",n:"Nền tảng",d:"API versioning, Docker, 156 test",c:"1E2761"},
  {v:"v2.3",t:"01/2026",n:"Tối ưu hóa",d:"Cache 4 tầng, Parallel, 201 test",c:"F96167"},
  {v:"v2.5",t:"01-02/2026",n:"AI nâng cao",d:"Semantic Router, 343 test",c:"2C5F2D"}
];
phases.forEach((p,i) => {
  const x = 0.3 + i*3.2;
  s.addShape(pres.ShapeType.roundRect, {x:x,y:1.3,w:2.9,h:4.5,fill:{color:"F5F7FC"},rectRadius:0.15,shadow:{type:"outer",blur:4,offset:2,color:"CCCCCC",opacity:0.3}});
  s.addShape(pres.ShapeType.roundRect, {x:x+0.2,y:1.5,w:2.5,h:0.7,fill:{color:p.c},rectRadius:0.1});
  s.addText(p.v, {x:x+0.2,y:1.5,w:2.5,h:0.7,fontSize:18,fontFace:hd,color:W,bold:true,align:"center"});
  s.addText(p.t, {x:x+0.2,y:2.4,w:2.5,h:0.4,fontSize:13,fontFace:bd,color:A,bold:true,align:"center"});
  s.addText(p.n, {x:x+0.2,y:2.9,w:2.5,h:0.5,fontSize:16,fontFace:hd,color:P,bold:true,align:"center"});
  s.addText(p.d, {x:x+0.2,y:3.5,w:2.5,h:1.5,fontSize:12,fontFace:bd,color:"555555",align:"center",valign:"top"});
});
s.addText("Tổng: 21.480+ dòng Python • 63 module • 343 unit test • 88 API endpoint", {x:0.5,y:6.2,w:12,h:0.4,fontSize:14,fontFace:bd,color:P,align:"center",bold:true});

module.exports = pres;
