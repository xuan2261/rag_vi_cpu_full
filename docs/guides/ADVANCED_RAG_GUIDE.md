# 🚀 Advanced RAG System - Comprehensive Guide

## Tổng quan

Hệ thống RAG đã được nâng cấp với các tính năng monitoring và debugging tiên tiến:

- **🔍 Advanced Logging System**: Logging chi tiết với nhiều mức độ và hot-reload config
- **📊 Model Performance Tracking**: Theo dõi hiệu suất từng model với metrics chi tiết
- **🐛 Step-by-Step Debugging**: Debug pipeline với breakpoints và tracing
- **📈 Performance Analytics**: Phân tích và so sánh hiệu suất models
- **🎯 Quality Analysis**: Đánh giá chất lượng câu trả lời và citations
- **📁 Organized Model Structure**: Cấu trúc thư mục models rõ ràng và dễ quản lý

## 🏃‍♂️ Khởi chạy nhanh

### 1. Thiết lập thư mục models
```bash
python setup_models_directory.py
```

### 2. Khởi động server
```bash
python index_and_run.py --host 127.0.0.1 --port 8008
```

### 3. Cấu hình logging (tùy chọn)
```bash
# Bật debug logging chi tiết
set RAG_LOG=1
set RAG_LOG_LEVEL=DEBUG
set RAG_LOG_TO_FILE=1
set RAG_LOG_FILE=rag_debug.log
```

### 4. Test hệ thống
```bash
python comprehensive_rag_test.py
```

## 📁 Cấu trúc Models

### Thư mục Models mới
```
models/
├── model/              # LLM models (GGUF files)
│   ├── qwen2.5-3b-instruct.Q4_K_M.gguf
│   ├── llama-2-7b-chat.Q4_K_M.gguf
│   └── README.md
├── embedding/          # Embedding models (directories)
│   ├── emb_e5_small/
│   ├── bge-reranker-v2-m3/
│   └── README.md
```

### Migration từ cấu trúc cũ
- Script `setup_models_directory.py` tự động di chuyển models
- Backward compatibility với đường dẫn cũ
- API `/models` cập nhật để scan từ thư mục mới

## 🔧 Cấu hình Logging

### Environment Variables
- `RAG_LOG`: Bật/tắt logging (1/0)
- `RAG_LOG_LEVEL`: Mức logging (DEBUG/INFO/WARNING/ERROR)
- `RAG_LOG_TO_FILE`: Ghi log ra file (1/0)
- `RAG_LOG_FILE`: Đường dẫn file log

### Hot-reload Configuration
Cấu hình có thể được thay đổi runtime qua API:

```python
import requests

# Cập nhật cấu hình logging
requests.post("http://127.0.0.1:8008/logging/config", json={
    "model_loading": True,
    "retrieval_performance": True,
    "step_debugging": True
})
```

## 📊 Model Performance Tracking

### Automatic Tracking
Hệ thống tự động track:
- **Response time**: Thời gian phản hồi
- **Memory usage**: Sử dụng bộ nhớ
- **Tokens per second**: Tốc độ generation
- **Context utilization**: Hiệu quả sử dụng context

### API Endpoints
```python
# Lấy performance tất cả models
GET /performance/models

# Performance của model cụ thể
GET /performance/models/{model_id}

# So sánh models
POST /performance/compare
{
    "model_ids": ["model1", "model2"],
    "metric_type": "response_time"
}

# Trends theo thời gian
GET /performance/trends/{model_id}?hours=24
```

## 🐛 Debugging System

### Breakpoints
Hệ thống có sẵn các breakpoints:
- `query_preprocessing`: Xử lý query
- `embedding_encode`: Encoding embeddings
- `faiss_search`: Tìm kiếm FAISS
- `bm25_search`: Tìm kiếm BM25
- `hybrid_fusion`: Kết hợp kết quả
- `reranking`: Rerank passages
- `context_formatting`: Format context
- `llm_generation`: Generation LLM

### Debug APIs
```python
# Lấy debug sessions
GET /debug/sessions

# Chi tiết session
GET /debug/sessions/{session_id}

# Tìm kiếm traces
GET /debug/traces/search?step_name=embedding_encode&has_error=false

# Quản lý breakpoints
GET /debug/breakpoints
POST /debug/breakpoints/{name}?enabled=true
```

### Sử dụng Debug Session
```python
# Trong code
from rag_debugger import rag_debugger

# Bắt đầu session
session_id = rag_debugger.start_session()

# Thêm breakpoint
rag_debugger.breakpoint("custom_step", 
                       session_id=session_id,
                       variable1=value1,
                       variable2=value2)

# Kết thúc session
summary = rag_debugger.end_session(session_id)
```

