from __future__ import annotations

import html
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_AUTO_SIZE
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "assets" / "generated" / "hvhq-rag-competition-slides"
DIAGRAM_DIR = OUT_DIR / "diagrams"

COLORS = {
    "navy": RGBColor(6, 22, 49),
    "navy2": RGBColor(9, 35, 75),
    "cyan": RGBColor(37, 210, 245),
    "blue": RGBColor(45, 112, 255),
    "gold": RGBColor(255, 198, 74),
    "white": RGBColor(245, 248, 255),
    "muted": RGBColor(178, 194, 220),
    "dark": RGBColor(12, 19, 34),
    "green": RGBColor(94, 234, 212),
    "red": RGBColor(248, 113, 113),
}

IMAGES = {
    "logo": ROOT / "static" / "logo.png",
    "architecture": DIAGRAM_DIR / "architecture.png",
    "rag_pipeline": DIAGRAM_DIR / "rag-pipeline.png",
    "semantic_router": DIAGRAM_DIR / "semantic-router.png",
    "indexing": DIAGRAM_DIR / "indexing.png",
    "caching": DIAGRAM_DIR / "caching.png",
    "deployment": DIAGRAM_DIR / "deployment.png",
    "codebase_layers": DIAGRAM_DIR / "codebase-layers.png",
    "route_map": DIAGRAM_DIR / "route-map.png",
    "query_14_steps": DIAGRAM_DIR / "query-14-steps.png",
    "kb_lifecycle": DIAGRAM_DIR / "kb-lifecycle.png",
    "observability": DIAGRAM_DIR / "observability.png",
    "config_state": DIAGRAM_DIR / "config-state.png",
    "model_loading": DIAGRAM_DIR / "model-loading.png",
    "quality_gates": DIAGRAM_DIR / "quality-gates.png",
    "home": ROOT / "plans" / "reports" / "ui-test-260114-1951" / "01-home.png",
    "analytics": ROOT / "plans" / "reports" / "ui-test-260114-1951" / "02-analytics.png",
    "debug": ROOT / "plans" / "reports" / "ui-test-260114-1951" / "03-debug-dashboard.png",
    "logging": ROOT / "plans" / "reports" / "ui-test-260114-1951" / "04-logging-dashboard.png",
    "rag_debug": ROOT / "plans" / "reports" / "ui-test-260114-1951" / "05-rag-debug.png",
    "mobile": ROOT / "plans" / "reports" / "ui-test-260114-1951" / "06-mobile-home.png",
}


