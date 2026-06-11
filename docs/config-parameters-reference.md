# Config Parameters Reference

Tài liệu này ghi nhanh các nơi cấu hình chính, ý nghĩa tham số, và luồng hệ thống xử lý tài liệu/truy vấn. Nguồn ưu tiên là code đang chạy, không phải README cũ.

## 1. Nguồn Cấu Hình

| Nhóm | File | Vai trò |
|---|---|---|
| RAG runtime | `core/config_values.py` | Source of truth cho `.env`, `os.environ`, default RAG |
| App runtime | `app_config.json`, `core/app_config.py` | Lưu model path, UI settings, custom settings |
| Intent routing | `config/intents.yaml`, `core/intent_classifier.py` | Khai báo intent, pipeline, template, search config |
| Prompt | `prompts/templates.yaml`, `core/prompt_manager.py` | System/user prompt, biến render như `{context}`, `{question}` |
| Logging | `rag_log_config.json`, `core/rag_logger.py` | Log level, nhóm log, auto reload |
| Async search | `core/async_search.py`, `core/rrf_fusion.py` | RAG Fusion, parallel search, RRF scoring |
| Conversation | `core/conversation_memory.py` | Session management, sliding window history |
| CLI | `index_and_run.py` | Build index, chọn KB, host/port, preload |
| API request | `routes/*.py` | Tham số client gửi qua endpoint |

Ghi chú: các biến `DATA_DIR`, `INDEX_DIR`, `CHUNK_OVERLAP`, `TOP_K` (không có hậu tố `_DEFAULT`) có thể xuất hiện trong tài liệu cũ nhưng không phải env vars của `RAGConfig`. Dùng `TOP_K_DEFAULT` thay cho `TOP_K`. Đường dẫn nội bộ hard-code theo project root.

## 2. RAGConfig Và `.env`

Các biến dưới đây được đọc trong `core/config_values.py`.

