# Phân Tích Các Dashboard

Tài liệu phân tích chi tiết các file dashboard trong thư mục `static/`.

---

## Tổng Quan

| File | Kích thước | Mục đích | Trạng thái |
|------|-----------|----------|------------|
| `logging_dashboard.html` | 20 KB | Logging & Metrics monitoring | Hoàn chỉnh |
| `enhanced_debug_dashboard.html` | 145 KB | Debug sessions chi tiết | Hoàn chỉnh |
| `rag_debug_dashboard.html` | 12 KB | Debug pipeline RAG | Cơ bản |
| `analytics.html` | 18 KB | Analytics & Statistics | Hoàn chỉnh |
| `index.html` | 147 KB | Giao diện chính | Hoàn chỉnh |

---

## 1. logging_dashboard.html

### Mục đích
Dashboard giám sát logging và metrics hệ thống.

### Tính năng

| Tính năng | Mô tả |
|-----------|-------|
| **System Status** | CPU, Memory usage, Available memory |
| **Performance Metrics** | Thời gian xử lý các operations |
| **Logging Configuration** | Bật/tắt các loại log |
| **Usage Statistics** | Thống kê sử dụng |
| **Auto Refresh** | Tự động refresh mỗi 30s |
| **Export Report** | Xuất metrics ra JSON |

### API Endpoints Sử Dụng

```javascript
GET  /logging/system          // System status
GET  /logging/metrics         // Performance & usage metrics
GET  /logging/config          // Logging configuration
POST /logging/config          // Update logging config
POST /logging/metrics/clear   // Clear metrics
```

### Logging Config Options

- `model_loading` - Log model loading events
- `retrieval_performance` - Log retrieval metrics
- `llm_generation` - Log LLM generation
- `timing_benchmark` - Log timing benchmarks
- `model_evaluation` - Log model evaluations
- `step_debugging` - Log step-by-step debug
- `quality_analysis` - Log quality analysis

### UI Components

```
┌─────────────────────────────────────────────────┐
│              RAG Logging Dashboard               │
├─────────────────────────────────────────────────┤
│ [Refresh] [Export Report] [Clear Metrics]       │
│ Auto Refresh: [Toggle]                          │
├─────────────────────────────────────────────────┤
│ ┌──────────────┐  ┌──────────────┐              │
│ │System Status │  │ Performance  │              │
│ │ - CPU: xx%   │  │ - metric1    │              │
│ │ - Memory:xx% │  │ - metric2    │              │
│ └──────────────┘  └──────────────┘              │
│ ┌──────────────┐  ┌──────────────┐              │
│ │ Logging Cfg  │  │ Usage Stats  │              │
│ │ [toggles]    │  │ - count1     │              │
│ └──────────────┘  └──────────────┘              │
├─────────────────────────────────────────────────┤
│            Performance Trends Chart              │
└─────────────────────────────────────────────────┘
```

---

## 2. enhanced_debug_dashboard.html

### Mục đích
Dashboard debug chi tiết với trace sessions, performance analysis, và error tracking.

### Tính năng

| Tab | Tính năng |
|-----|-----------|
| **Overview** | Total sessions, Active sessions, Avg duration, Success rate |
| **Debug Sessions** | Danh sách sessions, Search, Filter, Chi tiết traces |
| **Performance** | Response time, Generation time, Retrieval time, Tokens/s |
| **Errors** | Total errors, Error rate, Common errors, Trends |

### API Endpoints Sử Dụng

```javascript
GET  /debug/sessions           // List debug sessions
GET  /debug/files              // List debug files in debug/
GET  /debug-files/{filename}   // Get specific debug file content
```

### Session Data Structure

```javascript
{
  "session_id": "debug_xxx",
  "start_time": "2024-01-15T10:30:00",
  "end_time": "2024-01-15T10:30:05",
  "total_duration": 5.123,
  "traces_count": 15,
  "errors_count": 0,
  "traces": [
    {
      "timestamp": "...",
      "step_name": "request_start",
      "function_name": "api_ask",
      "line_number": 3418,
      "variables": {...}
    }
  ],
  "summary": {...},
  "step_timings": {...}
}
```