SLIDES = [
    {
        "type": "hero",
        "title": "Chatbot AI HVHQ",
        "subtitle": "Trợ lý AI tiếng Việt giúp tra cứu tài liệu nội bộ, chạy trong mạng LAN, không cần Internet và không cần GPU",
        "kicker": "Cuộc thi Sáng tạo KH&CN cho cán bộ, giảng viên trẻ và học viên lần thứ ba",
        "bullets": ["Hỏi như đang hỏi một cán bộ am hiểu tài liệu", "Câu trả lời chỉ ra nguồn để kiểm chứng", "Phù hợp hạ tầng phổ thông của đơn vị"],
        "image": "logo",
        "notes": "Mở bằng thông điệp ngắn: đây không phải chatbot chung chung, mà là hệ thống khai thác tri thức nội bộ có kiểm chứng nguồn.",
    },
    {
        "type": "quote",
        "title": "Một câu hỏi đúng không nên mất 30 phút lật tài liệu",
        "subtitle": "Mục tiêu: giúp cán bộ, giảng viên, học viên tìm đúng thông tin trong kho văn bản nội bộ nhanh hơn và có căn cứ hơn.",
        "bullets": ["Không cần nhớ tên file hay số trang", "Không phải dò từng văn bản bằng Ctrl+F", "Có nguồn trích dẫn để kiểm tra lại"],
        "notes": "Nhấn vào nỗi đau thực tế: tài liệu nhiều, cần thông tin nhanh, nhưng vẫn phải đúng nguồn.",
    },
    {
        "type": "section",
        "title": "01. Bối cảnh & vấn đề",
        "subtitle": "Từ tra cứu thủ công sang khai thác tri thức thông minh",
        "notes": "Bắt đầu phần vấn đề để hội đồng thấy tính cấp thiết.",
    },
    {
        "type": "cards",
        "title": "Thực trạng tại đơn vị",
        "subtitle": "Kho tài liệu nhiều nhưng trải nghiệm khai thác còn phân tán",
        "cards": [
            ("Tài liệu lớn", "Quy chế, nội quy, giáo trình, văn bản pháp quy ở nhiều định dạng PDF/DOCX/TXT."),
            ("Tra cứu thủ công", "Phụ thuộc Ctrl+F, phải biết đúng từ khóa, khó hiểu ngữ nghĩa câu hỏi."),
            ("Hỏi lặp lại", "Cán bộ nghiệp vụ phải trả lời nhiều câu hỏi tương tự về quy định và thủ tục."),
            ("Khó kiểm chứng", "Thông tin tìm được rời rạc, mất thời gian kiểm tra điều/khoản/trang."),
        ],
        "notes": "Không phóng đại. Nêu vấn đề ai trong hội đồng cũng có thể gặp.",
    },
    {
        "type": "compare",
        "title": "Vì sao chatbot online chưa phù hợp?",
        "left_title": "AI thương mại",
        "right_title": "Yêu cầu môi trường học viện/quân sự",
        "left": ["Cần Internet", "Dữ liệu gửi ra máy chủ ngoài", "Không biết tài liệu nội bộ", "Có thể bịa thông tin", "Chi phí API/thuê bao"],
        "right": ["Vận hành trong LAN", "Dữ liệu không rời hệ thống", "Đọc đúng tài liệu đơn vị", "Chỉ rõ nguồn tham khảo", "Chi phí thấp, tự chủ"],
        "notes": "Đây là slide then chốt để chứng minh giải pháp có bối cảnh riêng, không sao chép ChatGPT.",
    },
    {
        "type": "big_numbers",
        "title": "Ba yêu cầu then chốt",
        "numbers": [("01", "An toàn dữ liệu hơn", "Vận hành offline/LAN, hạn chế dữ liệu rời hệ thống"), ("02", "Tra cứu có căn cứ", "Tìm nhanh và chỉ ra nguồn cụ thể"), ("03", "Tiết kiệm chi phí", "CPU phổ thông, không GPU, không phí API")],
        "notes": "Dùng ba trụ cột này xuyên suốt bài trình bày.",
    },
    {
        "type": "section",
        "title": "02. Giải pháp đề xuất",
        "subtitle": "HVHQ RAG Assistant: trợ lý AI hỏi đáp nội bộ tiếng Việt",
        "notes": "Chuyển từ vấn đề sang giải pháp.",
    },
    {
        "type": "cards",
        "title": "Sản phẩm là gì?",
        "subtitle": "Một hệ thống RAG hoàn chỉnh, không chỉ là giao diện chat",
        "cards": [
            ("Cửa sổ hỏi đáp", "Người dùng nhập câu hỏi tiếng Việt như hỏi một trợ lý trực tuyến nội bộ."),
            ("Kho tri thức", "Tài liệu PDF/DOCX/TXT được đưa vào từng nhóm chủ đề để hệ thống tra cứu."),
            ("Bộ xử lý AI", "Hệ thống tìm đoạn tài liệu phù hợp rồi tổng hợp thành câu trả lời dễ đọc."),
            ("Bảng theo dõi", "Quản trị viên xem thống kê, trạng thái hệ thống và quá trình xử lý câu hỏi."),
        ],
        "notes": "Nhấn: hệ thống có vòng đời vận hành đầy đủ từ quản trị dữ liệu đến giám sát.",
    },
    {
        "type": "image",
        "title": "Giao diện hỏi đáp chính",
        "subtitle": "Người dùng hỏi bằng tiếng Việt, hệ thống trả lời kèm nguồn tham khảo",
        "image": "home",
        "notes": "Demo trực quan: đây là thứ hội đồng dễ hiểu nhất.",
    },
    {
        "type": "flow",
        "title": "Ý tưởng lõi: AI trả lời sau khi đọc tài liệu nội bộ",
        "steps": ["Người dùng hỏi", "Hệ thống tìm tài liệu", "Chọn đoạn đáng tin", "AI đọc đoạn đó", "Trả lời kèm nguồn"],
        "subtitle": "Thay vì để AI tự suy đoán, hệ thống cung cấp tài liệu liên quan trước khi yêu cầu AI trả lời.",
        "notes": "Giải thích RAG bằng ngôn ngữ đời thường: hỏi - tìm tài liệu - đọc nguồn - trả lời có căn cứ.",
    },
    {
        "type": "flow",
        "title": "Workflow pipeline hệ thống - bản dễ hiểu",
        "steps": ["Nhận câu hỏi", "Lọc lỗi đầu vào", "Tìm tài liệu", "Chọn nguồn tốt", "Soạn câu trả lời"],
        "subtitle": "Có thể hiểu hệ thống như một quy trình 5 bước: nhận câu hỏi, kiểm tra, tìm tài liệu, chọn nguồn đúng, rồi mới trả lời.",
        "notes": "Slide này dành cho ban giám khảo ngoài ngành CNTT. Không cần nói thuật toán, chỉ nói quy trình nghiệp vụ.",
    },
    {
        "type": "section",
        "title": "03. Kiến trúc công nghệ",
        "subtitle": "Thiết kế phân tầng, dễ vận hành, dễ mở rộng, có kiểm thử",
        "notes": "Phần này dành cho giám khảo kỹ thuật.",
    },
    {
        "type": "image",
        "title": "Kiến trúc tổng thể hệ thống",
        "subtitle": "Frontend → FastAPI → Core RAG Engine → Models/Index",
        "image": "architecture",
        "notes": "Nêu các lớp chính và trách nhiệm: UI, API, core, model, index.",
    },
    {
        "type": "image",
        "title": "Luồng xử lý câu hỏi RAG",
        "subtitle": "Nhận câu hỏi → hiểu ý định → tìm tài liệu → chọn nguồn → tạo câu trả lời → kiểm tra chất lượng",
        "image": "rag_pipeline",
        "notes": "Đi qua từng bước chính, không đọc hết sơ đồ.",
    },
    {
        "type": "image",
        "title": "Quy trình xây dựng Knowledge Base",
        "subtitle": "Tài liệu thô được tách thành các đoạn nhỏ, gắn thông tin nguồn và lưu vào chỉ mục để tra cứu nhanh",
        "image": "indexing",
        "notes": "Giải thích vì sao thêm tài liệu mới không cần train lại model.",
    },
    {
        "type": "cards",
        "title": "Cách hệ thống tìm đúng tài liệu",
        "subtitle": "Hệ thống không chỉ tìm đúng từ khóa, mà còn tìm theo ý nghĩa của câu hỏi",
        "cards": [
            ("Tìm theo ý nghĩa", "Câu hỏi khác cách diễn đạt nhưng cùng nội dung vẫn có thể được nhận ra."),
            ("Tìm theo từ khóa", "Bắt đúng thuật ngữ, tên văn bản, điều khoản hoặc cụm từ chuyên môn."),
            ("Gộp kết quả", "Ghép các kết quả từ nhiều cách tìm để không bỏ sót nguồn quan trọng."),
            ("Chọn nguồn tốt nhất", "Đọc lại các đoạn tìm được và ưu tiên đoạn gần nhất với câu hỏi."),
        ],
        "notes": "Đây là điểm kỹ thuật thuyết phục: không dựa vào một cơ chế tìm kiếm duy nhất.",
    },
    {
        "type": "image",
        "title": "Hệ thống tự chọn cách xử lý phù hợp",
        "subtitle": "Câu hỏi về quy định, kỹ thuật, so sánh hoặc định nghĩa được đưa vào luồng xử lý phù hợp hơn",
        "image": "semantic_router",
        "notes": "Nhấn vào tính chuyên biệt: legal pipeline ưu tiên trích dẫn điều khoản.",
    },
    {
        "type": "image",
        "title": "Ghi nhớ câu hỏi thường gặp để trả lời nhanh hơn",
        "subtitle": "Nếu câu hỏi giống hoặc gần giống câu đã xử lý, hệ thống có thể tái sử dụng kết quả phù hợp",
        "image": "caching",
        "notes": "Giải thích câu hỏi thường gặp sẽ nhanh hơn vì hệ thống không xử lý lại toàn bộ pipeline.",
    },
    {
        "type": "cards",
        "title": "Các năng lực bổ sung giúp hệ thống dùng được trong thực tế",
        "subtitle": "Không chỉ hỏi đáp, hệ thống còn hỗ trợ hội thoại, mẫu trả lời, kiểm tra chất lượng và tích hợp mở rộng",
        "cards": [
            ("Mẫu trả lời", "Có nhiều mẫu hướng dẫn AI trả lời theo từng loại câu hỏi."),
            ("Nhớ ngữ cảnh", "Hỗ trợ hỏi tiếp trong cùng phiên hội thoại, không phải lặp lại toàn bộ thông tin."),
            ("Kiểm tra phản hồi", "Cảnh báo câu trả lời thiếu nguồn hoặc có nguy cơ suy diễn quá mức."),
            ("Kết nối mở rộng", "Có thể tích hợp với hệ thống AI hoặc công cụ khác trong tương lai."),
        ],
        "notes": "Nêu các tính năng nâng cao để cho thấy sản phẩm trưởng thành.",
    },
    {
        "type": "section",
        "title": "04. Codebase & workflow hệ thống",
        "subtitle": "Bám sát cấu trúc dự án hiện tại: routes, core engine, pipelines, adapters, models, index và dashboards",
        "notes": "Phần này trả lời thắc mắc: sản phẩm thật nằm ở đâu trong codebase, không chỉ là ý tưởng.",
    },
    {
        "type": "image",
        "title": "Cấu trúc codebase đang vận hành",
        "subtitle": "Giao diện gọi API; API chuyển việc cho core; core dùng model và chỉ mục để trả lời",
        "image": "codebase_layers",
        "notes": "Giải thích bằng lớp: static, routes, core, pipelines/adapters, models/index. Đây là cấu trúc thật trong repo.",
    },
    {
        "type": "image",
        "title": "Bản đồ các nhóm API trong dự án",
        "subtitle": "Mỗi nhóm API phụ trách một phần: hỏi đáp, quản lý KB, model, debug, analytics, hệ thống",
        "image": "route_map",
        "notes": "Bám sát routes/: ask.py, knowledge_base.py, models.py, analytics.py, debug.py, api_v1.py, system.py, prompts.py.",
    },
    {
        "type": "image",
        "title": "Workflow 14 bước khi người dùng đặt câu hỏi",
        "subtitle": "Từ kiểm tra câu hỏi, nhớ hội thoại, tìm tài liệu, chọn nguồn, tạo trả lời đến lưu phiên làm việc",
        "image": "query_14_steps",
        "notes": "Dựa trên docs/system-architecture.md: validate, session memory, intent, pipeline, cache, search, rerank, context, prompt, generation, validation, save session.",
    },
    {
        "type": "cards",
        "title": "Giải thích 14 bước bằng ngôn ngữ đời thường",
        "subtitle": "Hội đồng không cần nhớ tên module, chỉ cần hiểu hệ thống có kiểm soát ở từng chặng",
        "cards": [
            ("Trước khi tìm", "Kiểm tra câu hỏi, lấy lịch sử hội thoại, hiểu loại câu hỏi."),
            ("Khi tìm tài liệu", "Kiểm tra câu hỏi cũ, tìm theo ý nghĩa và từ khóa, chọn đoạn sát nhất."),
            ("Khi soạn trả lời", "Gộp ngữ cảnh, dùng mẫu trả lời phù hợp, tạo câu trả lời tiếng Việt."),
            ("Sau khi trả lời", "Làm sạch, kiểm tra nguồn, lưu phiên hỏi đáp để hỏi tiếp."),
        ],
        "notes": "Slide giải thích cho người ngoài ngành hiểu vì sao hệ thống đáng tin hơn chatbot thuần.",
    },
    {
        "type": "image",
        "title": "Vòng đời Knowledge Base",
        "subtitle": "Tài liệu nội bộ được quản lý, tách đoạn, lập chỉ mục, kiểm tra chất lượng rồi mới đưa vào hỏi đáp",
        "image": "kb_lifecycle",
        "notes": "Bám API /kbs, /build-index và docs API_REFERENCE. Nhấn admin cập nhật tri thức mà không sửa code.",
    },
    {
        "type": "cards",
        "title": "Các module lõi trong core/ và vai trò dễ hiểu",
        "subtitle": "Đây là phần xử lý chính phía sau giao diện hỏi đáp",
        "cards": [
            ("Cấu hình & trạng thái", "config_values.py, rag_context.py, routes/state.py giữ cấu hình và kết nối các thành phần."),
            ("Tìm kiếm & ngữ cảnh", "search.py, context.py, query.py, text_processing.py tìm và chuẩn bị nội dung liên quan."),
            ("Chất lượng trả lời", "prompt_manager.py, response_validator.py, conversation_memory.py giúp trả lời đúng kiểu, có nguồn, có ngữ cảnh."),
            ("Vận hành", "health.py, rag_logger.py, rag_debugger.py, model_performance_tracker.py giúp theo dõi và xử lý sự cố."),
        ],
        "notes": "Bám sát codebase-summary.md, nhưng diễn đạt để không kỹ thuật quá.",
    },
    {
        "type": "cards",
        "title": "Pipelines: mỗi loại câu hỏi có cách xử lý riêng",
        "subtitle": "Dự án không dùng một luồng trả lời cho mọi trường hợp",
        "cards": [
            ("General", "Câu hỏi chung, dùng khi không thuộc nhóm đặc biệt."),
            ("Legal", "Câu hỏi về quy định, cần nguồn/điều khoản rõ hơn."),
            ("Technical", "Câu hỏi kỹ thuật, ưu tiên nội dung chuyên môn."),
            ("Comparison/Definition", "Câu hỏi so sánh hoặc giải thích khái niệm được định dạng phù hợp."),
        ],
        "notes": "Bám sát pipelines/: general, legal, technical, comparison, definition.",
    },
    {
        "type": "image",
        "title": "Cấu hình, trạng thái và nạp mô hình",
        "subtitle": "Hệ thống dùng cấu hình tập trung và chỉ nạp mô hình AI khi cần để tiết kiệm tài nguyên",
        "image": "config_state",
        "notes": "Dựa trên RAGConfig, RAGContext, AppState, model_initializer. Đây là điểm bám codebase rất rõ.",
    },
    {
        "type": "image",
        "title": "Luồng nạp model và chỉ mục",
        "subtitle": "Model ngôn ngữ, model tìm kiếm, model chọn nguồn và chỉ mục tài liệu được quản lý tách biệt",
        "image": "model_loading",
        "notes": "Bám core/model_initializer.py, models/, index/. Giải thích vì sao có thể đổi model qua cấu hình.",
    },
    {
        "type": "image",
        "title": "Observability: hệ thống có thể quan sát và truy vết",
        "subtitle": "Không chỉ trả lời, hệ thống còn có logging, debug trace, analytics, health check và metrics",
        "image": "observability",
        "notes": "Bám DASHBOARDS.md: analytics, debug, logging, rag_debug; bám API health/metrics.",
    },
    {
        "type": "image",
        "title": "Quality gates: kiểm soát chất lượng trước khi dùng thực tế",
        "subtitle": "Từ kiểm tra đầu vào, kiểm tra nguồn, kiểm thử tự động đến dashboard giám sát",
        "image": "quality_gates",
        "notes": "Bám PDR: input validation, XSS protection, response validator, 310+ tests, health checks.",
    },
    {
        "type": "section",
        "title": "05. Demo hoạt động từng bước",
        "subtitle": "Từ tài liệu nội bộ đến câu trả lời có trích nguồn",
        "notes": "Phần demo cần dễ hiểu, giống một câu chuyện vận hành.",
    },
    {
        "type": "timeline",
        "title": "Demo tổng quan trong 8 bước",
        "steps": ["Chọn kho tri thức", "Đưa tài liệu vào", "Xây chỉ mục", "Đặt câu hỏi", "Tìm tài liệu", "Chọn nguồn", "AI trả lời", "Kiểm chứng nguồn"],
        "notes": "Slide này là bản đồ cho toàn bộ demo.",
    },
    {
        "type": "demo",
        "title": "Demo 1: Quản trị Knowledge Base",
        "question": "Tải tài liệu quy định vào KB nội bộ và xây dựng chỉ mục tìm kiếm.",
        "steps": ["Chọn kho tri thức phù hợp", "Đưa file PDF/DOCX/TXT vào hệ thống", "Hệ thống trích xuất nội dung văn bản", "Chia tài liệu thành đoạn nhỏ; ưu tiên giữ Điều/Khoản/Điểm với văn bản pháp quy", "Tạo dữ liệu tra cứu nhanh và lưu vào kho tìm kiếm"],
        "result": "Kho tri thức sẵn sàng trả lời câu hỏi, không cần huấn luyện lại mô hình AI.",
        "notes": "Nhấn mạnh quy trình cập nhật tri thức đơn giản cho admin.",
    },
    {
        "type": "demo",
        "title": "Demo 2: Câu hỏi về quy định",
        "question": "Ví dụ: Điều kiện để được xét nâng ngạch giảng viên chính là gì?",
        "steps": ["Kiểm tra câu hỏi", "Nhận biết đây là câu hỏi về quy định", "Tìm các đoạn tài liệu liên quan", "Chọn đoạn có căn cứ tốt nhất", "AI tổng hợp thành câu trả lời dễ hiểu"],
        "result": "Trả lời tiếng Việt có cấu trúc, kèm nguồn tài liệu/điều khoản để kiểm chứng.",
        "notes": "Đây là demo phù hợp nhất với bối cảnh học viện.",
    },
    {
        "type": "demo",
        "title": "Demo 3: Câu hỏi chưa rõ hoặc thiếu dữ liệu",
        "question": "Ví dụ: 'nghỉ phép' hoặc câu hỏi không có trong KB.",
        "steps": ["Phát hiện câu hỏi quá chung", "Tìm nguồn liên quan", "Nếu thiếu căn cứ thì không bịa", "Gợi ý hỏi cụ thể hơn", "Admin biết cần bổ sung tài liệu"],
        "result": "Giảm rủi ro AI bịa hoặc suy diễn quá mức, tăng độ tin cậy khi dùng trong môi trường quy định.",
        "notes": "Hội đồng thường quan tâm AI sai thì sao. Slide này trả lời trực tiếp.",
    },
    {
        "type": "image",
        "title": "Analytics Dashboard",
        "subtitle": "Theo dõi số câu hỏi, thời gian phản hồi, KB được dùng, từ khóa phổ biến",
        "image": "analytics",
        "notes": "Analytics biến sản phẩm từ demo thành hệ thống vận hành có đo lường.",
    },
    {
        "type": "image",
        "title": "Debug Dashboard",
        "subtitle": "Theo dõi trace từng bước để phân tích lỗi và tối ưu pipeline",
        "image": "debug",
        "notes": "Nhấn: có khả năng giải thích và debug, không phải hộp đen.",
    },
    {
        "type": "image",
        "title": "RAG Debug Pipeline",
        "subtitle": "Quan sát gần thời gian thực luồng Query → Retrieval → Ranking → Generation qua dashboard debug",
        "image": "rag_debug",
        "notes": "Slide hỗ trợ trình diễn kỹ thuật nếu có thời gian.",
    },
    {
        "type": "section",
        "title": "06. Tính mới & sáng tạo",
        "subtitle": "Tập trung vào nhu cầu thật: dữ liệu nội bộ, tiếng Việt, chi phí thấp, câu trả lời có nguồn",
        "notes": "Phần cạnh tranh điểm sáng tạo.",
    },
    {
        "type": "big_numbers",
        "title": "Bốn điểm mới nổi bật",
        "numbers": [("1", "Chạy nội bộ", "Không cần gửi dữ liệu ra dịch vụ bên ngoài"), ("2", "Ưu tiên tiếng Việt", "Phù hợp cách hỏi và văn bản tiếng Việt"), ("3", "Giữ cấu trúc văn bản", "Ưu tiên Điều/Khoản/Điểm khi tài liệu có cấu trúc pháp quy"), ("4", "Có kiểm tra phản hồi", "Giảm rủi ro trả lời thiếu căn cứ")],
        "notes": "Trình bày chậm, đây là phần ban giám khảo sẽ ghi điểm.",
    },
    {
        "type": "compare",
        "title": "Khác biệt so với cách làm thông thường",
        "left_title": "Tra cứu truyền thống",
        "right_title": "HVHQ RAG Assistant",
        "left": ["Mở từng file", "Tìm từ khóa cứng", "Không hiểu ngữ nghĩa", "Không tổng hợp tự động", "Khó thống kê nhu cầu"],
        "right": ["Hỏi bằng tiếng Việt", "Tìm cả theo ý nghĩa và từ khóa", "Chọn nguồn liên quan nhất", "Tổng hợp kèm nguồn", "Có thống kê và truy vết xử lý"],
        "notes": "So sánh với thực trạng, không cần so với mọi sản phẩm AI trên thị trường.",
    },
    {
        "type": "cards",
        "title": "Sáng tạo trong kỹ thuật phần mềm",
        "subtitle": "Codebase có nhiều thành phần sẵn sàng cho triển khai nội bộ, không chỉ là bản demo",
        "cards": [
            ("Tổ chức rõ ràng", "Các phần hỏi đáp, quản lý tài liệu, mô hình AI và giao diện được tách riêng."),
            ("Dễ triển khai", "Có API, kiểm tra trạng thái hệ thống, metrics và Docker."),
            ("Có kiểm thử", "310+ bài kiểm thử giúp phát hiện lỗi khi nâng cấp."),
            ("Có theo dõi", "Logging, dashboard và trace giúp biết câu hỏi được xử lý ra sao."),
        ],
        "notes": "Nói rõ dự án có chất lượng kỹ thuật để triển khai thật.",
    },
    {
        "type": "section",
        "title": "07. Hiệu quả & khả thi",
        "subtitle": "Giá trị đo được cho người dùng, quản trị và đơn vị triển khai",
        "notes": "Phần này phục vụ tiêu chí ứng dụng thực tế.",
    },
    {
        "type": "big_numbers",
        "title": "Chỉ số kỹ thuật tiêu biểu",
        "numbers": [("CPU", "Không cần GPU", "Phù hợp hạ tầng phổ thông"), ("60+", "API nội bộ", "Nhiều nhóm cổng cho hỏi đáp, quản trị, thống kê, debug"), ("310+", "Bài kiểm thử", "Tự kiểm chứng khi nâng cấp"), ("Multi-KB", "Nhiều kho tri thức", "Thiết kế mở rộng cho nhiều lĩnh vực tài liệu")],
        "notes": "Nếu báo cáo nguồn nêu 343 tests nhưng docs hiện tại nêu 310+, dùng 310+ để an toàn theo codebase docs.",
    },
    {
        "type": "cards",
        "title": "Hiệu quả với người dùng cuối",
        "subtitle": "Từ tìm kiếm thủ công sang hỏi đáp có kiểm chứng",
        "cards": [
            ("Nhanh hơn", "Giảm thời gian mở từng tài liệu và dò từ khóa thủ công."),
            ("Đúng nguồn", "Câu trả lời đi kèm nguồn để kiểm tra lại."),
            ("Dễ dùng", "Chỉ cần trình duyệt trong mạng LAN."),
            ("24/7", "Hỗ trợ tự học, tự tra cứu ngoài giờ hành chính."),
        ],
        "notes": "Dùng ngôn ngữ lợi ích, không chỉ kỹ thuật.",
    },
    {
        "type": "cards",
        "title": "Hiệu quả với quản trị và lãnh đạo",
        "subtitle": "Hệ thống tạo dữ liệu phản hồi để cải tiến tri thức nội bộ",
        "cards": [
            ("Quản lý KB", "Chủ động thêm/xóa/cập nhật tài liệu theo từng lĩnh vực."),
            ("Analytics", "Biết câu hỏi nào lặp lại, lĩnh vực nào cần bổ sung tài liệu."),
            ("Debug", "Truy vết lỗi từng bước, không phụ thuộc cảm tính."),
            ("Triển khai", "Docker, health check, metrics giúp vận hành ổn định."),
        ],
        "notes": "Nêu tác động quản trị để bài không chỉ nói đến người dùng chat.",
    },
    {
        "type": "compare",
        "title": "Hiệu quả kinh tế",
        "left_title": "Dùng AI/API bên ngoài",
        "right_title": "Giải pháp nội bộ",
        "left": ["Chi phí thuê bao/API định kỳ", "Phụ thuộc Internet", "Rủi ro dữ liệu ra ngoài", "Khó kiểm soát phiên bản", "Không tối ưu tài liệu nội bộ"],
        "right": ["Không phí API", "Chạy LAN/offline", "Dữ liệu tự quản", "Chủ động nâng cấp", "KB tùy chỉnh theo đơn vị"],
        "notes": "Không cần đưa con số chi phí nếu chưa có bảng chính thức; so sánh theo cấu phần chi phí.",
    },
    {
        "type": "image",
        "title": "Kiến trúc triển khai",
        "subtitle": "Có thể chạy local, trong LAN hoặc đóng gói Docker với monitoring",
        "image": "deployment",
        "notes": "Slide chứng minh khả thi triển khai, không chỉ chạy máy cá nhân.",
    },
    {
        "type": "section",
        "title": "08. Lộ trình phát triển",
        "subtitle": "Từ sản phẩm dự thi đến nền tảng tri thức nội bộ mở rộng",
        "notes": "Kết nối hiện tại với tương lai.",
    },
    {
        "type": "timeline",
        "title": "Roadmap đề xuất",
        "steps": ["Hiện tại: hỏi đáp, nhớ hội thoại, chọn luồng xử lý, kiểm tra phản hồi", "Giai đoạn tới: xác thực, giới hạn truy cập, nhật ký sử dụng", "Mở rộng: hỗ trợ thêm ngôn ngữ và GPU nếu cần", "Quản trị nâng cao: phân quyền theo đơn vị", "Mục tiêu dài hạn: cổng tri thức nội bộ"],
        "notes": "Trung thực: authentication/rate limiting là planned, không nói đã xong.",
    },
    {
        "type": "cards",
        "title": "Khả năng nhân rộng",
        "subtitle": "Cùng một nền tảng, nhiều knowledge base cho nhiều lĩnh vực",
        "cards": [
            ("Học viện", "Quy chế đào tạo, nội quy, văn bản hướng dẫn, tài liệu học tập."),
            ("Khoa/Bộ môn", "Tài liệu chuyên môn, giáo trình, câu hỏi thường gặp."),
            ("Đơn vị nghiệp vụ", "Quy trình, biểu mẫu, hướng dẫn xử lý công việc."),
            ("Quân chủng", "Mỗi đơn vị triển khai KB riêng, giữ dữ liệu nội bộ."),
        ],
        "notes": "Nêu tính platform: không đóng khung một bộ tài liệu.",
    },
    {
        "type": "section",
        "title": "09. Kết luận",
        "subtitle": "Một giải pháp AI thực dụng: an toàn, hữu ích, có thể triển khai",
        "notes": "Chuẩn bị kết thúc bằng thông điệp mạnh.",
    },
    {
        "type": "cards",
        "title": "Thông điệp gửi Ban Giám khảo",
        "subtitle": "Giá trị của đề tài nằm ở việc giải quyết đúng bài toán thật của đơn vị",
        "cards": [
            ("Đúng nhu cầu", "Tra cứu tài liệu nội bộ nhanh, chính xác, có nguồn."),
            ("Đúng môi trường", "Offline/LAN, CPU, giảm rủi ro dữ liệu rời hệ thống."),
            ("Đúng kỹ thuật", "Tìm tài liệu trước, trả lời sau, có kiểm tra nguồn."),
            ("Đúng hướng mở rộng", "Multi-KB, API, Docker, dashboard, roadmap rõ."),
        ],
        "notes": "Tổng hợp bốn lý do nên đánh giá cao sản phẩm.",
    },
    {
        "type": "quote",
        "title": "Từ kho tài liệu tĩnh đến trợ lý tri thức sống",
        "subtitle": "HVHQ RAG Assistant giúp tri thức nội bộ được tìm thấy, được kiểm chứng và được khai thác hiệu quả hơn mỗi ngày.",
        "bullets": ["An toàn dữ liệu hơn", "Có căn cứ", "Tiết kiệm", "Sẵn sàng nhân rộng"],
        "notes": "Slide kết thúc. Sau đó chuyển sang Q&A hoặc demo trực tiếp.",
    },
    {
        "type": "appendix",
        "title": "Phụ lục: Câu hỏi demo gợi ý",
        "bullets": ["Điều kiện để xét nâng ngạch giảng viên chính là gì?", "Quy định về nghỉ phép năm của cán bộ?", "Sinh viên không đạt học phần thì xử lý như thế nào?", "So sánh điều kiện xét duyệt giữa hai chức danh?", "Tóm tắt quy trình tạo Knowledge Base mới."],
        "notes": "Dùng khi hội đồng yêu cầu demo thêm.",
    },
    {
        "type": "appendix",
        "title": "Phụ lục: Nguồn tài liệu sử dụng",
        "bullets": ["Báo cáo thuyết minh trong thư mục baocaothuyetminh", "README.md", "docs/project-overview-pdr.md", "docs/system-architecture.md", "docs/codebase-summary.md", "docs/project-roadmap.md", "docs/USER_GUIDE.md", "Sơ đồ sinh trong assets/generated và ảnh kiểm thử UI"],
        "notes": "Slide minh bạch nguồn xây dựng deck.",
    },
]