| Tham số | Default | Ý nghĩa |
|---|---:|---|
| `GGUF_PATH` | `models/model/qwen2.5-3b-instruct.Q4_K_M.gguf` | File LLM GGUF |
| `EMB_MODEL` | `models/embedding/vietnamese-bi-encoder` | Embedding model |
| `RERANKER_PATH` | `models/bge-reranker-v2-m3` | Reranker model |
| `CTX_LEN` | `16384` | Context window token cho LLM. **Env thắng:** `CTX_LEN` (.env) là nguồn chính cho `n_ctx`; `app_config.json` `context_length` chỉ là fallback khi `CTX_LEN` vẫn ở mặc định. |
| `N_GPU_LAYERS` | `0` | Số layer offload GPU, `0` = CPU only |
| `N_THREADS` | physical cores | CPU threads cho llama.cpp |
| `LLM_N_BATCH` | `4096` | Batch size inference |
| `LLM_USE_MMAP` | `true` | Memory-map model để load nhanh hơn |
| `LLM_USE_MLOCK` | `true` | Giữ model trong RAM, giảm swap |
| `LLM_OFFLOAD_KVCACHE` | `true` | Offload KV cache khi có GPU |
| `LLM_KV_CACHE_TYPE` | `q8_0` | Kiểu KV cache: `f16`, `q8_0`, `q4_0`,... |
| `MAX_TOKENS` | `1500` | Token tối đa cho câu trả lời |
| `TEMPERATURE` | `0.1` | Độ ngẫu nhiên, thấp = ổn định hơn |
| `TOP_P` | `0.9` | Nucleus sampling |
| `REPEAT_PENALTY` | `1.15` | Phạt lặp từ |
| `HOST` | `0.0.0.0` | Địa chỉ server listen |
| `PORT` | `8000` | Cổng server |
| `HYBRID_ALPHA` | `0.85` | Tỷ trọng FAISS trong hybrid score, range `0..1` |
| `BM25_BOOST` | `0.5` | Hệ số tăng/giảm điểm BM25 |
| `HYBRID_POOL` | `50` | Số candidate lấy từ mỗi search trước khi lọc |
| `USE_RAG_FUSION` | `false` | Bật RAG Fusion nhiều biến thể query |
| `RRF_K` | `60` | Hằng số Reciprocal Rank Fusion |
| `MAX_QUERY_VARIANTS` | `3` | Số biến thể query tối đa |
| `USE_LLM_QUERY_EXPANSION` | `true` | Dùng LLM mở rộng query khi RAG Fusion bật |
| `USE_CRAG_EVALUATION` | `false` | Bật CRAG-lite đánh giá context |
| `CRAG_THRESHOLD` | `0.5` | Ngưỡng điểm CRAG |
| `CRAG_MAX_RETRIES` | `1` | Số lần retry khi CRAG fail |
| `CRAG_BATCH_SIZE` | `5` | Batch size CRAG |
| `USE_GRAPH_RAG` | `false` | Bật Graph RAG |
| `GRAPH_HOPS` | `2` | Số bước nhảy graph |
| `GRAPH_TOP_K` | `5` | Top-K node graph |
| `GRAPH_MERGE_WEIGHT` | `0.3` | Trọng số merge graph vào kết quả |
| `CACHE_ENABLED` | `true` | Bật response cache |
| `CACHE_MAX_ENTRIES` | `5000` | Số entry cache tối đa |
| `CACHE_TTL_SECONDS` | `86400` | TTL response cache |
| `CACHE_SEMANTIC_THRESHOLD` | `0.88` | Ngưỡng semantic cache hit |
| `CACHE_EMBEDDING_SIZE` | `20000` | Kích thước embedding cache |
| `CACHE_RERANK_SIZE` | `50000` | Kích thước rerank cache |
| `CACHE_RETRIEVAL_TTL` | `1800` | TTL retrieval cache |
| `RERANKER_USE_GPU` | `false` | Chạy reranker trên GPU |
| `RERANKER_USE_FP16` | `true` | Dùng FP16 cho reranker |
| `RERANKER_BATCH_SIZE` | `16` | Batch size reranker |
| `RERANKER_MAX_CANDIDATES` | `15` | Số passage tối đa đưa qua reranker |
| `RERANKER_MIN_SCORE` | `0.2` | Điểm tối thiểu để giữ passage |
| `RERANKER_MIN_PASSAGES` | `3` | Số passage tối thiểu sau rerank |
| `MAX_CONTEXT_TOKENS` | `4096` | Token tối đa của context gửi LLM |
| `MAX_PASSAGE_CHARS` | `3000` | Ký tự tối đa mỗi passage |
| `USE_PARALLEL_SEARCH` | `true` | Chạy FAISS + BM25 song song |
| `PARALLEL_SEARCH_WORKERS` | `4` | Worker cho parallel search |
| `ADAPTIVE_RETRIEVAL` | `true` | Tự cắt passage yếu |
| `ADAPTIVE_SCORE_RATIO` | `0.3` | Passage thấp hơn top score * ratio sẽ bị cắt |
| `ADAPTIVE_GAP_THRESHOLD` | `0.3` | Gap score lớn thì cắt danh sách |
| `ADAPTIVE_MIN_PASSAGES` | `2` | Luôn giữ tối thiểu N passage |
| `STRICT_MODE` | `false` | Chỉ trả lời khi có căn cứ đủ |
| `CHUNK_SIZE` | `1200` | Kích thước chunk ký tự |
| `TOP_K_DEFAULT` | `5` | Top-K mặc định |
| `DEBUG_VERBOSITY` | `compact` | Mức debug: `compact`, `standard`, `verbose` |

Đường dẫn nội bộ hiện hard-code theo project root: `data/`, `index/`, `static/`, `models/`, `models/model/`, `models/embedding/`.

## 3. Model Profiles

`MODEL_PROFILES` trong `core/config_values.py` override generation theo tên model trong path.

