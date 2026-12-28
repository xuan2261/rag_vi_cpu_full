# Config Parameters Reference

Tài liệu này ghi nhanh các nơi cấu hình chính, ý nghĩa tham số, và luồng hệ thống xử lý tài liệu/truy vấn. Nguồn ưu tiên là code đang chạy, không phải README cũ.

## 1. Nguồn Cấu Hình

| Nhóm | File | Vai trò |
|---|---|---|
| RAG runtime | `core/config_values.py` | Source of truth cho `.env`, `os.environ`, default RAG |
| App runtime | `app_config.json`, `core/app_config.py` | Lưu model path, UI settings, custom settings |
| Intent routing | `config/intents.yaml`, `core/intent_classifier.py` | Khai báo intent, template, search config |
| Prompt | `prompts/templates.yaml`, `core/prompt_manager.py` | System/user prompt, biến render như `{context}`, `{question}` |
| Logging | `rag_log_config.json`, `core/rag_logger.py` | Log level, nhóm log, auto reload |
| Async search | `core/async_search.py`, `core/rrf_fusion.py` | RAG Fusion, parallel search, RRF scoring |
| Conversation | `core/conversation_memory.py` | Session management, sliding window history |
| CLI | `index_and_run.py` | Build index, chọn KB, host/port, preload |
| API request | `routes/*.py` | Tham số client gửi qua endpoint |

Ghi chú: `DATA_DIR`, `INDEX_DIR`, `STATIC_DIR`, `MODELS_DIR` **là** env vars của `RAGConfig`. Các biến `CHUNK_OVERLAP` và `TOP_K` (không có hậu tố `_DEFAULT`) không phải env vars — dùng `TOP_K_DEFAULT` thay cho `TOP_K`.

## 2. `RAGConfig` Và `.env`

Các biến dưới đây được đọc trực tiếp trong [`core/config_values.py`](../core/config_values.py) (mặc định tối ưu cho **Windows LAN 8 GB RAM CPU-only**):

