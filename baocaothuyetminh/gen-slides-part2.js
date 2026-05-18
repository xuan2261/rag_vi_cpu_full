const pres = require("./gen-slides-part1.js");
const P = "#1E2761", S = "#CADCFC", A = "#F96167", W = "#FFFFFF", BG = "#0D1B3E";
const hd = "Georgia", bd = "Calibri";

// SLIDE 7 - Pipeline 14 bước (phần 1)
let s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("3. PIPELINE 14 BƯỚC — LUỒNG XỬ LÝ CÂU HỎI", {x:0.5,y:0.1,w:11,h:0.7,fontSize:24,fontFace:hd,color:W,bold:true});
const steps1 = [
  {n:"1-2",t:"Xác thực đầu vào",d:"Pydantic, chặn XSS/injection",c:"065A82"},
  {n:"3",t:"Lịch sử hội thoại",d:"10 lượt, timeout 30 phút",c:"1C7293"},
  {n:"4",t:"Semantic Router",d:"5 loại intent → pipeline",c:"028090"},
  {n:"5",t:"Cache 4 tầng",d:"Hash→Semantic→Emb→Rerank",c:"00A896"},
  {n:"6-7",t:"Hybrid Search",d:"FAISS+BM25 song song",c:"02C39A"},
  {n:"8-9",t:"RRF + Reranking",d:"BGE top-15, score 0.97+",c:"2C5F2D"},
  {n:"10-11",t:"Context + Prompt",d:"16K token, 9 template YAML",c:"97BC62"}
];
steps1.forEach((st,i) => {
  const y = 1.15 + i*0.72;
  s.addShape(pres.ShapeType.roundRect, {x:0.3,y:y,w:1.2,h:0.58,fill:{color:st.c},rectRadius:0.1});
  s.addText(st.n, {x:0.3,y:y,w:1.2,h:0.58,fontSize:16,fontFace:hd,color:W,bold:true,align:"center"});
  s.addText(st.t, {x:1.7,y:y,w:4,h:0.58,fontSize:15,fontFace:hd,color:P,bold:true,valign:"middle"});
  s.addText(st.d, {x:6,y:y,w:6.5,h:0.58,fontSize:13,fontFace:bd,color:"555555",valign:"middle"});
  if(i < 6) s.addText("↓", {x:0.3,y:y+0.55,w:1.2,h:0.2,fontSize:14,color:st.c,align:"center"});
});

// SLIDE 8 - Pipeline (phần 2)
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("PIPELINE 14 BƯỚC (tiếp) — SINH & KIỂM TRA", {x:0.5,y:0.1,w:11,h:0.7,fontSize:24,fontFace:hd,color:W,bold:true});
const steps2 = [
  {n:"12",t:"Sinh câu trả lời",d:"vi-qwen2-1.5b-rag, streaming SSE, ~14 tok/s CPU",c:"F96167"},
  {n:"13",t:"Response Validator",d:"Kiểm tra hallucination, citation, lặp, độ dài",c:"B85042"},
  {n:"14",t:"Trả kết quả",d:"Lưu memory + trả lời kèm nguồn trích dẫn",c:"1E2761"}
];
steps2.forEach((st,i) => {
  const y = 1.3 + i*1.5;
  s.addShape(pres.ShapeType.roundRect, {x:1,y:y,w:11,h:1.2,fill:{color:"F5F7FC"},rectRadius:0.15,shadow:{type:"outer",blur:3,offset:2,color:"CCCCCC"}});
  s.addShape(pres.ShapeType.roundRect, {x:1.2,y:y+0.15,w:1.5,h:0.9,fill:{color:st.c},rectRadius:0.1});
  s.addText("Bước "+st.n, {x:1.2,y:y+0.15,w:1.5,h:0.9,fontSize:16,fontFace:hd,color:W,bold:true,align:"center"});
  s.addText(st.t, {x:3,y:y+0.1,w:8,h:0.5,fontSize:18,fontFace:hd,color:P,bold:true});
  s.addText(st.d, {x:3,y:y+0.6,w:8,h:0.5,fontSize:14,fontFace:bd,color:"555555"});
});