| Match trong path | Override chính | Ý nghĩa |
|---|---|---|
| `arcee-vylinh` | `temperature=0.25`, `max_tokens=1024`, `repeat_penalty=1.1` | Profile riêng cho Arcee/VyLinh |
| `vi-qwen2` | `temperature=0.1`, `max_tokens=1024`, `repeat_penalty=1.15` | Tối ưu Vi-Qwen2 |
| `qwen3` | `temperature=0.7`, `top_p=0.8`, `top_k=20`, `max_tokens=1500`, `strip_thinking=true` | Non-thinking mode, strip `<think>` |

Qwen3 còn có context budget riêng: `max_context_tokens=1200`, `max_passages=3`.

## 4. App Config

Các trường này nằm trong `app_config.json`, schema ở `core/app_config.py`.

| Tham số | Ý nghĩa |
|---|---|
| `model_settings.llm_model_path` | LLM đang dùng |
| `model_settings.embedding_model_path` | Embedding model đang dùng |
| `model_settings.reranker_model_path` | Reranker model đang dùng |
| `model_settings.normalize_embeddings` | Chuẩn hóa vector embedding |
| `ui_settings.theme` | `dark` hoặc `light` |
| `ui_settings.default_kb` | KB mặc định trên UI |
| `ui_settings.auto_save_chat` | Tự lưu hội thoại |
| `ui_settings.show_debug_info` | Hiện debug info |
| `ui_settings.force_vietnamese` | Ép trả lời tiếng Việt |
| `ui_settings.use_hybrid_search` | Bật Hybrid Search trên UI |
| `ui_settings.use_reranker` | Bật reranker trên UI |
| `ui_settings.multi_hop_enabled` | Bật multi-hop mặc định |
| `ui_settings.show_citations` | Hiện citation |
| `ui_settings.show_performance_metrics` | Hiện metrics |
| `ui_settings.compact_mode` | Giao diện gọn |
| `debug_enabled` | Bật debug app |
| `performance_tracking` | Theo dõi performance |
| `auto_migration` | Tự migration metadata/index khi cần |
| `custom_settings` | Nơi chứa setting động khác |

## 5. Intent Và Pipeline Config

File: `config/intents.yaml`.

| Intent | Pipeline | Prompt template | Search config |
|---|---|---|---|
| `legal` | `legal` | `qa_legal` | `alpha=0.7`, `top_k=8`, `use_rerank=true` |
| `technical` | `technical` | `qa_technical` | `alpha=0.8`, `top_k=6`, `use_rerank=true` |
| `comparison` | `comparison` | `qa_comparison` | `alpha=0.75`, `top_k=10`, `use_rerank=true` |
| `definition` | `definition` | `qa_default` | `alpha=0.85`, `top_k=4`, `use_rerank=true` |
| `general` | `general` | `qa_default` | `alpha=0.75`, `top_k=5`, `use_rerank=true` |

Routing chung: `default_intent=general`, `confidence_threshold=0.2`, `use_embedding_fallback=false`.

Lưu ý production flow hiện tại:
- **`/ask` endpoint**: dùng `IntentClassifier` chủ yếu để chọn `prompt_template` và trả metadata `intent`. Retrieval chạy qua `_do_retrieval` (`routes/ask_pipeline.py`) + `get_pipeline_config` (simple/complex). Cột `pipeline`/`search_config` per-intent trong YAML HIỆN chưa được answer path dùng (sẽ wire `search_config` vào `_do_retrieval` ở Phase 3; field `pipeline` sẽ bỏ ở Phase 4).
- **`SemanticRouter`**: DEPRECATED, pending removal (Phase 4) — dead trong production.
- **`/ask/classify`**: chỉ phân loại intent, không execute pipeline.

## 6. Prompt Templates

File: `prompts/templates.yaml`.