### Trace Steps Tracked

1. `request_start` - Bắt đầu request
2. `query_processing` - Xử lý query
3. `hybrid_search` - Tìm kiếm hybrid
4. `reranking` - Rerank kết quả
5. `context_formatting` - Format context
6. `llm_generation` - Generate response
7. `response_cleaning` - Clean response
8. `request_complete` - Hoàn thành

### Browser CORS Handling

Dashboard xử lý CORS cho file:// protocol:

```javascript
// Detect browser và hiển thị guidance
const BrowserDetector = {
  isChrome: () => /Chrome/.test(navigator.userAgent),
  isFirefox: () => /Firefox/.test(navigator.userAgent),
  isEdge: () => /Edg/.test(navigator.userAgent),
  isSafari: () => /Safari/.test(navigator.userAgent),
  isFileProtocol: () => window.location.protocol === 'file:'
}
```

### File Loading Methods

1. **Direct API** - `/debug/files` + `/debug-files/{filename}`
2. **Manual Selection** - User select files
3. **Drag & Drop** - Drop JSON files

---

## 3. rag_debug_dashboard.html

### Mục đích
Dashboard debug đơn giản, hiển thị real-time pipeline flow.

### Tính năng

| Tính năng | Mô tả |
|-----------|-------|
| **Metrics Cards** | Total queries, Avg response time, Cache hit rate, Active models |
| **Pipeline Flow** | Visual flow: Query → Retrieval → Ranking → Generation |
| **Debug Controls** | Start/Stop monitoring, Clear log, Export, Refresh |
| **Real-time Log** | Live log entries với timestamps |

### Pipeline Steps Visualization

```
┌─────────┐    ┌───────────┐    ┌─────────┐    ┌────────────┐
│ 📝 Query │ → │ 🔍 Retrieval │ → │ 📊 Ranking │ → │ 🤖 Generation │
│  Ready  │    │   Ready    │    │   Ready  │    │   Ready    │
└─────────┘    └───────────┘    └─────────┘    └────────────┘
```

### Log Entry Format

```javascript
{
  timestamp: "[2025-09-19 20:30:00]",
  level: "info|warning|error|success",
  message: "Enhanced RAG Debug Dashboard initialized"
}
```

### Controls

- **Start Monitoring** - Bắt đầu auto-refresh (5s interval)
- **Stop Monitoring** - Dừng auto-refresh
- **Clear Log** - Xóa log entries
- **Export Data** - Download log as .txt
- **Refresh** - Refresh metrics manually

---

## 4. analytics.html

### Mục đích
Dashboard phân tích và thống kê usage của hệ thống.

### Tính năng

| Card | Metrics |
|------|---------|
| **Tổng số queries** | Total queries count |
| **Thời gian TB** | Average response time |
| **Hôm nay** | Queries today |
| **Nguồn TB/query** | Average sources per query |

### Charts (Chart.js)

1. **Time Series Chart** - Queries theo thời gian (14 ngày)
2. **Response Time Distribution** - Phân bổ thời gian phản hồi
3. **KB Stats** - Queries theo Knowledge Base (Doughnut)
4. **Popular Words** - Từ khóa phổ biến (Tags)

### API Endpoints Sử Dụng

```javascript
GET /api/analytics/overview          // Stats overview
GET /api/analytics/timeseries        // Time series data
GET /api/analytics/response-time     // Response time distribution
GET /api/analytics/kb-stats          // KB statistics
GET /api/analytics/popular-words     // Popular keywords
GET /api/analytics/recent            // Recent queries
```

### Recent Queries Table

| Column | Data |
|--------|------|
| Thời gian | Timestamp formatted |
| Câu hỏi | Question (truncated) |
| KB | Knowledge base name |
| Nguồn | Number of sources |
| Thời gian | Response time (badge) |

### Response Time Badges

