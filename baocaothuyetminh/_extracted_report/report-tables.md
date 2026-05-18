## TABLE 1
| Chỉ tiêu kỹ thuật | Mục tiêu đặt ra | Kết quả thực tế |
| --- | --- | --- |
| TTFT - token đầu tiên (P50) | < 10 giây | ~7,6 giây |
| TTFT - token đầu tiên (P95) | < 20 giây | ~18,4 giây |
| Thời gian phản hồi E2E (P50) | < 40 giây | ~38 giây |
| Thời gian phản hồi E2E (P95) | < 80 giây | ~75 giây |
| Tốc độ sinh token trung bình | > 10 tok/s trên CPU | ~14 tok/s |
| Tỷ lệ cache hit | > 30% | ước tính 25-35% |
| Số lượng test tự động | > 300 test | 343 test |
| Độ bao phủ test (coverage) | ≥ 80% | ~80% |
| Số endpoint API | > 50 | 88 endpoint |
| Số người dùng đồng thời | > 10 | Hỗ trợ |
| Chạy offline, không GPU | Bắt buộc | Đáp ứng hoàn toàn |

## TABLE 2
| Giai đoạn | Thời gian | Nội dung chính | Cột mốc kỹ thuật |
| --- | --- | --- | --- |
| v1.x-Nguyên mẫu | Q3/2025 | Xây dựng core RAG cơ bản: FAISS + BM25, FastAPI, tích hợp llama-cpp-python, API /ask cơ bản | RAG đơn giản hoạt động, đủ demo |
| v2.0–2.2- Nền tảng | 12/2025 | Kiến trúc lại toàn bộ: API versioning (/api/v1), Docker Compose, Analytics Dashboard, Conversation Memory v1, Multi-KB support, 156 unit test | 156 test , chuẩn production |
| v2.3 - Tối ưu hóa | 01/2026 | Pipeline optimization: Multi-tier caching 4 tầng, Parallel search (ThreadPool), Advanced RAG (RRF Fusion, CRAG-lite), Legal Graph RAG, 201 unit test | 201 test , hiệu năng tăng ~2x |
| v2.5 - AI nâng cao | 01–02/2026 | Prompt Templates YAML (9 mẫu, hot-reload), Semantic Router (5 pipeline), LangChain Adapter, Response Validator, Streaming SSE, 343 unit test | 343 test , AI assistant đầy đủ |

## TABLE 3
| Tầng | Thành phần | Quy mô | Chức năng chính |
| --- | --- | --- | --- |
| Giao diện (Frontend) | static/ (HTML/JS/CSS) | 4 trang ~10.400 dòng HTML/JS | Chat UI (streaming), Analytics Dashboard, Debug Dashboard, Logging Dashboard. Không phụ thuộc framework JS (vanilla JS thuần) |
| API Layer | routes/ (FastAPI) | 14 module 88 endpoint | Xử lý HTTP request/response, Pydantic validation, điều phối pipeline; hỗ trợ streaming SSE, API versioning /api/v1 |
| Core Engine | core/ | 36 module ~9.900 dòng | Logic RAG, multi-tier cache, hybrid search, conversation memory, semantic router, response validator, prompt manager |
| Pipelines/Adapters | pipelines/, adapters/ | 6 pipeline 1 adapter | Luồng xử lý chuyên biệt theo intent: legal/technical/comparison/definition/general + LangChain adapter |
| Models & Index | models/, index/ | 3 model ~3,6 GB tổng | vi-qwen2-1.5b (~941 MB), vietnamese-bi-encoder (~517 MB), bge-reranker-v2-m3 (~2,1 GB); FAISS + BM25 indices |