| Template | Dùng khi |
|---|---|
| `qa_default` | Hỏi đáp chung |
| `qa_legal` | Câu hỏi pháp luật/quy định |
| `qa_technical` | Câu hỏi kỹ thuật/quy trình |
| `qa_with_history` | Có `session_id`, cần history |
| `qa_strict` | Strict mode |
| `qa_force_vietnamese` | Client bật `force_vietnamese` |
| `qa_simple` | Prompt ngắn, streaming/simple |
| `qa_comparison` | So sánh nhiều đối tượng |
| `qa_vi_qwen_rag` | Model path match Vi-Qwen2-RAG |

Biến phổ biến: `{context}`, `{question}`, `{history}`. `PromptManager` render YAML thành system prompt + user prompt trước khi gọi LLM.

## 7. API Và CLI Parameters

### `/ask` và `/ask/stream`

File: `routes/ask.py`.

| Tham số | Default | Ý nghĩa |
|---|---:|---|
| `question` | required | Câu hỏi người dùng |
| `kb` | `default` | Knowledge Base cần hỏi |
| `top_k` | `5` | Số passage cuối muốn lấy |
| `use_hybrid` | `true` | Cờ UI/API, search chính vẫn dùng hybrid trong pipeline |
| `use_reranker` | `true` | Bật reranker sau retrieval |
| `multi_hop` | `false` | Tách câu hỏi phức tạp thành sub-query |
| `llm_model` | `null` | Override LLM path cho request |
| `emb_model` | `null` | Override embedding path cho request |
| `force_vietnamese` | `false` | Chọn template ép tiếng Việt |
| `include_debug` | `false` | Trả thêm debug summary |
| `session_id` | `null` | Dùng conversation memory |

### CLI

File: `index_and_run.py`.

| Tham số | Ý nghĩa |
|---|---|
| `--build-index` | Build/rebuild index rồi thoát |
| `--kb` | Chọn KB khi build index, default `default` |
| `--host` | Override host từ config |
| `--port` | Override port từ config |
| `--no-preload` | Không preload model lúc start |

### Các endpoint cấu hình khác

| Endpoint | Tham số chính | Ý nghĩa |
|---|---|---|
| `POST /models/change` | `model_type`, `model_path` | Đổi LLM hoặc embedding |
| `POST /kbs` | `name`, `display_name`, `description` | Tạo KB |
| `DELETE /kbs/{kb_name}` | `force` | Xóa KB, có/không ép xóa |
| `POST /build-index` | `kb` | Build index qua API |
| `POST /embedding/models/validate` | `model_path` | Kiểm tra embedding model |
| `GET /api/analytics/timeseries` | `period`, `limit` | Thống kê theo thời gian |
| `GET /api/analytics/export` | `format` | Export `json` hoặc `csv` |

## 8. Luồng Xử Lý Tài Liệu

Mục tiêu: biến tài liệu thô trong `data/` thành index để tìm kiếm nhanh.

```text
File PDF/DOCX/TXT/MD
-> trích xuất text
-> chia thành chunks
-> thêm metadata
-> embedding vector
-> lưu FAISS index
-> tạo BM25 keyword index
-> lưu metadata JSON
```

Chi tiết ngắn:

| Bước | File/code | Đầu vào | Đầu ra | Ý nghĩa |
|---|---|---|---|---|
| 1. Đọc tài liệu | `index_and_run.py:load_docs_for_kb` | `data/{kb}/...` | list `{path, text}` | Đọc `.txt`, `.md`, `.docx`, `.pdf` |
| 2. Chunking | `core/chunking.py:legal_chunk_article_based` | text dài | chunks | Chia theo `Điều`, giữ cấu trúc pháp quy |
| 3. Metadata | `core/chunking.py` | chunk text | `meta` | Lưu source, số điều, tiêu đề, role/rank |
| 4. Embedding | `SentenceTransformer.encode` | text từng chunk | vector float32 | Biến chữ thành vector ngữ nghĩa |
| 5. FAISS | `faiss.IndexFlatIP` | vectors | `.faiss` | Tìm đoạn gần nghĩa với câu hỏi |
| 6. BM25 | `BM25Okapi` | tokens từng chunk | `.pkl` | Tìm đoạn khớp từ khóa |
| 7. Metadata JSON | `meta_*.json` hoặc KB path mới | chunks + meta | `.json` | Map id trong index về nội dung thật |