def _font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def _wrap(draw, text, font, max_width):
    words = text.split()
    lines = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _draw_text(draw, xy, text, font, fill, max_width=None, line_gap=8):
    x, y = xy
    lines = _wrap(draw, text, font, max_width) if max_width else text.split("\n")
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += draw.textbbox((0, 0), line, font=font)[3] + line_gap
    return y


def _draw_box(draw, xywh, title, body, fill=(9, 35, 75), outline=(37, 210, 245)):
    x, y, w, h = xywh
    draw.rounded_rectangle((x, y, x + w, y + h), radius=28, fill=fill, outline=outline, width=3)
    _draw_text(draw, (x + 26, y + 22), title, _font(30, True), (37, 210, 245), w - 52)
    _draw_text(draw, (x + 26, y + 78), body, _font(22), (245, 248, 255), w - 52)


def _arrow(draw, start, end):
    sx, sy = start
    ex, ey = end
    draw.line((sx, sy, ex, ey), fill=(255, 198, 74), width=5)
    draw.polygon([(ex, ey), (ex - 18, ey - 10), (ex - 18, ey + 10)], fill=(255, 198, 74))


def create_diagram_images():
    DIAGRAM_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "architecture": {
            "title": "Kiến trúc tổng thể HVHQ RAG Assistant",
            "boxes": [
                ("Frontend", "Web chat, dashboard, quản trị KB"),
                ("FastAPI", "API /ask, /kbs, /analytics, /debug"),
                ("Bộ xử lý AI", "Tìm tài liệu, chọn nguồn, soạn trả lời"),
                ("Mô hình AI", "Ngôn ngữ, tìm kiếm, xếp hạng"),
                ("Chỉ mục", "Kho tra cứu nhanh từ tài liệu nội bộ"),
            ],
            "layout": "chain",
            "file": IMAGES["architecture"],
        },
        "rag_pipeline": {
            "title": "Luồng xử lý câu hỏi RAG",
            "boxes": [
                ("Kiểm tra", "Làm sạch và kiểm tra câu hỏi"),
                ("Hiểu ý", "Xác định dạng câu hỏi"),
                ("Tìm nguồn", "Tìm đoạn tài liệu liên quan"),
                ("Chọn nguồn", "Ưu tiên nguồn sát câu hỏi"),
                ("Trả lời", "Tổng hợp và kèm nguồn"),
            ],
            "layout": "chain",
            "file": IMAGES["rag_pipeline"],
        },
        "semantic_router": {
            "title": "Tự chọn cách xử lý theo loại câu hỏi",
            "boxes": [
                ("General", "Hỏi đáp chung"),
                ("Quy định", "Điều khoản, căn cứ, nguồn trích"),
                ("Technical", "Câu hỏi kỹ thuật"),
                ("Compare", "So sánh nhiều đối tượng"),
                ("Define", "Giải nghĩa khái niệm"),
            ],
            "layout": "hub",
            "file": IMAGES["semantic_router"],
        },
        "indexing": {
            "title": "Xây dựng Knowledge Base",
            "boxes": [
                ("Tài liệu", "PDF, DOCX, TXT"),
                ("Trích xuất", "Lấy nội dung văn bản"),
                ("Chia đoạn", "Ưu tiên Điều/Khoản/Điểm với văn bản pháp quy"),
                ("Gắn dấu vết", "Lưu nguồn, trang, điều khoản"),
                ("Chỉ mục", "Sẵn sàng tra cứu nhanh"),
            ],
            "layout": "chain",
            "file": IMAGES["indexing"],
        },
        "caching": {
            "title": "Cache nhiều tầng giảm độ trễ",
            "boxes": [
                ("Exact", "Trùng câu hỏi"),
                ("Semantic", "Câu hỏi tương tự"),
                ("Dấu vết", "Tái dùng dữ liệu đã xử lý"),
                ("Xếp hạng", "Tái dùng điểm chọn nguồn"),
                ("Trả lời", "Phản hồi nhanh hơn"),
            ],
            "layout": "chain",
            "file": IMAGES["caching"],
        },
        "deployment": {
            "title": "Triển khai trong mạng LAN nội bộ",
            "boxes": [
                ("User", "Trình duyệt trong LAN"),
                ("Server", "FastAPI + static UI"),
                ("Lưu trữ", "Tài liệu, mô hình, chỉ mục tại chỗ"),
                ("Theo dõi", "Trạng thái, số liệu, nhật ký"),
                ("Docker", "Đóng gói triển khai lặp lại"),
            ],
            "layout": "hub",
            "file": IMAGES["deployment"],
        },
        "codebase_layers": {
            "title": "Cấu trúc codebase theo lớp",
            "boxes": [
                ("static/", "Giao diện chat và dashboard"),
                ("routes/", "API hỏi đáp, KB, model, debug"),
                ("core/", "Tìm kiếm, cấu hình, kiểm tra trả lời"),
                ("pipelines/", "Luồng xử lý theo loại câu hỏi"),
                ("models/ + index/", "Mô hình AI và chỉ mục tài liệu"),
            ],
            "layout": "chain",
            "file": IMAGES["codebase_layers"],
        },
        "route_map": {
            "title": "Bản đồ nhóm API trong routes/",
            "boxes": [
                ("/ask", "Hỏi đáp, streaming, phiên hội thoại"),
                ("/kbs", "Quản lý kho tri thức và tài liệu"),
                ("/models", "Danh sách và đổi mô hình AI"),
                ("/debug", "Trace quá trình xử lý"),
                ("/analytics", "Thống kê sử dụng"),
            ],
            "layout": "hub",
            "file": IMAGES["route_map"],
        },
        "query_14_steps": {
            "title": "Query workflow 14 bước",
            "boxes": [
                ("1-3", "Kiểm tra câu hỏi, lấy lịch sử, hiểu ý định"),
                ("4-6", "Chọn pipeline, kiểm tra cache, xử lý câu hỏi"),
                ("7-9", "Tìm tài liệu, tăng điểm nguồn, chọn đoạn tốt"),
                ("10-12", "Gộp ngữ cảnh, áp mẫu trả lời, AI sinh đáp án"),
                ("13-14", "Làm sạch, kiểm tra nguồn, lưu phiên"),
            ],
            "layout": "chain",
            "file": IMAGES["query_14_steps"],
        },
        "kb_lifecycle": {
            "title": "Vòng đời Knowledge Base",
            "boxes": [
                ("Tạo KB", "Đặt tên, mô tả, phân nhóm tài liệu"),
                ("Upload", "Đưa PDF/DOCX/TXT vào hệ thống"),
                ("Xử lý", "Trích xuất và chia đoạn theo cấu trúc"),
                ("Lập chỉ mục", "Tạo dữ liệu tra cứu nhanh"),
                ("Sử dụng", "Hỏi đáp, kiểm chứng, cập nhật lại"),
            ],
            "layout": "chain",
            "file": IMAGES["kb_lifecycle"],
        },
        "observability": {
            "title": "Quan sát và truy vết hệ thống",
            "boxes": [
                ("Analytics", "Câu hỏi, KB, thời gian phản hồi"),
                ("Debug", "Trace từng bước xử lý"),
                ("Logging", "CPU, memory, metrics, cấu hình log"),
                ("RAG Debug", "Theo dõi pipeline qua dashboard"),
                ("Health", "Liveness, readiness, Prometheus metrics"),
            ],
            "layout": "hub",
            "file": IMAGES["observability"],
        },
        "config_state": {
            "title": "Cấu hình và trạng thái dùng chung",
            "boxes": [
                (".env", "Thông số server, model, tìm kiếm"),
                ("RAGConfig", "Nguồn cấu hình tập trung"),
                ("RAGContext", "Container kết nối các dịch vụ"),
                ("AppState", "Cầu nối từ server sang routes"),
                ("Routes", "Dùng chung loader, KB manager, search"),
            ],
            "layout": "chain",
            "file": IMAGES["config_state"],
        },
        "model_loading": {
            "title": "Nạp model và chỉ mục khi cần",
            "boxes": [
                ("Request", "Người dùng hỏi hoặc đổi model"),
                ("Loader", "model_initializer quản lý nạp model"),
                ("Models", "LLM, embedding, reranker"),
                ("Index", "FAISS, BM25, metadata"),
                ("Cache", "Giữ tài nguyên nặng để tái dùng"),
            ],
            "layout": "chain",
            "file": IMAGES["model_loading"],
        },
        "quality_gates": {
            "title": "Các lớp kiểm soát chất lượng",
            "boxes": [
                ("Input", "Pydantic validation, giới hạn đầu vào"),
                ("Retrieval", "Tìm nguồn, lọc trùng, chọn đoạn liên quan"),
                ("Response", "Kiểm tra nguồn và rủi ro suy diễn"),
                ("Tests", "310+ bài kiểm thử tự động"),
                ("Monitoring", "Health check, metrics, debug trace"),
            ],
            "layout": "chain",
            "file": IMAGES["quality_gates"],
        },
    }
    for spec in specs.values():
        img = Image.new("RGB", (1600, 900), (6, 22, 49))
        draw = ImageDraw.Draw(img)
        for r in range(0, 900, 12):
            c = 25 + int(r / 900 * 35)
            draw.line((0, r, 1600, r), fill=(6, c, 75))
        _draw_text(draw, (70, 55), spec["title"], _font(48, True), (245, 248, 255), 1400)
        boxes = spec["boxes"]
        if spec["layout"] == "chain":
            x, y, w, h, gap = 70, 330, 255, 190, 48
            centers = []
            for title, body in boxes:
                _draw_box(draw, (x, y, w, h), title, body)
                centers.append((x + w, y + h // 2))
                x += w + gap
            for i in range(len(centers) - 1):
                _arrow(draw, centers[i], (centers[i][0] + gap - 8, centers[i][1]))
        else:
            _draw_box(draw, (625, 330, 350, 190), "Query", "Câu hỏi tiếng Việt từ người dùng", (12, 19, 34))
            positions = [(80, 190), (80, 585), (1165, 190), (1165, 585), (625, 640)]
            for (title, body), (x, y) in zip(boxes, positions):
                _draw_box(draw, (x, y, 350, 165), title, body)
                _arrow(draw, (800, 425), (x + 175, y + 82))
        img.save(spec["file"])


def add_textbox(slide, x, y, w, h, text, size=24, color=None, bold=False, align=None):
    if not text:
        return None
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    p = tf.paragraphs[0]
    p.text = text
    if align:
        p.alignment = align
    run = p.runs[0]
    run.font.name = "Arial"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color or COLORS["white"]
    return shape


def add_bullets(slide, x, y, w, h, bullets, size=18, color=None):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    for idx, bullet in enumerate(bullets):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.text = bullet
        p.level = 0
        p.font.name = "Arial"
        p.font.size = Pt(size)
        p.font.color.rgb = color or COLORS["muted"]
    return shape


def set_bg(slide, color=COLORS["navy"]):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, index, total):
    add_textbox(slide, 0.45, 0.18, 5.5, 0.25, "HVHQ RAG Assistant | Sáng tạo KH&CN", 8, COLORS["muted"])
    add_textbox(slide, 12.35, 0.18, 0.55, 0.25, f"{index:02d}/{total:02d}", 8, COLORS["muted"], align=PP_ALIGN.RIGHT)


def add_accent(slide):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(7.35), Inches(13.333), Inches(0.15))
    shape.fill.solid()
    shape.fill.fore_color.rgb = COLORS["cyan"]
    shape.line.fill.background()