- 🟢 **Fast** (< 2s) - Green badge
- 🟡 **Medium** (2-5s) - Orange badge  
- 🔴 **Slow** (> 5s) - Red badge

### Export Feature

```javascript
// Export to CSV
const headers = ['timestamp', 'question', 'kb', 'response_time', 'num_sources', 'answer_length'];
// Downloads: analytics_YYYY-MM-DD.csv
```

---

## So Sánh Các Dashboard

| Feature | logging | enhanced_debug | rag_debug | analytics |
|---------|---------|----------------|-----------|-----------|
| System metrics | ✅ | ❌ | ✅ | ❌ |
| Debug traces | ❌ | ✅ | ❌ | ❌ |
| Session history | ❌ | ✅ | ❌ | ❌ |
| Pipeline visualization | ❌ | ❌ | ✅ | ❌ |
| Charts | ❌ | ❌ | ❌ | ✅ |
| Query analytics | ❌ | ❌ | ❌ | ✅ |
| Real-time log | ❌ | ❌ | ✅ | ❌ |
| Export JSON | ✅ | ✅ | ✅ | ❌ |
| Export CSV | ❌ | ❌ | ❌ | ✅ |
| Auto-refresh | ✅ | ❌ | ✅ | ✅ |
| File loading | ❌ | ✅ | ❌ | ❌ |

---

## Hướng Dẫn Sử Dụng

### Truy Cập Dashboards

```
http://localhost:8686/                        # Main UI
http://localhost:8686/logging_dashboard.html  # Logging
http://localhost:8686/enhanced_debug_dashboard.html  # Debug
http://localhost:8686/rag_debug_dashboard.html       # Pipeline
http://localhost:8686/analytics.html          # Analytics
```

### Use Cases

| Mục đích | Dashboard phù hợp |
|----------|-------------------|
| Giám sát system health | `logging_dashboard.html` |
| Debug query cụ thể | `enhanced_debug_dashboard.html` |
| Xem pipeline real-time | `rag_debug_dashboard.html` |
| Phân tích usage | `analytics.html` |
| Troubleshoot performance | `enhanced_debug_dashboard.html` → Performance tab |
| Tìm errors | `enhanced_debug_dashboard.html` → Errors tab |

---

### Dependencies

| Dashboard | External Dependencies |
|-----------|----------------------|
| `logging_dashboard.html` | None (vanilla JS) |
| `enhanced_debug_dashboard.html` | None (vanilla JS) |
| `rag_debug_dashboard.html` | None (vanilla JS) |
| `analytics.html` | Chart.js (bundled tại `static/libs/chart.min.js`) |

> `analytics.html` dùng Chart.js từ `static/libs/` (offline). Không phụ thuộc CDN — phù hợp môi trường không có internet.

---

## Recommendations

### Cải Tiến Đề Xuất

| # | Đề xuất | Trạng thái |
|---|---------|-----------|
| 1 | Thống nhất UI/UX — dùng chung CSS framework | Pending |
| 2 | Tích hợp Navigation — navbar chung giữa dashboards | Pending |
| 3 | WebSocket Support — thay polling bằng WebSocket | Pending |
| 4 | Data Persistence — persist analytics to database/file | Pending |
| 5 | Authentication cho Dashboards (F025) | Pending |

---

## API Endpoints Tổng Hợp

### Logging APIs
```
GET  /logging/system
GET  /logging/metrics
GET  /logging/config
POST /logging/config
POST /logging/metrics/clear
```

### Debug APIs
```
GET  /debug/sessions
GET  /debug/files
GET  /debug-files/{filename}
```

### Analytics APIs
```
GET  /api/analytics/overview
GET  /api/analytics/timeseries
GET  /api/analytics/response-time
GET  /api/analytics/kb-stats
GET  /api/analytics/popular-words
GET  /api/analytics/recent
```

---

## Tài Liệu Liên Quan

- [system-architecture.md](./system-architecture.md) - Kiến trúc hệ thống
- [MODULES.md](./MODULES.md) - Chi tiết các module
- [API_DOCS.md](./API_DOCS.md) - API documentation