## TABLE 4
| Thông số | Session 1 (câu hỏi phức tạp) | Session 2 (câu hỏi đơn giản) |
| --- | --- | --- |
| Câu hỏi | "giảng viên chính cần những điều kiện gì?" | "khi nào thì được miễn điều kiện ngoại ngữ?" |
| Knowledge Base | chucdanh (100 chunks) | chucdanh (100 chunks) |
| Bước 1: Augmented query | ... điều kiện yêu cầu tối thiểu tiêu chuẩn cần có... | ... ngoại ngữ bậc khung 6 bậc yêu cầu... |
| Bước 2: Hybrid fusion | 90 ứng viên tổng (FAISS+BM25) alpha=0.85, bm25_boost=0.5 | 89 ứng viên tổng (FAISS+BM25) alpha=0.85, bm25_boost=0.5 |
| Top FAISS score | 0.581 (chunk #30) | 0.644 (chunk #6) |
| Top BM25 score | 19.85 (chunk #50) | 24.17 (chunk #23) |
| Bước 3: Reranking | 15 đầu vào → 13 đầu ra Top score: 0.991, 0.989, 0.979 | 15 đầu vào → 3 đầu ra Top score: 0.970 (rất tập trung) |
| Thời gian reranking | 7,59 giây | 4,67 giây |
| Context window | 5.873 ký tự / 6.144 prompt | 2.653 ký tự / 2.926 prompt |
| Tokens sinh ra | 338 tokens | 138 tokens |
| Tốc độ sinh token | 141 tok/giây | 144 tok/giây |
| Thời gian LLM | 30,22 giây | 12,67 giây |
| Tổng thời gian E2E | 38,20 giây | 17,62 giây |
| Số nguồn trích dẫn | 5 nguồn | 3 nguồn |

## TABLE 5
| Mô hình | Loại | Định dạng | Kích thước | Vai trò |
| --- | --- | --- | --- | --- |
| vi-qwen2-1.5b-rag | LLM sinh văn bản | GGUF Q4_K_M | ~941 MB | Sinh câu trả lời tiếng Việt; fine-tuned cho RAG; temperature=0.1, max_tokens=1.500 |
| vietnamese-bi-encoder | Embedding ngữ nghĩa | SentenceTransformer | ~517 MB | Tạo vector 768 chiều cho FAISS semantic search; tối ưu tiếng Việt |
| bge-reranker-v2-m3 | Reranker xếp hạng | CrossEncoder FP16 | ~2,1 GB | Rerank top-15 passages; batch_size=16; min_score=0.2; min_passages=2 |

## TABLE 6
| Thành phần | Tối thiểu | Khuyến nghị |
| --- | --- | --- |
| CPU | 4 lõi x86_64 | 8+ lõi Intel/AMD; hỗ trợ AVX2/AVX512 cho llama.cpp tăng tốc |
| RAM | 16 GB | 32 GB (cache lớn, nhiều user đồng thời); thực tế RAM avg ~19,9 GB khi chạy |
| Bộ nhớ lưu trữ | 20 GB SSD | 50+ GB SSD (nhiều knowledge base, logs lâu dài) |
| GPU | Không cần | Tùy chọn - reranker hỗ trợ GPU (RERANKER_USE_GPU=True) |
| Mạng | Không cần Internet | LAN nội bộ cho multi-user deployment |

## TABLE 7
| Tham số | Giá trị mặc định | Ý nghĩa |
| --- | --- | --- |
| HYBRID_ALPHA | 0.85 | Trọng số FAISS so với BM25 (0=full BM25, 1=full semantic); override theo từng pipeline |
| BM25_BOOST | 0.5 | Hệ số tăng cường BM25 score trước khi fusion với FAISS |
| HYBRID_POOL | 50 | Số ứng viên lấy từ mỗi nguồn (FAISS + BM25) trước rerank |
| RERANKER_MAX_CANDIDATES | 15 | Số passage đưa vào reranker sau RRF fusion |
| RERANKER_MIN_SCORE | 0.2 | Ngưỡng điểm tối thiểu; loại passage kém liên quan |
| RERANKER_MIN_PASSAGES | 2 | Số passage tối thiểu phải giữ lại (tránh trả lời không có ngữ cảnh) |
| CACHE_SEMANTIC_THRESHOLD | 0.88 | Cosine similarity tối thiểu để xem câu hỏi là tương đương (cache hit) |
| MAX_TOKENS | 1.500 | Số token tối đa cho câu trả lời LLM |
| CTX_LEN | 16.384 | Tổng context window (prompt + ngữ cảnh + câu trả lời) |
| TEMPERATURE | 0.1 | Nhiệt độ sinh văn bản - thấp = xác định hơn, phù hợp tra cứu pháp lý |
| REPEAT_PENALTY | 1.15 | Phạt lặp từ - giảm hiện tượng câu trả lời bị lặp lại |

## TABLE 8
| Tính năng | Mô tả kỹ thuật | Trạng thái |
| --- | --- | --- |
| Hybrid Search | FAISS (cosine, IndexFlatIP) + BM25 song song ThreadPool; RRF fusion; HYBRID_ALPHA điều chỉnh theo intent | Hoàn thành |
| BGE Reranking | bge-reranker-v2-m3 CrossEncoder FP16; top-15 candidates; batch=16; min_score=0.2; min_passages=2 | Hoàn thành |
| Multi-tier Cache | 4 tầng: exact hash → semantic cosine ≥0.88 → embedding LRU (20K) → rerank LRU (50K); TTL=24h | Hoàn thành |
| Conversation Memory | Sliding window 10 lượt/session; timeout 30 phút; max 1.000 session; auto-cleanup | Hoàn thành |
| Semantic Router | 5 pipeline (legal/technical/comparison/definition/general) với alpha, top_k, template riêng biệt | Hoàn thành |
| Prompt Templates | 9 mẫu YAML (qa_default, qa_legal, qa_technical, qa_comparison, qa_vi_qwen_rag...); hot-reload | Hoàn thành |
| Response Validator | Kiểm tra: hallucination risk, thiếu citation, câu trả lời lặp, độ dài bất thường; logging cảnh báo | Hoàn thành |
| Streaming SSE | Server-Sent Events, từng token real-time; TTFT tracking; graceful error handling | Hoàn thành |
| Multi-KB Support | N knowledge base độc lập; chuyển KB, thêm/xóa/rebuild không cần restart server | Hoàn thành |
| LangChain Adapter | Wrapper cho Retriever và LLM; tích hợp RAG chain với hệ sinh thái LangChain | Hoàn thành |
| Advanced RAG | RRF Fusion (multi-query), CRAG-lite (self-evaluate retrieval), Legal Graph RAG (multi-hop cho văn bản pháp luật) | Hoàn thành |
| Parallel Search | FAISS + BM25 song song ThreadPoolExecutor (4 workers); giảm latency ~30% | Hoàn thành |
| Docker Deployment | Docker Compose; environment variables config; Prometheus metrics endpoint /api/v1/metrics | Hoàn thành |
| Debug Tracing | 14-bước pipeline trace với timestamp, biến trung gian; lưu JSON; xem qua Debug Dashboard | Hoàn thành |

## TABLE 9
| Đối tượng áp dụng | Nội dung Knowledge Base đề xuất | Lợi ích dự kiến |
| --- | --- | --- |
| Cán bộ, giảng viên HVHQ | Quy chế, nội quy, văn bản pháp quy nội bộ; tiêu chuẩn chức danh SQKT; điều lệnh | Tra cứu nhanh quy định, tiết kiệm 10-20 phút/ngày/người |
| Học viên | Giáo trình, tài liệu học tập, câu hỏi ôn thi; nội quy học viên | Hỗ trợ tự học 24/7, giảm tải cho giảng viên |
| Bộ phận hành chính | Biểu mẫu, quy trình hành chính, hướng dẫn nghiệp vụ, thủ tục công văn | Tự động trả lời câu hỏi thường gặp, giảm tải tư vấn |
| Đơn vị kỹ thuật | Tài liệu kỹ thuật vũ khí, trang thiết bị, hướng dẫn bảo trì, sửa chữa | Hỗ trợ kỹ thuật viên ngoài hiện trường |
| Các đơn vị Quân chủng Hải quân | Tài liệu huấn luyện chiến đấu, điều lệnh, quy trình tác chiến | Nhân rộng mô hình, mỗi đơn vị có KB riêng |

## TABLE 10
| Khoản mục chi phí | Giải pháp thương mại thông thường | Chatbot AI HVHQ |
| --- | --- | --- |
| Bản quyền LLM/AI API | 500-2.000 USD/tháng (OpenAI, Azure AI...) | 0 đồng (mã nguồn mở Apache/MIT) |
| Phần cứng GPU | 3.000-15.000 USD/thiết bị (NVIDIA A100/H100) | 0 (chạy CPU phổ thông hiện có) |
| Kết nối Internet chuyên dụng | Cần băng thông ổn định, chi phí duy trì | Không cần (hoàn toàn offline LAN) |
| Chi phí vận hành hàng năm | 10.000-30.000 USD (API + hạ tầng + nhân lực) | Chỉ chi phí điện năng (~150-250W) |
| Bảo mật dữ liệu bổ sung | Cần giải pháp riêng (VPN, mã hóa end-to-end) | Tích hợp sẵn - offline là bảo mật tốt nhất |
| Chi phí đào tạo vận hành | Cao (phụ thuộc vendor nước ngoài) | Thấp (tài liệu đầy đủ, giao diện tiếng Việt) |

## TABLE 11
|  | Khánh Hòa, ngày 06 tháng 3 năm 2026 TM. NHÓM TÁC GIẢ Đại uý Bùi Thanh Xuân |
| --- | --- |