| Tham số | Default | Ý nghĩa |
|---|---:|---|
| `DATA_DIR` | `./data` | Thư mục chứa tài liệu gốc |
| `INDEX_DIR` | `./index` | Thư mục chứa FAISS & BM25S index |
| `STATIC_DIR` | `./static` | Thư mục giao diện web |
| `MODELS_DIR` | `./models` | Thư mục gốc chứa models |
| `GGUF_PATH` | `models/model/qwen2.5-3b-instruct.Q4_K_M.gguf` | File LLM GGUF |
| `EMB_MODEL` | `models/embedding/vietnamese-bi-encoder` | Thư mục Embedding model (ONNX INT8 hoặc SentenceTransformer) |
| `RERANKER_PATH` | `models/reranker/bge-reranker-v2-m3` | Thư mục Reranker model (ONNX INT8 hoặc CrossEncoder) |
| `LLM_BACKEND` | `auto` | Backend LLM: `auto`, `llama_server`, `llama_cpp` |
| `LLAMA_SERVER_URL` | `""` | URL sidecar `llama-server` (ví dụ `http://127.0.0.1:8081`) |
| `EMBEDDING_BACKEND` | `auto` | Backend embedding: `auto`, `onnx`, `torch` |
| `RERANKER_BACKEND` | `auto` | Backend reranker: `auto`, `onnx`, `torch` |
| `ONNX_QUANT_PREFERENCE` | `int8` | Ưu tiên file ONNX: `int8`, `fp16`, `fp32` |
| `CTX_LEN` | `4096` | Context window token cho LLM (`env` thắng `app_config.json`) |
| `N_GPU_LAYERS` | `0` | Số layer offload GPU, `0` = CPU only |
| `N_THREADS` | physical cores | CPU threads cho LLM |
| `LLM_N_BATCH` | `512` | Batch size inference |
| `LLM_USE_MMAP` | `true` | Memory-map model |
| `LLM_USE_MLOCK` | `false` | Không khóa RAM cứng (an toàn cho máy 8 GB) |
| `LLM_OFFLOAD_KVCACHE` | `true` | Offload KV cache khi có GPU |
| `LLM_KV_CACHE_TYPE` | `q8_0` | Kiểu KV cache: `f16`, `q8_0`, `q4_0` |
| `MAX_TOKENS` | `1500` | Token tối đa cho câu trả lời |
| `TEMPERATURE` | `0.1` | Độ ngẫu nhiên |
| `TOP_P` | `0.9` | Nucleus sampling |
| `REPEAT_PENALTY` | `1.15` | Phạt lặp từ |
| `HOST` | `0.0.0.0` | Địa chỉ server listen |
| `PORT` | `8000` | Cổng server |
| `RATE_LIMIT_ASK_WINDOW_SEC` | `5.0` | Cửa sổ rate-limit cho `/ask` và `/ask/stream` |
| `HYBRID_ALPHA` | `0.65` | Tỷ trọng FAISS trong hybrid score (`0..1`) |
| `BM25_BOOST` | `1.0` | Hệ số tăng/giảm điểm BM25 |
| `TITLE_WEIGHT` | `0.4` | Trọng số xếp hạng theo tiêu đề Điều (`0` = tắt) |
| `LLM_ENABLE_THINKING` | `0` | `1` = cho phép model suy luận trước khi trả lời (chậm trên CPU) |
| `HYBRID_POOL` | `50` | Số candidate mỗi nguồn trước lọc/rerank |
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
| `GRAPH_MERGE_WEIGHT` | `0.3` | Trọng số merge graph |
| `CACHE_ENABLED` | `true` | Bật response cache (cả `/ask` và `/ask/stream`) |
| `CACHE_MAX_ENTRIES` | `500` | Số entry response cache tối đa |
| `CACHE_TTL_SECONDS` | `86400` | TTL response cache (24h) |
| `CACHE_SEMANTIC_THRESHOLD` | `0.88` | Ngưỡng semantic cache hit |
| `CACHE_EMBEDDING_SIZE` | `2000` | Kích thước embedding cache |
| `CACHE_RERANK_SIZE` | `5000` | Kích thước rerank cache |
| `CACHE_RETRIEVAL_TTL` | `1800` | TTL retrieval cache (30 phút) |
| `RERANKER_USE_GPU` | `false` | Chạy reranker trên GPU |
| `RERANKER_USE_FP16` | `true` | Dùng FP16 cho reranker (nếu chạy Torch) |
| `RERANKER_BATCH_SIZE` | `16` | Batch size reranker (ONNX INT8 micro-batch mặc định `4`) |
| `RERANKER_MAX_CANDIDATES` | `10` | Số passage tối đa đưa qua reranker |
| `RERANKER_MIN_SCORE` | `0.2` | Điểm tối thiểu để giữ passage |
| `RERANKER_MIN_PASSAGES` | `3` | Số passage tối thiểu sau rerank |
| `MAX_CONTEXT_TOKENS` | `2048` | Token tối đa của context gửi LLM |
| `MAX_PASSAGE_CHARS` | `3000` | Ký tự tối đa mỗi passage |
| `SUBSECTION_RULES_ENABLED` | `true` | Bật rule giữ/bỏ tiểu mục từ YAML |
| `SUBSECTION_RULES_PATH` | `config/subsection_rules.yaml` | File rule tiểu mục |
| `USE_PARALLEL_SEARCH` | `true` | Chạy FAISS + BM25S song song |
| `PARALLEL_SEARCH_WORKERS` | `4` | Số worker song song |
| `ADAPTIVE_RETRIEVAL` | `true` | Tự cắt passage yếu |
| `ADAPTIVE_SCORE_RATIO` | `0.3` | Cắt passage `< top_score * ratio` |
| `ADAPTIVE_GAP_THRESHOLD` | `0.3` | Cắt khi tụt điểm vượt ngưỡng |
| `ADAPTIVE_MIN_PASSAGES` | `2` | Số passage tối thiểu phải giữ |
| `RETRIEVAL_RETRY_ENABLED` | `false` | Retry retrieval 1 lần khi điểm thấp |
| `RETRIEVAL_RETRY_MIN_SCORE` | `0.2` | Ngưỡng kích hoạt retry |
| `RETRIEVAL_RETRY_POOL_MULTIPLIER` | `1.5` | Hệ số mở rộng pool khi retry |
| `RETRIEVAL_RETRY_TOP_K_MULTIPLIER` | `1.5` | Hệ số mở rộng `top_k` khi retry |
| `SELECTIVE_QUERY_EXPANSION_ENABLED` | `false` | Sinh biến thể query rule-based khi retry |
| `SELECTIVE_QUERY_EXPANSION_MAX_VARIANTS` | `2` | Số biến thể query tối đa khi retry |
| `PARENT_CHILD_EXPANSION_ENABLED` | `true` | Mở rộng đoạn con về Điều gốc (V7.1) |
| `ADAPTIVE_FAST_PATH_ENABLED` | `true` | Bỏ qua reranker khi kết quả đủ tin cậy (V7.1) |
| `CONTEXTUAL_INDEXING_ENABLED` | `true` | Làm giàu metadata khi build index (V7.1) |
| `CONTEXTUAL_RERANKING_ENABLED` | `false` | Đưa text contextual vào reranker |
| `STRICT_MODE` | `false` | Chỉ trả lời khi có đủ căn cứ |
| `CHUNK_SIZE` | `1200` | Kích thước chunk ký tự (chunking điều luật dùng `DEFAULT_CHUNK_SIZE=900` trong `core/chunking.py`) |
| `TOP_K_DEFAULT` | `5` | Top-K mặc định |
| `DEBUG_VERBOSITY` | `compact` | Mức debug: `compact`, `standard`, `verbose` |
| `STRICT_CONFIG_SCHEMA` | `warn` | Xử lý key lạ trong Pydantic config: `warn` hoặc `forbid` |