def add_picture_contain(slide, image_key, x, y, w, h):
    path = IMAGES.get(image_key)
    if not path or not path.exists():
        ph = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        ph.fill.solid()
        ph.fill.fore_color.rgb = COLORS["navy2"]
        ph.line.color.rgb = COLORS["cyan"]
        add_textbox(slide, x + 0.2, y + h / 2 - 0.2, w - 0.4, 0.4, f"Thiếu hình: {image_key}", 16, COLORS["gold"], align=PP_ALIGN.CENTER)
        return
    with Image.open(path) as img:
        iw, ih = img.size
    box_ratio = w / h
    img_ratio = iw / ih
    if img_ratio > box_ratio:
        final_w = w
        final_h = w / img_ratio
        final_x = x
        final_y = y + (h - final_h) / 2
    else:
        final_h = h
        final_w = h * img_ratio
        final_x = x + (w - final_w) / 2
        final_y = y
    slide.shapes.add_picture(str(path), Inches(final_x), Inches(final_y), Inches(final_w), Inches(final_h))


def add_card(slide, x, y, w, h, title, body, color=COLORS["navy2"]):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.color.rgb = COLORS["blue"]
    add_textbox(slide, x + 0.18, y + 0.16, w - 0.36, 0.35, title, 15, COLORS["cyan"], bold=True)
    add_textbox(slide, x + 0.18, y + 0.58, w - 0.36, h - 0.72, body, 11.5, COLORS["white"])