Ví dụ dễ hiểu: tài liệu 100 trang không đưa nguyên vào LLM. Hệ thống cắt thành nhiều đoạn nhỏ có nhãn nguồn. Mỗi đoạn được lưu 2 kiểu: vector cho FAISS và token keyword cho BM25.

## 9. FAISS, BM25, Reranker Là Gì

| Thành phần | Hiểu đơn giản | Mạnh ở đâu | Yếu ở đâu |
|---|---|---|---|
| FAISS | Tìm theo ý nghĩa gần nhau | Câu hỏi khác chữ nhưng cùng nghĩa | Có thể bỏ sót số điều/từ khóa chính xác |
| BM25 | Tìm theo từ khóa xuất hiện trong văn bản | Tốt với số điều, tên riêng, thuật ngữ đúng chữ | Kém nếu người hỏi diễn đạt khác |
| Hybrid Search | Trộn FAISS + BM25 | Cân bằng semantic và keyword | Cần chỉnh `HYBRID_ALPHA`, `BM25_BOOST` |
| Reranker | Chấm lại từng cặp câu hỏi-passage | Đẩy passage đúng nhất lên đầu | Tốn thời gian hơn search thô |

Hybrid score hiện tính theo ý tưởng:

```text
score = HYBRID_ALPHA * faiss_score
      + (1 - HYBRID_ALPHA) * BM25_BOOST * bm25_score
```

Nếu `HYBRID_ALPHA` cao, hệ thống tin FAISS hơn. Nếu thấp, BM25 có tiếng nói hơn.

## 10. Luồng Khi Người Dùng Hỏi

```text
User nhập câu hỏi
-> FastAPI nhận `/ask` hoặc `/ask/stream`
-> validate input
-> kiểm tra cache
-> load embedding/LLM/index nếu chưa có
-> chuẩn hóa và mở rộng query
-> chọn pipeline/top_k theo độ phức tạp
-> chạy FAISS + BM25
-> gộp điểm hybrid
-> boost/penalty theo role/rank nếu có
-> rerank passage
-> lọc/deduplicate/adaptive cut
-> format context có citation [1], [2]
-> chọn prompt template
-> gọi LLM sinh trả lời
-> clean/validate response
-> tạo citations
-> lưu cache/history/metrics
-> trả kết quả cho UI/API
```

Chi tiết theo pha:

| Pha | Làm gì | File chính |
|---|---|---|
| Validate | Kiểm tra `question`, `kb`, `top_k`; chặn path traversal ở KB | `routes/ask.py:AskReq` |
| Cache | Nếu câu hỏi/KB đã có đáp án phù hợp thì trả ngay | `routes/ask.py`, `core/cache.py` |
| Canonical QA | Nếu có câu hỏi-trả lời chuẩn trong `canon_qa.csv`, trả trực tiếp | `core/qa.py` |
| Retrieval | Tìm passage liên quan bằng hybrid search | `routes/ask.py:_do_retrieval`, `core/pipeline_executor.py` |
| Multi-hop | Nếu bật, tách câu hỏi thành 1-3 sub-query rồi tìm từng sub-query | `core/query.py`, `core/search.py` |
| Rerank | Cross-encoder chấm lại passage | `core/pipeline_executor.py:rerank_passages` |
| Context format | Cắt vừa token budget, giữ source/article/citation | `core/search.py:format_context_with_token_limit` |
| Prompt | Chọn template theo model/history/intent/strict mode | `routes/ask.py:_build_prompts` |
| Generate | Gọi llama.cpp `create_chat_completion` | `routes/ask.py`, `core/model_initializer.py` |
| Validate answer | Kiểm tra citation, echo, hallucination risk, article reference | `core/response_validator.py` |
| Response | Trả `answer`, `citations`, `mode`, `kb`, `intent`, optional `debug` | `routes/ask.py` |

