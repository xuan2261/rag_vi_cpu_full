# Chatbot RAG tiếng Việt (CPU-only, offline, LAN) — Bản đầy đủ

Dự án chạy **hoàn toàn offline**, ưu tiên **tiếng Việt**, **CPU-only**, dùng **llama-cpp-python** (GGUF) + **FAISS** + **Sentence-Transformers**.

## Tính năng chính
- RAG với **FAISS in-process** (không cần DB vector server).
- **UI tiếng Việt**: có nút **“Luôn trả lời tiếng Việt”** và System Prompt chuẩn.
- **Q&A chuẩn**: trả lời tức thì nếu câu hỏi khớp ngữ nghĩa (cosine) ≥ ngưỡng.
- Gói **script offline**: cài đặt, tải model/embedding, build index, chạy dịch vụ.
- Mẫu **systemd service** và **Nginx reverse proxy** (tùy chọn).
- Ví dụ tài liệu ở `data/sample_quy_che.txt` để test ngay.

## Cấu trúc
```
rag_vi_cpu_full/
├─ README.md
├─ requirements.txt
├─ .env.example
├─ setup_offline.sh           # Linux/macOS
├─ setup_offline.ps1          # Windows
├─ scripts/
│  ├─ download_models.sh
│  ├─ download_models.ps1
│  ├─ download_wheels.sh
│  ├─ download_wheels.ps1
│  ├─ run_dev.sh
│  ├─ run_dev.ps1
│  └─ rebuild_index.sh
├─ index_and_run.py           # FastAPI + FAISS + llama-cpp-python
├─ system_prompt_vi.txt
├─ canon_qa.csv
├─ static/
│  └─ index.html              # UI tiếng Việt
├─ data/
│  ├─ README.md
│  └─ sample_quy_che.txt      # tài liệu mẫu để test
├─ index/
│  └─ README.md
├─ models/
│  └─ README.md               # link tải GGUF & gợi ý lượng tử
├─ services/
│  ├─ rag_vi_cpu.service      # systemd
│  └─ nginx_example.conf      # reverse proxy (tùy chọn)
├─ tools/
│  ├─ pdf_to_txt.py           # tiện ích chuyển PDF -> TXT (dùng pypdf)
│  └─ ocr_stub.txt            # gợi ý công cụ OCR nếu PDF là ảnh
├─ security/
│  └─ README.md               # ghi chú phân quyền/tường lửa
└─ wheels/                    # (tùy chọn) bỏ wheel offline ở đây
```

## Chạy nhanh (demo)
1) Giải nén gói.
2) Tải mô hình GGUF và embedding (xem `models/README.md` và `scripts/download_models.sh`).
3) Cài offline:
```bash
bash setup_offline.sh

pip install -r requirements.txt

pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```
4) (Tùy chọn) sửa `.env` từ `.env.example` nếu cần.
5) Xây chỉ mục + chạy API:
```bash
source .venv/bin/activate

.\.venv\Scripts\Activate
python index_and_run.py
# Mở trình duyệt: http://<IP_máy_chủ>:8008/static/index.html
http://127.0.0.1:8008/static/index.html
```



# Chatbot RAG tiếng Việt (CPU-only, offline, LAN) — v6
ĐÃ THÊM: Hybrid (FAISS+BM25), Reranker (BGE v2), Multi-DB, Multi-hop.


# 1) Cài offline
bash setup_offline.sh
source .venv/bin/activate

# 2) (Tuỳ chọn) sắp xếp tài liệu theo DB:
#    data/default/ (mặc định: file nằm trực tiếp trong data/)
#    data/khathi/, data/daotao/, ...

# 3) Build index cho từng DB
python index_and_run.py --build-index --kb default
python index_and_run.py --build-index --kb chucdanh    # nếu có

# 4) Chạy server
python index_and_run.py
# Mở: http://<IP_máy_chủ>:8008/static/index.html