def render_slide(prs, data, index, total):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide)
    add_header(slide, index, total)
    add_accent(slide)
    typ = data["type"]

    if typ == "hero":
        add_textbox(slide, 0.7, 0.65, 7.6, 0.35, data["kicker"], 13, COLORS["gold"], bold=True)
        add_textbox(slide, 0.7, 1.25, 7.8, 1.1, data["title"], 46, COLORS["white"], bold=True)
        add_textbox(slide, 0.75, 2.35, 7.2, 0.95, data["subtitle"], 20, COLORS["muted"])
        add_bullets(slide, 0.9, 4.1, 5.7, 1.1, data["bullets"], 16, COLORS["white"])
        add_picture_contain(slide, data["image"], 9.0, 1.35, 2.8, 2.8)
        add_card(slide, 8.0, 4.55, 4.4, 1.3, "Định vị sản phẩm", "AI hỏi đáp nội bộ tiếng Việt, chạy local, trích nguồn từ tài liệu của đơn vị.")
    elif typ == "quote":
        add_textbox(slide, 0.9, 1.3, 11.6, 1.6, data["title"], 38, COLORS["white"], bold=True, align=PP_ALIGN.CENTER)
        add_textbox(slide, 1.7, 3.05, 10.0, 0.8, data["subtitle"], 19, COLORS["muted"], align=PP_ALIGN.CENTER)
        add_bullets(slide, 3.0, 4.55, 7.6, 0.9, data["bullets"], 17, COLORS["cyan"])
    elif typ == "section":
        add_textbox(slide, 0.95, 2.25, 11.5, 0.9, data["title"], 42, COLORS["white"], bold=True, align=PP_ALIGN.CENTER)
        add_textbox(slide, 2.0, 3.2, 9.4, 0.6, data["subtitle"], 20, COLORS["muted"], align=PP_ALIGN.CENTER)
    elif typ == "cards":
        add_textbox(slide, 0.65, 0.72, 10.5, 0.5, data["title"], 29, COLORS["white"], bold=True)
        add_textbox(slide, 0.68, 1.25, 10.8, 0.35, data["subtitle"], 14, COLORS["muted"])
        coords = [(0.8, 2.05), (6.95, 2.05), (0.8, 4.55), (6.95, 4.55)]
        for (title, body), (x, y) in zip(data["cards"], coords):
            add_card(slide, x, y, 5.55, 1.65, title, body)
    elif typ == "compare":
        add_textbox(slide, 0.65, 0.72, 11.6, 0.55, data["title"], 29, COLORS["white"], bold=True)
        add_card(slide, 0.8, 1.75, 5.65, 4.85, data["left_title"], "\n".join([f"• {x}" for x in data["left"]]), COLORS["dark"])
        add_card(slide, 6.9, 1.75, 5.65, 4.85, data["right_title"], "\n".join([f"• {x}" for x in data["right"]]), COLORS["navy2"])
    elif typ == "big_numbers":
        add_textbox(slide, 0.65, 0.72, 11.6, 0.55, data["title"], 29, COLORS["white"], bold=True)
        n = len(data["numbers"])
        w = 11.7 / n
        for i, (num, title, body) in enumerate(data["numbers"]):
            x = 0.8 + i * w
            add_textbox(slide, x, 1.85, w - 0.25, 0.8, num, 36, COLORS["cyan"], bold=True, align=PP_ALIGN.CENTER)
            add_card(slide, x, 2.82, w - 0.25, 2.8, title, body)
    elif typ == "image":
        add_textbox(slide, 0.65, 0.62, 11.6, 0.5, data["title"], 27, COLORS["white"], bold=True)
        add_textbox(slide, 0.68, 1.12, 11.3, 0.35, data["subtitle"], 13.5, COLORS["muted"])
        add_picture_contain(slide, data["image"], 0.85, 1.68, 11.65, 5.25)
    elif typ == "flow":
        add_textbox(slide, 0.65, 0.72, 11.6, 0.55, data["title"], 29, COLORS["white"], bold=True)
        add_textbox(slide, 0.68, 1.25, 10.8, 0.35, data["subtitle"], 14, COLORS["muted"])
        x = 0.75
        for i, step in enumerate(data["steps"]):
            add_card(slide, x, 3.0, 2.0, 1.15, f"B{i+1}", step)
            if i < len(data["steps"]) - 1:
                add_textbox(slide, x + 2.0, 3.35, 0.35, 0.2, "→", 20, COLORS["gold"], bold=True, align=PP_ALIGN.CENTER)
            x += 2.45
    elif typ == "timeline":
        add_textbox(slide, 0.65, 0.72, 11.6, 0.55, data["title"], 29, COLORS["white"], bold=True)
        y = 1.65
        for i, step in enumerate(data["steps"]):
            add_textbox(slide, 0.9, y, 0.55, 0.35, f"{i+1}", 18, COLORS["cyan"], bold=True, align=PP_ALIGN.CENTER)
            add_card(slide, 1.65, y - 0.12, 10.7, 0.6, step, "")
            y += 0.68
    elif typ == "demo":
        add_textbox(slide, 0.65, 0.72, 11.6, 0.55, data["title"], 28, COLORS["white"], bold=True)
        add_card(slide, 0.85, 1.55, 11.65, 0.9, "Câu hỏi/tình huống", data["question"], COLORS["dark"])
        add_card(slide, 0.85, 2.7, 6.0, 3.2, "Các bước xử lý", "\n".join([f"{i+1}. {s}" for i, s in enumerate(data["steps"])]), COLORS["navy2"])
        add_card(slide, 7.1, 2.7, 5.4, 3.2, "Kết quả mong đợi", data["result"], COLORS["dark"])
    elif typ == "appendix":
        add_textbox(slide, 0.65, 0.72, 11.6, 0.55, data["title"], 29, COLORS["white"], bold=True)
        add_bullets(slide, 1.0, 1.75, 11.1, 4.8, data["bullets"], 17, COLORS["white"])
    return slide