## 11. Pipeline Selection Dễ Hiểu

Hệ thống có 2 lớp chọn pipeline:

1. `core/query.py:get_pipeline_config` phân biệt câu đơn giản/phức tạp.
   - Simple: `top_k=3`, `max_tokens=1200`.
   - Complex: `top_k=5`, `max_tokens=1500`.
2. `config/intents.yaml` phân loại intent bằng keyword.
   - Câu có `điều`, `khoản`, `quy định` -> thường vào `legal`.
   - Câu có `so sánh`, `khác nhau` -> `comparison`.
   - Câu có `là gì`, `định nghĩa` -> `definition`.

Trong `/ask`, intent chủ yếu ảnh hưởng prompt template. Query complexity ảnh hưởng lượng context và độ dài câu trả lời. Cột `pipeline`/`search_config` per-intent trong `config/intents.yaml` HIỆN chưa được answer path dùng (`SemanticRouter`/`pipelines` deprecated, pending removal — Phase 4); `search_config` sẽ được wire vào `_do_retrieval` ở Phase 3.

## 12. Context Biến Thành Prompt Như Thế Nào

Sau retrieval, passage được format thành context dạng:

```text
[1] Điều 12. Tên điều - ten-tai-lieu.docx
Nội dung đoạn liên quan...

[2] Điều 15. Tên điều - ten-tai-lieu.docx
Nội dung đoạn liên quan...
```

Sau đó template trong `prompts/templates.yaml` render thành:

```text
System prompt = luật trả lời, cách citation, không bịa
User prompt = context + question
```

LLM chỉ nên trả lời dựa trên context đã đưa vào prompt. Citation `[1]`, `[2]` trỏ về passage tương ứng, rồi API tạo danh sách `citations` từ metadata.

## 13. Streaming Và Non-streaming

| Mode | Endpoint | Cách trả |
|---|---|---|
| Non-streaming | `POST /ask` | Chờ LLM sinh xong rồi trả JSON |
| Streaming | `POST /ask/stream` | Trả từng phần qua SSE để UI hiện real-time |

Hai mode dùng chung retrieval/prompt logic. Khác chủ yếu ở cách gửi output về client.

## 14. Chống Bịa Và Điều Chỉnh Độ Tin Cậy

Mục tiêu: nếu passage tìm được yếu hoặc không đúng câu hỏi, hệ thống nên trả "Không tìm thấy..." thay vì ép LLM suy đoán. Có 5 lớp kiểm soát chính.

```text
Retrieval score thấp
-> reranker lọc passage
-> low-confidence guard
-> strict/prompt bắt chỉ dùng context
-> response validator kiểm tra answer
-> retry/fallback nếu answer lỗi
```

### 14.1 Các Điểm Chặn Bịa

| Lớp | File/code | Tác dụng |
|---|---|---|
| Reranker threshold | `core/pipeline_executor.py:rerank_passages` | Giữ passage có `rerank_score >= RERANKER_MIN_SCORE` |
| Low-confidence mark | `core/pipeline_executor.py` | Nếu best rerank score `< 0.35`, gắn `low_confidence=true` |
| Very-low guard | `routes/ask.py:_is_very_low_confidence_context` | Nếu passage vừa bị mark low-confidence vừa có max score `< 0.01`, không gọi LLM, trả not-found |
| Adaptive retrieval | `routes/ask.py:_do_retrieval` | Cắt passage yếu theo ratio/gap để tránh nhét context nhiễu |
| Strict prompt | `STRICT_MODE`, `qa_strict`, `prompts/templates.yaml` | Bắt LLM chỉ trả lời khi có đủ căn cứ |
| Response validation | `core/response_validator.py` | Bắt lỗi missing citation, echo, hallucination phrases, reference sai điều |
| Retry/fallback | `validate_and_retry_response` | Retry bằng prompt đơn giản hoặc trích dòng từ context |