// SLIDE 9 - Kiến trúc 5 tầng
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("KIẾN TRÚC HỆ THỐNG 5 TẦNG", {x:0.5,y:0.1,w:11,h:0.7,fontSize:26,fontFace:hd,color:W,bold:true});
const layers = [
  {n:"Giao diện",d:"4 trang HTML/JS • ~10.400 dòng",c:"065A82"},
  {n:"API Layer",d:"14 module FastAPI • 88 endpoint",c:"1C7293"},
  {n:"Core Engine",d:"36 module • ~9.900 dòng Python",c:"028090"},
  {n:"Pipelines",d:"6 pipeline + LangChain adapter",c:"00A896"},
  {n:"Models & Index",d:"3 AI model • ~3,6 GB tổng",c:"1E2761"}
];
layers.forEach((l,i) => {
  const y = 1.2 + i*1.05;
  s.addShape(pres.ShapeType.roundRect, {x:1,y:y,w:11,h:0.85,fill:{color:l.c},rectRadius:0.1});
  s.addText("Tầng "+(i+1)+": "+l.n, {x:1.3,y:y,w:5,h:0.85,fontSize:17,fontFace:hd,color:W,bold:true,valign:"middle"});
  s.addText(l.d, {x:6.5,y:y,w:5,h:0.85,fontSize:14,fontFace:bd,color:S,valign:"middle",align:"right"});
});
s.addText("Dependency Injection qua RAGContext — Singleton, dễ mock test, hot-reload config", {x:1,y:6.6,w:11,h:0.4,fontSize:13,fontFace:bd,color:"666666",align:"center",italic:true});

// SLIDE 10 - 3 Mô hình AI
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("BA MÔ HÌNH AI — CHẠY HOÀN TOÀN TRÊN CPU", {x:0.5,y:0.1,w:11,h:0.7,fontSize:24,fontFace:hd,color:W,bold:true});
const models = [
  {n:"vi-qwen2-1.5b-rag",t:"LLM sinh văn bản",s:"~941 MB",d:"Fine-tuned tiếng Việt cho RAG\nGGUF Q4_K_M • Temperature=0.1\n~14 token/giây trên CPU",c:"F96167"},
  {n:"vietnamese-bi-encoder",t:"Embedding ngữ nghĩa",s:"~517 MB",d:"Vector 768 chiều cho FAISS\nTối ưu tiếng Việt\nSentenceTransformer",c:"065A82"},
  {n:"bge-reranker-v2-m3",t:"Reranker xếp hạng",s:"~2,1 GB",d:"CrossEncoder FP16\nbatch=16, min_score=0.2\nScore thực tế: 0.97-0.99",c:"2C5F2D"}
];
models.forEach((m,i) => {
  const x = 0.3 + i*4.2;
  s.addShape(pres.ShapeType.roundRect, {x:x,y:1.3,w:3.9,h:5,fill:{color:"F5F7FC"},rectRadius:0.15,shadow:{type:"outer",blur:4,offset:2,color:"CCCCCC"}});
  s.addShape(pres.ShapeType.roundRect, {x:x+0.3,y:1.5,w:3.3,h:0.7,fill:{color:m.c},rectRadius:0.1});
  s.addText(m.n, {x:x+0.3,y:1.5,w:3.3,h:0.7,fontSize:13,fontFace:hd,color:W,bold:true,align:"center"});
  s.addText(m.t, {x:x+0.3,y:2.4,w:3.3,h:0.5,fontSize:15,fontFace:hd,color:P,bold:true,align:"center"});
  s.addText(m.s, {x:x+0.3,y:3,w:3.3,h:0.5,fontSize:22,fontFace:hd,color:A,bold:true,align:"center"});
  s.addText(m.d, {x:x+0.3,y:3.6,w:3.3,h:2.2,fontSize:13,fontFace:bd,color:"555555",align:"center"});
});
s.addText("Tổng dung lượng: ~3,6 GB — Phù hợp máy chủ CPU 32GB RAM", {x:1,y:6.6,w:11,h:0.4,fontSize:14,fontFace:bd,color:P,align:"center",bold:true});