def build_pptx():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    for idx, data in enumerate(SLIDES, 1):
        render_slide(prs, data, idx, len(SLIDES))
    out = OUT_DIR / "hvhq-rag-competition-slides.pptx"
    prs.save(out)
    return out


def slide_to_html(data, idx):
    title = html.escape(data.get("title", ""))
    subtitle = html.escape(data.get("subtitle", ""))
    cls = data["type"]
    body = ""
    if cls in {"hero", "quote", "appendix"}:
        bullets = data.get("bullets", [])
        body = f"<p>{subtitle}</p><ul>" + "".join(f"<li>{html.escape(b)}</li>" for b in bullets) + "</ul>"
    elif cls == "section":
        body = f"<p>{subtitle}</p>"
    elif cls == "cards":
        body = f"<p>{subtitle}</p><div class='grid'>" + "".join(f"<article><h3>{html.escape(t)}</h3><p>{html.escape(b)}</p></article>" for t, b in data["cards"]) + "</div>"
    elif cls == "compare":
        body = f"<div class='compare'><article><h3>{html.escape(data['left_title'])}</h3><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in data['left'])}</ul></article><article><h3>{html.escape(data['right_title'])}</h3><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in data['right'])}</ul></article></div>"
    elif cls == "big_numbers":
        body = "<div class='numbers'>" + "".join(f"<article><b>{html.escape(n)}</b><h3>{html.escape(t)}</h3><p>{html.escape(b)}</p></article>" for n, t, b in data["numbers"]) + "</div>"
    elif cls == "image":
        img = Path(os.path.relpath(IMAGES[data["image"]], OUT_DIR)).as_posix()
        body = f"<p>{subtitle}</p><img src='{html.escape(img)}' alt='{title}' />"
    elif cls == "flow":
        body = f"<p>{subtitle}</p><div class='flow'>" + "".join(f"<span>{html.escape(s)}</span>" for s in data["steps"]) + "</div>"
    elif cls == "timeline":
        body = "<ol class='timeline'>" + "".join(f"<li>{html.escape(s)}</li>" for s in data["steps"]) + "</ol>"
    elif cls == "demo":
        body = f"<div class='demo'><article><h3>Câu hỏi/tình huống</h3><p>{html.escape(data['question'])}</p></article><article><h3>Các bước xử lý</h3><ol>{''.join(f'<li>{html.escape(s)}</li>' for s in data['steps'])}</ol></article><article><h3>Kết quả</h3><p>{html.escape(data['result'])}</p></article></div>"
    return f"<section class='{cls}'><div class='num'>{idx:02d}</div><h1>{title}</h1>{body}<aside>{html.escape(data.get('notes',''))}</aside></section>"