Điểm quan trọng: `rerank_score` là điểm tương quan của reranker, không phải xác suất đúng tuyệt đối. Cần test bằng bộ câu hỏi thật khi chỉnh ngưỡng.

### 14.2 Tham Số Nên Chỉnh Qua `.env`

| Mục tiêu | Tham số | Tăng lên thì | Giảm xuống thì |
|---|---|---|---|
| Lọc passage yếu sớm | `RERANKER_MIN_SCORE` | Ít nhiễu, ít bịa hơn, dễ thiếu nguồn hơn | Recall cao hơn, nhưng dễ đưa passage yếu vào LLM |
| Đảm bảo vẫn có context tối thiểu | `RERANKER_MIN_PASSAGES` | LLM có nhiều ngữ cảnh hơn, có thể nhiễu hơn | Ít context hơn, nhanh hơn, nhưng dễ thiếu căn cứ |
| Cắt passage yếu sau rerank | `ADAPTIVE_RETRIEVAL` | `true` sẽ tự bỏ bớt passage kém | `false` giữ nhiều passage hơn |
| Siết theo top score | `ADAPTIVE_SCORE_RATIO` | Cắt mạnh hơn các passage xa top score | Giữ nhiều passage hơn |
| Siết theo khoảng cách điểm | `ADAPTIVE_GAP_THRESHOLD` | Cắt sớm khi điểm tụt mạnh | Ít cắt hơn |
| Bắt trả lời có căn cứ | `STRICT_MODE` | Ít bịa hơn, có thể từ chối nhiều hơn | Trả lời linh hoạt hơn |
| Giảm sáng tạo của LLM | `TEMPERATURE` | Thấp hơn sẽ ổn định hơn | Cao hơn dễ diễn đạt phong phú nhưng rủi ro bịa cao hơn |
| Giới hạn context | `MAX_CONTEXT_TOKENS`, `MAX_PASSAGE_CHARS` | Context gọn hơn, ít nhiễu hơn | Context rộng hơn, dễ chứa thông tin cần nhưng cũng dễ nhiễu |

Preset an toàn khi ưu tiên không bịa:

```env
STRICT_MODE=true
TEMPERATURE=0.05
RERANKER_MIN_SCORE=0.3
RERANKER_MIN_PASSAGES=2
ADAPTIVE_RETRIEVAL=true
ADAPTIVE_SCORE_RATIO=0.45
ADAPTIVE_GAP_THRESHOLD=0.2
```

Preset cân bằng recall/chất lượng:

```env
STRICT_MODE=false
TEMPERATURE=0.1
RERANKER_MIN_SCORE=0.2
RERANKER_MIN_PASSAGES=3
ADAPTIVE_RETRIEVAL=true
ADAPTIVE_SCORE_RATIO=0.3
ADAPTIVE_GAP_THRESHOLD=0.3
```

### 14.3 Ngưỡng Đang Hard-code

Các ngưỡng này hiện không chỉnh bằng `.env`; muốn đổi phải sửa code. Xem [UPGRADE_RECOMMENDATIONS.md](./UPGRADE_RECOMMENDATIONS.md) để biết đề xuất đưa các ngưỡng này thành config.

| Ngưỡng | File | Giá trị | Ý nghĩa |
|---|---|---:|---|
| `LOW_CONFIDENCE_THRESHOLD` | `core/pipeline_executor.py` | `0.35` | Best rerank score thấp hơn thì mark passage `low_confidence` |
| Very-low context threshold | `routes/ask.py:_is_very_low_confidence_context` | `0.01` | Max score thấp hơn và đã bị mark low-confidence thì trả not-found trước khi gọi LLM |
| False not-found retry | `core/response_validator.py` | `top_rerank_score > 0.9` | Nếu LLM nói không tìm thấy nhưng context rất mạnh, retry |
| Missing citation retry | `core/response_validator.py` | `top_rerank_score > 0.7` | Nếu context tốt nhưng answer thiếu citation, retry |
| Retry temperature | `core/response_validator.py` | `0.05` | Retry dùng nhiệt độ thấp để giảm bịa |
| Fallback skip score | `core/response_validator.py:_build_fallback_answer` | `< 0.01` | Không dùng passage quá yếu khi dựng fallback |