// SLIDE 11 - Demo thực tế
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:A}});
s.addText("DEMO THỰC TẾ — DEBUG TRACE 2 CÂU HỎI", {x:0.5,y:0.1,w:11,h:0.7,fontSize:24,fontFace:hd,color:W,bold:true});
// Session 1
s.addShape(pres.ShapeType.roundRect, {x:0.3,y:1.2,w:6.2,h:5.3,fill:{color:"F0F4FF"},rectRadius:0.15});
s.addText("Câu hỏi phức tạp", {x:0.5,y:1.3,w:5.8,h:0.4,fontSize:16,fontFace:hd,color:P,bold:true});
s.addText('"giảng viên chính cần điều kiện gì?"', {x:0.5,y:1.7,w:5.8,h:0.4,fontSize:13,fontFace:bd,color:A,italic:true});
const d1 = ["Hybrid: 90 ứng viên","Rerank: 15→13, top 0.991","Context: 5.873 ký tự","Token: 338, 141 tok/s","E2E: 38,20 giây","Nguồn: 5 trích dẫn"];
d1.forEach((t,i) => {
  s.addText("• "+t, {x:0.7,y:2.3+i*0.48,w:5.5,h:0.45,fontSize:14,fontFace:bd,color:"333333"});
});
// Session 2
s.addShape(pres.ShapeType.roundRect, {x:6.7,y:1.2,w:6.2,h:5.3,fill:{color:"FFF5F5"},rectRadius:0.15});
s.addText("Câu hỏi đơn giản", {x:6.9,y:1.3,w:5.8,h:0.4,fontSize:16,fontFace:hd,color:P,bold:true});
s.addText('"khi nào miễn điều kiện ngoại ngữ?"', {x:6.9,y:1.7,w:5.8,h:0.4,fontSize:13,fontFace:bd,color:"2C5F2D",italic:true});
const d2 = ["Hybrid: 89 ứng viên","Rerank: 15→3, top 0.970","Context: 2.653 ký tự","Token: 138, 144 tok/s","E2E: 17,62 giây","Nguồn: 3 trích dẫn"];
d2.forEach((t,i) => {
  s.addText("• "+t, {x:7.1,y:2.3+i*0.48,w:5.5,h:0.45,fontSize:14,fontFace:bd,color:"333333"});
});

// SLIDE 12 - Tính sáng tạo
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("4. TÍNH SÁNG TẠO — 6 ĐIỂM NỔI BẬT", {x:0.5,y:0.1,w:11,h:0.7,fontSize:26,fontFace:hd,color:W,bold:true});
const creative = [
  {i:"⚡",t:"Hybrid Search song song",d:"FAISS + BM25 ThreadPool, giảm 30% latency"},
  {i:"🧠",t:"Cache 4 tầng thông minh",d:"Tiết kiệm 25-35% thời gian xử lý"},
  {i:"🎯",t:"Semantic Router tự động",d:"5 loại câu hỏi → pipeline tối ưu"},
  {i:"💻",t:"100% CPU, offline",d:"Không GPU, không Internet — phù hợp quân sự"},
  {i:"🧪",t:"343 unit test",d:"Coverage ~80%, 18 module test"},
  {i:"🔍",t:"Debug Trace 14 bước",d:"Timestamp chi tiết, JSON replay"}
];
creative.forEach((c,i) => {
  const col = i % 2, row = Math.floor(i/2);
  const x = 0.3 + col*6.5, y = 1.2 + row*1.7;
  s.addShape(pres.ShapeType.roundRect, {x:x,y:y,w:6.2,h:1.4,fill:{color:row%2===0?"F0F4FF":"FFF5F0"},rectRadius:0.15});
  s.addText(c.i, {x:x+0.2,y:y+0.2,w:0.8,h:0.8,fontSize:28});
  s.addText(c.t, {x:x+1.1,y:y+0.15,w:4.8,h:0.5,fontSize:15,fontFace:hd,color:P,bold:true});
  s.addText(c.d, {x:x+1.1,y:y+0.7,w:4.8,h:0.5,fontSize:13,fontFace:bd,color:"555555"});
});