def build_html():
    sections = "\n".join(slide_to_html(s, i) for i, s in enumerate(SLIDES, 1))
    doc = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>HVHQ RAG Assistant - Competition Slides</title>
<style>
:root {{ --navy:#061631; --navy2:#09234b; --cyan:#25d2f5; --gold:#ffc64a; --muted:#b2c2dc; --white:#f5f8ff; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:#020817; color:var(--white); font-family:Arial, Helvetica, sans-serif; overflow:hidden; }}
main {{ height:100vh; width:100vw; scroll-snap-type:y mandatory; overflow-y:auto; }}
section {{ position:relative; min-height:100vh; padding:6vh 7vw; scroll-snap-align:start; background:radial-gradient(circle at 80% 10%, rgba(37,210,245,.22), transparent 35%), linear-gradient(135deg, var(--navy), #030712); border-bottom:4px solid var(--cyan); }}
h1 {{ font-size:clamp(38px, 5.2vw, 76px); line-height:1.02; margin:0 0 24px; max-width:1120px; }}
p {{ font-size:clamp(18px, 1.55vw, 28px); color:var(--muted); max-width:1080px; line-height:1.45; }}
ul, ol {{ font-size:clamp(17px, 1.35vw, 24px); line-height:1.55; color:var(--white); }}
.num {{ position:absolute; right:4vw; top:3vh; color:var(--cyan); font-weight:700; letter-spacing:.12em; }}
.grid, .compare, .numbers, .demo {{ display:grid; gap:22px; margin-top:34px; }}
.grid {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} .compare {{ grid-template-columns:1fr 1fr; }} .numbers {{ grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); }} .demo {{ grid-template-columns:1.1fr 1.35fr 1fr; }}
article {{ background:rgba(9,35,75,.78); border:1px solid rgba(37,210,245,.38); border-radius:24px; padding:24px; box-shadow:0 24px 70px rgba(0,0,0,.25); }}
h3 {{ color:var(--cyan); font-size:clamp(20px, 1.7vw, 30px); margin:0 0 12px; }}
.numbers b {{ display:block; color:var(--gold); font-size:clamp(42px, 5vw, 84px); margin-bottom:12px; }}
.flow {{ display:flex; gap:18px; align-items:center; margin-top:9vh; flex-wrap:wrap; }}
.flow span {{ flex:1; min-width:160px; padding:24px 18px; border-radius:22px; background:rgba(9,35,75,.86); border:1px solid var(--cyan); text-align:center; font-weight:700; }}
.flow span:not(:last-child)::after {{ content:' →'; color:var(--gold); }}
.timeline li {{ margin:12px 0; padding:14px 18px; background:rgba(9,35,75,.75); border-radius:16px; border-left:5px solid var(--cyan); }}
img {{ display:block; max-width:100%; max-height:68vh; margin:26px auto 0; border-radius:22px; border:1px solid rgba(37,210,245,.4); box-shadow:0 30px 90px rgba(0,0,0,.45); background:white; }}
aside {{ position:absolute; left:7vw; bottom:2.3vh; right:7vw; color:#7f91b2; font-size:13px; }}
@media (max-width:900px) {{ body {{ overflow:auto; }} main {{ scroll-snap-type:none; }} .grid,.compare,.numbers,.demo {{ grid-template-columns:1fr; }} section {{ min-height:auto; padding-bottom:90px; }} aside {{ position:static; margin-top:28px; }} }}
</style>
</head>
<body><main>{sections}</main></body></html>"""
    out = OUT_DIR / "hvhq-rag-competition-slides.html"
    out.write_text(doc, encoding="utf-8")
    return out


def build_markdown():
    lines = [
        "---",
        "title: HVHQ RAG Assistant - nguồn tạo slides NotebookLM",
        "date: 2026-05-02",
        "type: competition-slide-source",
        "---",
        "# HVHQ RAG Assistant - Nội dung nguồn cho NotebookLM",
        "",
        "## Mục tiêu",
        "Tạo bộ slides tiếng Việt chuyên nghiệp cho cuộc thi Sáng tạo KH&CN cho cán bộ, giảng viên trẻ và học viên lần thứ ba. Trọng tâm: giải thích dễ hiểu cho ban giám khảo ngoài ngành CNTT rằng sản phẩm giải quyết vấn đề thật, bám sát codebase hiện tại và có khả năng triển khai trong môi trường học viện/quân sự.",
        "",
        "## Thông điệp xuyên suốt",
        "- Chatbot AI HVHQ không phải chatbot online chung chung.",
        "- Đây là trợ lý AI tiếng Việt chạy offline trên CPU, khai thác tài liệu nội bộ và trả lời có trích nguồn.",
        "- Cách giải thích chính: hệ thống tìm tài liệu trước, AI trả lời sau, người dùng kiểm chứng bằng nguồn.",
        "- Deck bám cấu trúc thật của dự án: static, routes, core, pipelines, adapters, models, index, dashboards và tests.",
        "- Giá trị cốt lõi: an toàn dữ liệu hơn, tra cứu có căn cứ, tiết kiệm chi phí, dễ nhân rộng.",
        "",
        "## Hình ảnh/sơ đồ nên dùng",
    ]
    for key, path in IMAGES.items():
        if path.exists():
            lines.append(f"- `{path.relative_to(ROOT).as_posix()}` - {key}")
    lines.extend(["", "## Outline slides chi tiết", ""])
    for idx, slide in enumerate(SLIDES, 1):
        lines.append(f"### Slide {idx:02d}: {slide['title']}")
        if slide.get("subtitle"):
            lines.append(f"**Thông điệp:** {slide['subtitle']}")
        if slide["type"] == "cards":
            lines.append("**Nội dung chính:**")
            for t, b in slide["cards"]:
                lines.append(f"- **{t}:** {b}")
        elif slide["type"] == "compare":
            lines.append(f"**{slide['left_title']}:** " + "; ".join(slide["left"]))
            lines.append(f"**{slide['right_title']}:** " + "; ".join(slide["right"]))
        elif slide["type"] == "big_numbers":
            lines.append("**Các điểm nhấn:**")
            for n, t, b in slide["numbers"]:
                lines.append(f"- **{n} - {t}:** {b}")
        elif slide["type"] == "demo":
            lines.append(f"**Tình huống demo:** {slide['question']}")
            lines.append("**Các bước:**")
            for s in slide["steps"]:
                lines.append(f"- {s}")
            lines.append(f"**Kết quả:** {slide['result']}")
        elif slide["type"] in {"flow", "timeline"}:
            lines.append("**Trình tự:**")
            for s in slide["steps"]:
                lines.append(f"- {s}")
        elif slide.get("bullets"):
            lines.append("**Gạch đầu dòng:**")
            for b in slide["bullets"]:
                lines.append(f"- {b}")
        if slide.get("image"):
            path = IMAGES[slide["image"]]
            if path.exists():
                lines.append(f"**Hình nên dùng:** `{path.relative_to(ROOT).as_posix()}`")
            else:
                lines.append(f"**Hình còn thiếu:** `{path.relative_to(ROOT).as_posix()}`")
        lines.append(f"**Gợi ý lời thuyết trình:** {slide.get('notes', '')}")
        lines.append("")
    lines.extend([
        "## Demo script đề xuất",
        "1. Mở giao diện chính và chọn Knowledge Base.",
        "2. Đặt câu hỏi mẫu: Điều kiện để được xét nâng ngạch giảng viên chính là gì?",
        "3. Chỉ ra câu trả lời hiển thị dạng streaming/gần thời gian thực và nguồn trích dẫn.",
        "4. Mở Analytics Dashboard để chứng minh hệ thống có đo lường sử dụng.",
        "5. Mở Debug Dashboard để chứng minh pipeline có thể truy vết từng bước.",
        "6. Kết luận: hệ thống không chỉ trả lời, mà còn có quản trị tri thức và vận hành.",
        "",
        "## Rủi ro cần nói trung thực khi hỏi đáp",
        "- Authentication/rate limiting đang ở roadmap v2.6, chưa nên nói là hoàn tất.",
        "- Chất lượng câu trả lời phụ thuộc chất lượng tài liệu trong Knowledge Base.",
        "- CPU-only tiết kiệm chi phí nhưng độ trễ sẽ cao hơn triển khai GPU.",
        "- Cần quy trình cập nhật tài liệu và kiểm duyệt KB để bảo đảm câu trả lời đúng.",
    ])
    out = OUT_DIR / "hvhq-rag-notebooklm-source.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def build_summary():
    out = OUT_DIR / "hvhq-rag-brainstorm-summary.md"
    text = """---
title: HVHQ RAG Assistant competition deck brainstorm summary
date: 2026-05-02
type: brainstorm-report
---
# Brainstorm Summary - HVHQ RAG Competition Deck

## Problem
Need Vietnamese professional slides for Sáng tạo KH&CN competition. Audience: judges, leadership, and non-technical members. Need detailed, persuasive, image-rich, demo-oriented deck plus NotebookLM source, written in language understandable to non-IT reviewers and grounded in the current repository structure.

## Evaluated Approaches
| Approach | Pros | Cons |
|---|---|---|
| Short 18-22 slide deck | Focused, good for 10 min | Too little detail for requested report/defense |
| 25-30 slide technical deck | Balanced | Still may miss demo and appendix depth |
| 35+ slide full pitch deck | Detailed, strong for defense, reusable | Can overload short presentation |

## Final Decision
Create expanded pitch-style deck, plus HTML version and NotebookLM markdown. Add dedicated codebase/workflow section so judges can see how the real system is organized and operated.

## Rationale
- Product value is not generic chatbot. Core story: local Vietnamese AI assistant that searches internal documents first, then answers with sources.
- Judges need practical value and workflow first, then simplified architecture, codebase structure, and demo.
- Existing project has real docs, screenshots, API groups, module boundaries, dashboard evidence, and tests; the deck should reflect those rather than stay generic.

## Risks
- Too many slides if talk time short. Mitigation: use 12-15 core slides, keep rest as backup.
- Some metrics differ between report and current docs. Mitigation: use conservative values from current repo docs where conflict exists.
- PPTX cannot carry all speaker notes cleanly via python-pptx. Mitigation: NotebookLM markdown contains detailed notes.

## Outputs
- `hvhq-rag-competition-slides.pptx`
- `hvhq-rag-competition-slides.html`
- `hvhq-rag-notebooklm-source.md`
- `hvhq-rag-brainstorm-summary.md`

## Unresolved Questions
- Exact official talk duration not provided.
- Final author/unit/title text may need manual adjustment if competition form requires exact wording.
"""
    out.write_text(text, encoding="utf-8")
    return out


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    create_diagram_images()
    outputs = [build_pptx(), build_html(), build_markdown(), build_summary()]
    for output in outputs:
        print(output.relative_to(ROOT))


if __name__ == "__main__":
    main()
