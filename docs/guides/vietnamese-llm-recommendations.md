# 🇻🇳 KHUYẾN NGHỊ LLM MODELS CHO TIẾNG VIỆT

## 📋 TỔNG QUAN

Danh sách các LLM models nhỏ gọn, tối ưu cho CPU, hỗ trợ tiếng Việt tốt, phù hợp cho RAG system offline.

---

## 🏆 TOP RECOMMENDATIONS (CPU-OPTIMIZED)

### 1. **Qwen2.5-3B-Instruct** ⭐⭐⭐⭐⭐
- **Kích thước**: 3B parameters (~2.2GB GGUF Q4_K_M)
- **Hỗ trợ tiếng Việt**: Xuất sắc
- **CPU Performance**: Rất tốt
- **Context Length**: 32K tokens
- **Download**: 
  ```bash
  # Hugging Face
  huggingface-cli download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf
  
  # Direct link
  https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf
  ```
- **Ưu điểm**: 
  - Hiểu tiếng Việt rất tốt
  - Tốc độ inference nhanh trên CPU
  - Context window lớn
  - Instruction following tốt
- **Nhược điểm**: Đôi khi verbose

### 2. **Qwen2.5-1.5B-Instruct** ⭐⭐⭐⭐
- **Kích thước**: 1.5B parameters (~1.1GB GGUF Q4_K_M)
- **Hỗ trợ tiếng Việt**: Tốt
- **CPU Performance**: Xuất sắc
- **Context Length**: 32K tokens
- **Download**:
  ```bash
  # Hugging Face
  huggingface-cli download Qwen/Qwen2.5-1.5B-Instruct-GGUF qwen2.5-1.5b-instruct-q4_k_m.gguf
  
  # Direct link
  https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf
  ```
- **Ưu điểm**: 
  - Rất nhẹ, chạy mượt trên CPU yếu
  - Tiêu thụ RAM thấp
  - Tốc độ inference rất nhanh
- **Nhược điểm**: Khả năng reasoning hạn chế hơn

### 3. **Phi-3.5-Mini-Instruct** ⭐⭐⭐⭐
- **Kích thước**: 3.8B parameters (~2.4GB GGUF Q4_K_M)
- **Hỗ trợ tiếng Việt**: Tốt
- **CPU Performance**: Tốt
- **Context Length**: 128K tokens
- **Download**:
  ```bash
  # Hugging Face
  huggingface-cli download microsoft/Phi-3.5-mini-instruct-gguf Phi-3.5-mini-instruct-Q4_K_M.gguf
  
  # Direct link
  https://huggingface.co/microsoft/Phi-3.5-mini-instruct-gguf/resolve/main/Phi-3.5-mini-instruct-Q4_K_M.gguf
  ```
- **Ưu điểm**: 
  - Context window rất lớn (128K)
  - Chất lượng output tốt
  - Tối ưu cho instruction following
- **Nhược điểm**: Tiếng Việt không bằng Qwen

### 4. **Gemma-2-2B-Instruct** ⭐⭐⭐
- **Kích thước**: 2B parameters (~1.6GB GGUF Q4_K_M)
- **Hỗ trợ tiếng Việt**: Khá tốt
- **CPU Performance**: Tốt
- **Context Length**: 8K tokens
- **Download**:
  ```bash
  # Hugging Face
  huggingface-cli download google/gemma-2-2b-it-GGUF gemma-2-2b-it-Q4_K_M.gguf
  
  # Direct link
  https://huggingface.co/google/gemma-2-2b-it-GGUF/resolve/main/gemma-2-2b-it-Q4_K_M.gguf
  ```
- **Ưu điểm**: 
  - Nhỏ gọn, chạy nhanh
  - Chất lượng Google
  - Tối ưu hóa tốt
- **Nhược điểm**: Context window ngắn

---

## 🎯 SPECIALIZED VIETNAMESE MODELS

### 1. **Vistral-7B-Chat** ⭐⭐⭐⭐⭐
- **Kích thước**: 7B parameters (~4.1GB GGUF Q4_K_M)
- **Hỗ trợ tiếng Việt**: Xuất sắc (Chuyên biệt)
- **CPU Performance**: Trung bình (cần CPU mạnh)
- **Context Length**: 32K tokens
- **Download**:
  ```bash
  # Hugging Face
  huggingface-cli download Viet-Mistral/Vistral-7B-Chat-GGUF vistral-7b-chat.Q4_K_M.gguf
  
  # Direct link
  https://huggingface.co/Viet-Mistral/Vistral-7B-Chat-GGUF/resolve/main/vistral-7b-chat.Q4_K_M.gguf
  ```
- **Ưu điểm**: 
  - Được fine-tune đặc biệt cho tiếng Việt
  - Hiểu văn hóa và ngữ cảnh Việt Nam
  - Chất lượng output rất cao
- **Nhược điểm**: Cần nhiều RAM và CPU mạnh

### 2. **PhoGPT-7.5B-Instruct** ⭐⭐⭐⭐
- **Kích thước**: 7.5B parameters (~4.5GB GGUF Q4_K_M)
- **Hỗ trợ tiếng Việt**: Xuất sắc (Chuyên biệt)
- **CPU Performance**: Trung bình
- **Context Length**: 4K tokens
- **Download**:
  ```bash
  # Cần convert từ PyTorch sang GGUF
  # Hoặc tìm pre-converted versions trên HuggingFace
  ```
- **Ưu điểm**: 
  - Model Việt Nam phát triển
  - Hiểu sâu tiếng Việt
  - Tối ưu cho văn bản Việt