// SLIDE 13 - Chi phí
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("6. SO SÁNH CHI PHÍ — HIỆU QUẢ KINH TẾ", {x:0.5,y:0.1,w:11,h:0.7,fontSize:24,fontFace:hd,color:W,bold:true});
const cost = [
  [{text:"Khoản mục",options:{bold:true,color:W,fill:{color:P}}},{text:"Giải pháp thương mại",options:{bold:true,color:W,fill:{color:P}}},{text:"Chatbot AI HVHQ",options:{bold:true,color:W,fill:{color:P}}}],
  ["Bản quyền AI API","500-2.000 USD/tháng","0 đồng ✅"],
  ["GPU","3.000-15.000 USD","0 (CPU) ✅"],
  ["Internet","Cần băng thông","Không cần ✅"],
  ["Vận hành/năm","10.000-30.000 USD","~150-250W điện ✅"],
  ["Bảo mật","Cần VPN, mã hóa","Tích hợp sẵn ✅"],
  ["Đào tạo","Cao, vendor ngoài","Thấp, tiếng Việt ✅"]
];
s.addTable(cost, {x:0.5,y:1.2,w:12,h:4.5,fontSize:15,fontFace:bd,border:{pt:1,color:"CCCCCC"},colW:[3,4.5,4.5],align:"center",valign:"middle"});
s.addText("💰 Tiết kiệm 10.000-30.000 USD/năm so với giải pháp thương mại", {x:1,y:6.1,w:11,h:0.5,fontSize:18,fontFace:hd,color:A,bold:true,align:"center"});

// SLIDE 14 - Lộ trình
s = pres.addSlide();
s.background = {fill: W};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:0.9,fill:{color:P}});
s.addText("LỘ TRÌNH PHÁT TRIỂN", {x:0.5,y:0.1,w:11,h:0.7,fontSize:28,fontFace:hd,color:W,bold:true});
const road = [
  {t:"Nhân rộng Hải quân",d:"Mỗi đơn vị KB riêng, chi phí cực thấp",c:"065A82"},
  {t:"Mở rộng Quân chủng",d:"Lục quân, PK-KQ, Biên phòng, CSB",c:"1C7293"},
  {t:"v2.6 — Bảo mật nâng cao",d:"OAuth2, phân quyền, rate limiting",c:"028090"},
  {t:"v3.0 — GPU tùy chọn",d:"E2E < 5 giây khi có GPU",c:"00A896"},
  {t:"Tích hợp LMS",d:"Tự động cập nhật KB từ giáo trình",c:"2C5F2D"}
];
road.forEach((r,i) => {
  const y = 1.2 + i*1.05;
  s.addShape(pres.ShapeType.roundRect, {x:1.5,y:y,w:10,h:0.85,fill:{color:r.c},rectRadius:0.1});
  s.addText("→  "+r.t, {x:1.8,y:y,w:4.5,h:0.85,fontSize:16,fontFace:hd,color:W,bold:true,valign:"middle"});
  s.addText(r.d, {x:6.5,y:y,w:4.5,h:0.85,fontSize:14,fontFace:bd,color:S,valign:"middle"});
});

// SLIDE 15 - Thank you
s = pres.addSlide();
s.background = {fill: BG};
s.addShape(pres.ShapeType.rect, {x:0,y:0,w:"100%",h:1.2,fill:{color:"1E2761"}});
s.addText("CẢM ƠN BAN GIÁM KHẢO", {x:0.5,y:1.8,w:12,h:1,fontSize:40,fontFace:hd,color:W,bold:true,align:"center"});
s.addText("Chatbot AI HVHQ — Giải pháp AI tự chủ cho Quân đội", {x:0.5,y:3,w:12,h:0.6,fontSize:20,fontFace:bd,color:S,align:"center"});
s.addText("🔒 Offline  •  💻 CPU  •  🇻🇳 Tiếng Việt  •  📊 343 Test  •  🚀 88 API", {x:0.5,y:4,w:12,h:0.5,fontSize:18,fontFace:bd,color:A,align:"center"});
s.addText("Khoa Kỹ thuật Cơ sở — Học viện Hải quân Việt Nam\nĐ/u Bùi Thanh Xuân • Đ/u Nguyễn Thế Anh • Th/tá Hồ Thị Sương", {x:1,y:5.2,w:11,h:1,fontSize:15,fontFace:bd,color:"8899BB",align:"center"});
s.addShape(pres.ShapeType.rect, {x:0,y:6.8,w:"100%",h:0.7,fill:{color:"F96167"}});

pres.writeFile({fileName:"baocaothuyetminh/ChatbotAI_HVHQ_Slides_2026.pptx"})
  .then(() => console.log("DONE: ChatbotAI_HVHQ_Slides_2026.pptx"))
  .catch(e => console.error(e));