### 2.1 Biến Môi Trường Cấp Module (V7.1 — ngoài `RAGConfig`)

| Tham số | Default | Module đọc | Ý nghĩa |
|---|---:|---|---|
| `LLAMA_SERVER_ALLOWED_HOSTS` | `127.0.0.1,localhost,::1` | `core/llama_server_client.py` | Allowlist host chống SSRF cho URL `llama-server` |
| `LLM_MODEL_PROFILE` / `LLM_MODEL_NAME` | `""` | `core/config_helpers.py` | Gợi ý profile model khi dùng `llama-server` |
| `ORT_NUM_THREADS` | auto | `core/onnx_embedding.py` | Tự chia số luồng ORT khi chạy kèm `llama-server` |
| `ORT_DISABLE_MEM_ARENA` | `0` | `core/onnx_embedding.py` | Đặt `1` ở chế độ Lite (4–6 GB RAM) để giảm bộ nhớ arena |
| `PARENT_CHILD_MAX_CHARS` | `2400` | `core/parent_child_expander.py` | Giới hạn ký tự khi gộp Điều gốc |
| `PARENT_CHILD_MAX_SIBLINGS` | `4` | `core/parent_child_expander.py` | Số đoạn anh em tối đa khi mở rộng |
| `ADAPTIVE_FAST_PATH_FAISS_MIN` | `0.80` | `core/adaptive_fast_path.py` | Ngưỡng FAISS tối thiểu để vào fast-path |
| `ADAPTIVE_FAST_PATH_MARGIN_MIN` | `0.08` | `core/adaptive_fast_path.py` | Khoảng cách điểm top1–top2 tối thiểu |
| `ADAPTIVE_FAST_PATH_RRF_RATIO` | `1.25` | `core/adaptive_fast_path.py` | Tỷ lệ điểm RRF top1/top2 |
| `ADAPTIVE_FAST_PATH_EXACT_ARTICLE_FAISS_MIN` | `0.68` | `core/adaptive_fast_path.py` | Ngưỡng FAISS khi khớp đúng số Điều |
| `ALLOW_LEGACY_BM25_PICKLE` | `0` | `index_and_run.py` | Fail-closed: `0` chỉ đọc `.bm25s` không pickle |
| `PRELOAD_RERANKER` | `true` | `index_and_run.py` | Đặt `false` ở chế độ Lite để tiết kiệm RAM |
| `WEB_CONCURRENCY` | `1` | `index_and_run.py` | Guardrail đơn tiến trình an toàn cho SSE/session |

## 3. Model Profiles

`MODEL_PROFILES` trong [`core/config_values.py`](../core/config_values.py) override generation theo tên model (hoặc `LLM_MODEL_PROFILE`/`LLM_MODEL_NAME` qua `resolve_model_profile_target()` khi chạy `llama-server`):

| Match | Override chính | Ý nghĩa |
|---|---|---|
| `arcee-vylinh` | `temperature=0.25`, `max_tokens=1024`, `repeat_penalty=1.1`, `max_context_tokens=1500`, `max_passages=4` | Profile riêng cho Arcee/VyLinh |
| `vi-qwen2` | `temperature=0.1`, `max_tokens=1024`, `repeat_penalty=1.15`, `max_context_tokens=1500`, `max_passages=4` | Tối ưu Vi-Qwen2 |
| `qwen3` | `temperature=0.2`, `top_p=0.8`, `top_k=20`, `repeat_penalty=1.1`, `max_tokens=1024`, `strip_thinking=true`, `max_context_tokens=1200`, `max_passages=3` | Non-thinking mode, dùng `system_prompt_qwen3.txt` |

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
- **`/ask` endpoint**: dùng `IntentClassifier` để chọn `prompt_template`, trả metadata `intent`, và (qua `get_intent_aware_config`) override `search_config` (alpha/top_k) khi đủ tự tin. Retrieval chạy qua `_do_retrieval` (`routes/ask_pipeline.py`).
- **`/ask/classify`**: chỉ phân loại intent, không execute retrieval.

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

## 8. Luồng Xử Lý Tài Liệu (V7.1)

Mục tiêu: biến tài liệu thô trong `data/` thành chỉ mục an toàn (không pickle) để tìm kiếm nhanh trên CPU 8 GB RAM.