- **Nhược điểm**: Context window ngắn, cần convert

---

## ⚡ ULTRA-LIGHTWEIGHT OPTIONS

### 1. **TinyLlama-1.1B-Chat** ⭐⭐⭐
- **Kích thước**: 1.1B parameters (~700MB GGUF Q4_K_M)
- **Hỗ trợ tiếng Việt**: Cơ bản
- **CPU Performance**: Xuất sắc
- **Context Length**: 2K tokens
- **Download**:
  ```bash
  huggingface-cli download TinyLlama/TinyLlama-1.1B-Chat-v1.0-GGUF tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf
  ```
- **Ưu điểm**: Cực kỳ nhẹ, chạy trên mọi CPU
- **Nhược điểm**: Khả năng tiếng Việt hạn chế

### 2. **Qwen2-0.5B-Instruct** ⭐⭐⭐
- **Kích thước**: 0.5B parameters (~400MB GGUF Q4_K_M)
- **Hỗ trợ tiếng Việt**: Khá tốt
- **CPU Performance**: Xuất sắc
- **Context Length**: 32K tokens
- **Download**:
  ```bash
  huggingface-cli download Qwen/Qwen2-0.5B-Instruct-GGUF qwen2-0.5b-instruct-q4_k_m.gguf
  ```
- **Ưu điểm**: Cực nhẹ nhưng vẫn hiểu tiếng Việt
- **Nhược điểm**: Khả năng reasoning rất hạn chế

---

## 🛠️ INSTALLATION & SETUP

### Cài đặt llama-cpp-python
```bash
# CPU only
pip install llama-cpp-python

# Với OpenBLAS (tăng tốc CPU)
CMAKE_ARGS="-DLLAMA_BLAS=ON -DLLAMA_BLAS_VENDOR=OpenBLAS" pip install llama-cpp-python

# Với CUDA (nếu có GPU)
CMAKE_ARGS="-DLLAMA_CUBLAS=on" pip install llama-cpp-python
```

### Cấu hình trong RAG system
```python
# Trong index_and_run.py
GGUF_PATH = "models/model/qwen2.5-3b-instruct-q4_k_m.gguf"

# Tối ưu cho CPU
llm = Llama(
    model_path=GGUF_PATH,
    n_ctx=16384,  # Context length
    n_threads=8,  # Số threads CPU
    n_gpu_layers=0,  # CPU only
    verbose=False
)
```

---

## 📊 PERFORMANCE COMPARISON

| Model | Size | RAM Usage | CPU Speed | Vietnamese Quality | Context |
|-------|------|-----------|-----------|-------------------|---------|
| Qwen2.5-3B | 2.2GB | ~4GB | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 32K |
| Qwen2.5-1.5B | 1.1GB | ~2.5GB | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | 32K |
| Vistral-7B | 4.1GB | ~8GB | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 32K |
| Phi-3.5-Mini | 2.4GB | ~5GB | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | 128K |
| Gemma-2-2B | 1.6GB | ~3GB | ⭐⭐⭐⭐ | ⭐⭐⭐ | 8K |

---

## 🎯 RECOMMENDATIONS BY USE CASE

### 🏢 **Production Environment (Balanced)**
- **Primary**: Qwen2.5-3B-Instruct
- **Backup**: Phi-3.5-Mini-Instruct
- **Lý do**: Cân bằng tốt giữa chất lượng và performance

### 💻 **Low-Resource Environment**
- **Primary**: Qwen2.5-1.5B-Instruct
- **Backup**: Qwen2-0.5B-Instruct
- **Lý do**: Chạy mượt trên CPU yếu, RAM thấp

### 🎓 **High-Quality Vietnamese Content**
- **Primary**: Vistral-7B-Chat
- **Backup**: Qwen2.5-3B-Instruct
- **Lý do**: Chất lượng tiếng Việt tối ưu

### ⚡ **Speed-Critical Applications**
- **Primary**: Qwen2.5-1.5B-Instruct
- **Backup**: TinyLlama-1.1B-Chat
- **Lý do**: Tốc độ inference nhanh nhất

---

## 🔧 FINE-TUNING GUIDE

### Chuẩn bị dữ liệu cho domain cụ thể:

```python
# Format dữ liệu training
training_data = [
    {
        "instruction": "Giải thích quy định về chức danh giảng viên",
        "input": "Điều kiện để được bổ nhiệm giảng viên chính là gì?",
        "output": "Theo quy định, giảng viên chính cần đáp ứng các điều kiện sau..."
    }
]
```

### Tools để fine-tuning:
- **Unsloth**: Tối ưu cho fine-tuning nhanh
- **LoRA/QLoRA**: Giảm memory requirements
- **Axolotl**: Framework comprehensive

---

## 📚 ADDITIONAL RESOURCES

- **Hugging Face Vietnamese Models**: https://huggingface.co/models?language=vi
- **GGUF Conversion Tools**: https://github.com/ggerganov/llama.cpp
- **Vietnamese NLP Resources**: https://github.com/VinAIResearch
- **Performance Benchmarks**: https://huggingface.co/spaces/HuggingFaceH4/open_llm_leaderboard

---

## ⚠️ IMPORTANT NOTES

1. **Memory Requirements**: Luôn dự trữ 2x model size cho RAM
2. **CPU Threads**: Tối ưu n_threads = số cores CPU
3. **Context Length**: Giảm nếu gặp OOM errors
4. **Quantization**: Q4_K_M là sweet spot cho chất lượng/size
5. **Vietnamese Support**: Test kỹ với dữ liệu thực tế trước khi deploy

---

*Cập nhật lần cuối: 2025-09-22*