Nếu muốn hệ thống từ chối nhiều hơn khi passage yếu, điểm nên cân nhắc là đưa `LOW_CONFIDENCE_THRESHOLD` và very-low threshold thành config trong `RAGConfig`, hoặc nâng logic not-found từ `< 0.01` lên mức thực nghiệm như `0.15-0.25`. Làm vậy phải test kỹ vì có thể làm mất câu trả lời đúng nhưng passage bị reranker chấm thấp.

### 14.4 Cách Đọc Debug Khi Nghi Bị Bịa

| Dấu hiệu | Nơi xem | Diễn giải |
|---|---|---|
| `mode=low_confidence_not_found` | response JSON/debug | Hệ thống đã chặn trước LLM vì context quá yếu |
| `rerank_score` thấp | debug session/log rerank | Passage không đủ khớp câu hỏi |
| `low_confidence=true` | debug context items | Reranker đã đánh dấu context yếu |
| Answer không có `[1]`, `[2]` | response validator/log | Thiếu citation, có thể retry hoặc bị normalize |
| Answer nhắc điều không có trong context | `validate_article_references` | Có rủi ro hallucinated article |
| Citation bị sửa/clamp | `core/text_processing.py` actions | Hệ thống đã chỉnh citation vượt range |

### 14.5 Quy Tắc Vận Hành

- Nếu câu hỏi ngoài KB: ưu tiên trả "Không tìm thấy thông tin này trong tài liệu hiện có."
- Nếu passage top yếu: không nên tăng `MAX_TOKENS`; cần chỉnh retrieval/rerank hoặc rebuild index.
- Nếu answer bịa dù passage yếu: bật `STRICT_MODE`, giảm `TEMPERATURE`, tăng `RERANKER_MIN_SCORE`.
- Nếu answer hay từ chối dù tài liệu có: giảm `RERANKER_MIN_SCORE`, tăng `HYBRID_POOL`, kiểm tra embedding/index và KB đang chọn.
- Nếu citation sai: kiểm tra `prompts/templates.yaml` và `core/response_validator.py`, không chỉ chỉnh LLM params.

## 15. Cấu Hình Nên Đụng Khi Tối Ưu

| Mục tiêu | Tham số nên xem | Gợi ý |
|---|---|---|
| Trả lời nhanh hơn | `MAX_TOKENS`, `MAX_CONTEXT_TOKENS`, `RERANKER_MAX_CANDIDATES` | Giảm dần, test chất lượng |
| Tìm đúng hơn | `HYBRID_ALPHA`, `BM25_BOOST`, `HYBRID_POOL`, `top_k` | Tăng pool/top_k có thể chậm hơn |
| Ít hallucination hơn | `STRICT_MODE`, prompt templates, `RERANKER_MIN_SCORE`, `ADAPTIVE_RETRIEVAL`, `ADAPTIVE_SCORE_RATIO`, `ADAPTIVE_GAP_THRESHOLD` | Siết context, citation và passage score |
| CPU đỡ tải | `N_THREADS`, `LLM_N_BATCH`, `CTX_LEN` | Phù hợp số core/RAM |
| Cache tốt hơn | `CACHE_SEMANTIC_THRESHOLD`, `CACHE_TTL_SECONDS` | Threshold quá thấp dễ trả nhầm |

## 16. Tóm Tắt Một Câu

Hệ thống đọc tài liệu thành chunks, biến chunks thành FAISS vector index và BM25 keyword index; khi hỏi, nó tìm các đoạn liên quan, rerank, nén thành context có citation, đưa vào prompt, rồi LLM sinh câu trả lời tiếng Việt dựa trên context đó.

## 17. Câu Hỏi Chưa Rõ

Không có.