```text
File PDF/DOCX/TXT/MD
-> trích xuất text (DOCX: giữ bảng biểu, công thức OMML, lời mở đầu)
-> chia chunks theo Chương/Mục/Điều (DEFAULT_CHUNK_SIZE=900)
-> metadata title-scoped role/rank + Contextual Indexing (mặc định bật)
-> embedding vector (ONNX INT8 hoặc SentenceTransformer)
-> lưu FAISS index (.faiss)
-> tạo BM25S dual-field index (.bm25s/, allow_pickle=False, mmap=True)
-> lưu metadata JSON
```

| Bước | File/code | Đầu vào | Đầu ra | Ý nghĩa |
|---|---|---|---|---|
| 1. Đọc tài liệu | `index_and_run.py:load_docs_for_kb` | `data/{kb}/...` | list `{path, text}` | Đọc `.txt`, `.md`, `.docx`, `.pdf` |
| 2. Chunking | `core/chunking.py:legal_chunk_article_based` | text dài | chunks | Chia theo `Chương`/`Mục`/`Điều`, 0%-loss DOCX |
| 3. Metadata | `core/chunking.py` | chunk text | `meta` | Nguồn, số điều, tiêu đề, title-scoped role/rank |
| 4. Embedding | `core/onnx_embedding.py` / ST | text contextual | vector float32 | Biến chữ thành vector ngữ nghĩa |
| 5. FAISS | `faiss.IndexFlatIP` | vectors | `.faiss` | Tìm đoạn gần nghĩa với câu hỏi |
| 6. BM25S | `core/bm25_index.py` | tokens (`đ→d`) | `.bm25s/` | Tìm từ khóa không pickle (`ALLOW_LEGACY_BM25_PICKLE=0`) |
| 7. Metadata JSON | `index/{kb}/...` | chunks + meta | `.json` | Map id trong index về nội dung gốc |

## 9. FAISS, BM25S, Reranker Là Gì

| Thành phần | Hiểu đơn giản | Mạnh ở đâu | Yếu ở đâu |
|---|---|---|---|
| FAISS | Tìm theo ý nghĩa gần nhau | Câu hỏi khác chữ nhưng cùng nghĩa | Có thể bỏ sót số điều/từ khóa chính xác |
| BM25S | Tìm theo từ khóa (`mmap`, `đ→d`) | Nhanh ~0.47 ms/query, khớp chính xác số điều/thuật ngữ | Kém nếu người hỏi diễn đạt khác hoàn toàn |
| Hybrid Search | Trộn FAISS + BM25S | Cân bằng semantic và keyword | Cần chỉnh `HYBRID_ALPHA` (`0.65`), `BM25_BOOST` (`1.0`) |
| Reranker (ONNX INT8) | Chấm lại cặp câu hỏi-passage (micro-batch 4) | Đẩy passage đúng nhất lên đầu | Tốn CPU — đã có Adaptive Fast-Path bỏ qua khi câu rõ ràng |

## 10. Luồng Khi Người Dùng Hỏi (V7.1)

```text
User nhập câu hỏi
-> FastAPI nhận /ask hoặc /ask/stream
-> validate input & rate limit (SQLite)
-> single query encode (dùng chung cho RAGCache -> resolve_kb -> canonical QA -> hybrid_search)
-> chạy FAISS + BM25S song song
-> weighted RRF + role/rank boost (bỏ qua boost với câu comparison/multi-hop)
-> Adaptive Fast-Path (bỏ qua ONNX reranker nếu độ tin cậy cao)
-> Parent-Child Expansion (mở rộng đoạn con về Điều gốc theo query)
-> lọc / dedup / adaptive cut / format context (kept_items_out 1-1 citation)
-> gọi LLM qua llama-server sidecar (cache_prompt: true) hoặc call_llm_locked()
-> clean / validate / sanitize (nh3 trên sync, _StreamingSanitizer trên SSE)
-> lưu RAGCache (cả sync & stream) / history / metrics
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

## 11. Retrieval Config Selection Dễ Hiểu

Hệ thống có 2 lớp chọn retrieval config:

1. `core/query.py:get_pipeline_config` phân biệt câu đơn giản/phức tạp.
   - Simple: `top_k=3`, `max_tokens=1200`.
   - Complex: `top_k=5`, `max_tokens=1500`.
2. `config/intents.yaml` phân loại intent bằng keyword.
   - Câu có `điều`, `khoản`, `quy định` -> thường vào `legal`.
   - Câu có `so sánh`, `khác nhau` -> `comparison`.
   - Câu có `là gì`, `định nghĩa` -> `definition`.

Trong `/ask`, intent ảnh hưởng prompt template và (qua `get_intent_aware_config`) có thể override `search_config` (alpha/top_k) khi classifier đủ tự tin với intent có corpus. Query complexity ảnh hưởng lượng context và độ dài câu trả lời. (Lớp `semantic_router`/`pipelines` cũ đã được xóa.)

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