## 📈 Dashboard và Monitoring

### Logging Dashboard
Truy cập: `http://127.0.0.1:8008/static/logging_dashboard.html`

Features:
- **Real-time metrics**: Metrics thời gian thực
- **System monitoring**: CPU, Memory, Disk usage
- **Configuration control**: Điều khiển logging config
- **Export reports**: Xuất báo cáo JSON

### Main Interface
Truy cập: `http://127.0.0.1:8008`

Features:
- **Model selection**: Chọn LLM và embedding models
- **Advanced options**: Reranker, multi-hop, hybrid search
- **Dark/Light theme**: Chuyển đổi giao diện

## 🔍 Performance Analysis

### Automated Benchmarking
```python
# Chạy benchmark tự động
python test_advanced_logging.py

# Test toàn diện
python comprehensive_rag_test.py
```

### Performance Grades
Hệ thống tự động đánh giá:
- **Excellent**: Hiệu suất tuyệt vời
- **Good**: Hiệu suất tốt
- **Fair**: Hiệu suất khá
- **Poor**: Cần cải thiện

### Recommendations
Hệ thống tự động đưa ra khuyến nghị:
- Model switching suggestions
- Performance optimization tips
- Resource usage warnings

## 🎯 Quality Analysis

### Citation Accuracy
- Validation trích dẫn [n]
- Format consistency checking
- Source verification

### Response Completeness
- Answer length analysis
- Context utilization scoring
- Information coverage assessment

### Hallucination Detection
- Cross-reference với sources
- Consistency checking
- Confidence scoring

## 📝 Configuration Files

### `rag_log_config.json`
```json
{
  "enabled": true,
  "log_level": "INFO",
  "log_to_file": false,
  "model_loading": true,
  "retrieval_performance": true,
  "llm_generation": true,
  "timing_benchmark": true
}
```

### `debug_config.json`
```json
{
  "enabled": true,
  "max_sessions": 100,
  "capture_variables": true,
  "detailed_logging": false
}
```

## 🚨 Troubleshooting

### Common Issues

1. **Server không khởi động**
   - Kiểm tra port 8008 có bị chiếm không
   - Đảm bảo đủ dependencies

2. **Logging không hoạt động**
   - Kiểm tra `RAG_LOG=1`
   - Verify file permissions

3. **Performance tracking thiếu data**
   - Chạy ít nhất 1 query để có data
   - Kiểm tra model registration

4. **Debug sessions không lưu**
   - Kiểm tra disk space
   - Verify write permissions

### Debug Commands
```bash
# Kiểm tra server status
curl http://127.0.0.1:8008/logging/system

# Test logging config
curl http://127.0.0.1:8008/logging/config

# Kiểm tra models
curl http://127.0.0.1:8008/models

# Test debug system
curl http://127.0.0.1:8008/debug/sessions
```

## 📚 API Documentation

Truy cập Swagger UI: `http://127.0.0.1:8008/docs`

### Key Endpoints
- `/ask`: Main RAG query
- `/logging/*`: Logging management
- `/performance/*`: Performance tracking
- `/debug/*`: Debug system
- `/models`: Model management

## 🔄 Workflow Recommendations

### Development Workflow
1. **Enable debug logging**: `RAG_LOG_LEVEL=DEBUG`
2. **Run test queries**: Sử dụng different configurations
3. **Analyze performance**: Check dashboard và metrics
4. **Optimize based on insights**: Model switching, parameter tuning
5. **Monitor production**: Regular performance reviews

### Production Workflow
1. **Set appropriate log level**: `RAG_LOG_LEVEL=INFO`
2. **Enable performance tracking**: Monitor key metrics
3. **Set up alerts**: For performance degradation
4. **Regular analysis**: Weekly performance reviews
5. **Continuous optimization**: Based on usage patterns

## 🎉 Advanced Features

### A/B Testing Framework
```python
# So sánh 2 models
comparison = requests.post("/performance/compare", json={
    "model_ids": ["model_a", "model_b"],
    "metric_type": "response_time"
})
```

### Custom Metrics
```python
# Track custom metrics
rag_logger.track_metric("custom_metric", value, "custom_category")
```

### Breakpoint Conditions
```python
# Conditional breakpoints
rag_debugger.breakpoints["custom_step"].condition = "len(query) > 100"
```

---

## 📞 Support

Nếu gặp vấn đề, hãy:
1. Kiểm tra logs trong `rag_debug.log`
2. Xem debug sessions qua API
3. Chạy `comprehensive_rag_test.py` để diagnose
4. Kiểm tra system metrics qua dashboard

**Happy RAG-ing! 🚀**
