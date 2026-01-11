# Phase 08: Monitoring & Logging (Optional)

## Context Links
- Parent: [plan.md](plan.md)
- Previous: [Phase 07](phase-07-advanced-rag.md)
- Docs: [INSTALLATION.md](../../docs/INSTALLATION.md#13-monitoring--logging)

## Overview

| Field | Value |
|-------|-------|
| Date | 2026-01-10 |
| Priority | P3 - Optional |
| Effort | 15 min |
| Implementation Status | ⬜ Pending |
| Review Status | ⬜ Pending |

Setup monitoring stack với Prometheus + Grafana.

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   RAG App   │────▶│ Prometheus  │────▶│   Grafana   │
│  :8686      │     │   :9090     │     │   :3000     │
└─────────────┘     └─────────────┘     └─────────────┘
       │
       ▼
┌─────────────┐
│  /metrics   │
│  endpoint   │
└─────────────┘
```

## Implementation Steps

### Step 1: Run Monitoring Stack

```bash
docker-compose --profile monitoring up -d
```

This starts:
- RAG App (port 8686)
- Prometheus (port 9090)
- Grafana (port 3000)

### Step 2: Access Services

| Service | URL | Credentials |
|---------|-----|-------------|
| RAG App | http://localhost:8686 | - |
| Prometheus | http://localhost:9090 | - |
| Grafana | http://localhost:3000 | admin/admin |

### Step 3: Verify Prometheus Targets

1. Open http://localhost:9090/targets
2. Check "rag-app" target is UP

### Step 4: Configure Grafana

1. Login to Grafana (admin/admin)
2. Change password when prompted
3. Go to Configuration → Data Sources
4. Add Prometheus: http://prometheus:9090
5. Save & Test

### Step 5: Create Dashboard

1. Go to Dashboards → New Dashboard
2. Add panels with these queries:

**Request Rate:**
```promql
rate(rag_requests_total[5m])
```

**P95 Latency:**
```promql
histogram_quantile(0.95, rate(rag_request_duration_seconds_bucket[5m]))
```

**Error Rate:**
```promql
rate(rag_requests_total{status="error"}[5m]) / rate(rag_requests_total[5m]) * 100
```

**Memory Usage:**
```promql
process_resident_memory_bytes / 1024 / 1024
```

### Step 6: Setup Alerting (Optional)

Create `docker/alert.rules.yml`:
```yaml
groups:
  - name: rag-alerts
    rules:
      - alert: HighErrorRate
        expr: rate(rag_requests_total{status="error"}[5m]) > 0.1
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "High error rate detected"

      - alert: SlowResponses
        expr: histogram_quantile(0.95, rate(rag_request_duration_seconds_bucket[5m])) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Slow response times"
```

## Available Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `rag_uptime_seconds` | Gauge | Server uptime |
| `rag_requests_total` | Counter | Total requests |
| `rag_request_duration_seconds` | Histogram | Request latency |

## Health Check Endpoints

| Endpoint | Purpose |
|----------|---------|
| `/api/v1/health` | Full health check |
| `/api/v1/health/live` | Kubernetes liveness |
| `/api/v1/health/ready` | Kubernetes readiness |
| `/api/v1/metrics` | Prometheus metrics |

### Verify Health:
```bash
curl http://localhost:8686/api/v1/health | jq
```

## Logging Configuration

Add to `.env`:
```env
LOG_LEVEL=INFO    # DEBUG, INFO, WARNING, ERROR
DEBUG_MODE=false
```

View logs:
```bash
# Server logs
tail -f logs/rag.log

# Docker logs
docker logs -f rag-app --since 10m
```

## Debug Dashboard

Access built-in debug dashboard:
```
http://localhost:8686/static/enhanced_debug_dashboard.html
```

Features:
- Real-time request tracing
- Search pipeline visualization
- LLM response timing

## Todo List

- [ ] Run docker-compose with monitoring profile
- [ ] Verify Prometheus targets UP
- [ ] Login to Grafana
- [ ] Add Prometheus data source
- [ ] Create dashboard with key panels
- [ ] (Optional) Setup alerting rules

## Success Criteria

- [ ] All containers running
- [ ] Prometheus scraping metrics
- [ ] Grafana dashboard showing data
- [ ] Health endpoint returns "healthy"

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Prometheus target DOWN | Check app is running on correct port |
| Grafana can't connect | Use `prometheus:9090` (docker network) |
| No metrics data | Wait 30s for first scrape |

## Commands Reference

```bash
# Start monitoring stack
docker-compose --profile monitoring up -d

# View logs
docker-compose logs -f

# Stop all
docker-compose --profile monitoring down

# Restart app only
docker-compose restart rag-app
```

---

## Plan Complete! 🎉

You have successfully set up the RAG Vietnamese System with:

**Required (Phases 1-5):**
- ✅ Python environment
- ✅ Models downloaded
- ✅ Configuration
- ✅ Knowledge base indexed
- ✅ Server running

**Optional (Phases 6-8):**
- ⬜ GPU acceleration
- ⬜ Advanced RAG features
- ⬜ Monitoring stack

Return to [plan.md](plan.md) for overview.
