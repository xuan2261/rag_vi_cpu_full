"""
Health Check and Prometheus Metrics

Provides comprehensive health monitoring and metrics for the RAG system.
"""

import os
import platform
import time
from datetime import datetime
from typing import Any, Dict, Optional

import psutil
from pydantic import BaseModel, Field


class ComponentHealth(BaseModel):
    """Health status of a single component"""

    name: str
    status: str = Field(..., description="healthy, degraded, unhealthy")
    message: Optional[str] = None
    latency_ms: Optional[float] = None
    details: Optional[Dict[str, Any]] = None


class HealthCheckResponse(BaseModel):
    """Comprehensive health check response"""

    status: str = Field(..., description="healthy, degraded, unhealthy")
    timestamp: str
    version: str
    uptime_seconds: float
    components: Dict[str, ComponentHealth]
    system: Dict[str, Any]


class PrometheusMetrics:
    """
    Prometheus-compatible metrics collector.

    Collects and exposes metrics in Prometheus text format.
    """

    def __init__(self):
        self._start_time = time.time()
        self._counters: Dict[str, float] = {}
        self._gauges: Dict[str, float] = {}
        self._histograms: Dict[str, list] = {}
        self._labels: Dict[str, Dict[str, str]] = {}

    def inc_counter(self, name: str, value: float = 1, labels: Dict[str, str] = None):
        """Increment a counter metric"""
        key = self._make_key(name, labels)
        self._counters[key] = self._counters.get(key, 0) + value
        if labels:
            self._labels[key] = labels

    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None):
        """Set a gauge metric value"""
        key = self._make_key(name, labels)
        self._gauges[key] = value
        if labels:
            self._labels[key] = labels

    def observe_histogram(self, name: str, value: float, labels: Dict[str, str] = None):
        """Record a histogram observation"""
        key = self._make_key(name, labels)
        if key not in self._histograms:
            self._histograms[key] = []
        self._histograms[key].append(value)
        if labels:
            self._labels[key] = labels

    def _make_key(self, name: str, labels: Dict[str, str] = None) -> str:
        """Create a unique key for metric with labels"""
        if not labels:
            return name
        label_str = ",".join(f'{k}="{v}"' for k, v in sorted(labels.items()))
        return f"{name}{{{label_str}}}"

    def _format_labels(self, labels: Dict[str, str]) -> str:
        """Format labels for Prometheus output"""
        if not labels:
            return ""
        return "{" + ",".join(f'{k}="{v}"' for k, v in sorted(labels.items())) + "}"

    def get_metrics_text(self) -> str:
        """Export metrics in Prometheus text format"""
        lines = []

        # Add uptime
        uptime = time.time() - self._start_time
        lines.append("# HELP rag_uptime_seconds Time since application start")
        lines.append("# TYPE rag_uptime_seconds gauge")
        lines.append(f"rag_uptime_seconds {uptime:.2f}")

        # Add counters
        for key, value in self._counters.items():
            base_name = key.split("{")[0] if "{" in key else key
            lines.append(f"# TYPE {base_name} counter")
            lines.append(f"{key} {value}")

        # Add gauges
        for key, value in self._gauges.items():
            base_name = key.split("{")[0] if "{" in key else key
            lines.append(f"# TYPE {base_name} gauge")
            lines.append(f"{key} {value}")

        # Add histogram summaries
        for key, values in self._histograms.items():
            if values:
                base_name = key.split("{")[0] if "{" in key else key
                lines.append(f"# TYPE {base_name} histogram")
                lines.append(f"{key}_count {len(values)}")
                lines.append(f"{key}_sum {sum(values):.4f}")
                # Add quantiles
                sorted_vals = sorted(values)
                for q in [0.5, 0.9, 0.99]:
                    idx = int(len(sorted_vals) * q)
                    lines.append(f'{key}{{quantile="{q}"}} {sorted_vals[idx]:.4f}')

        return "\n".join(lines)

    def get_metrics_dict(self) -> Dict[str, Any]:
        """Export metrics as dictionary"""
        return {
            "uptime_seconds": time.time() - self._start_time,
            "counters": dict(self._counters),
            "gauges": dict(self._gauges),
            "histograms": {
                k: {
                    "count": len(v),
                    "sum": sum(v) if v else 0,
                    "avg": sum(v) / len(v) if v else 0,
                }
                for k, v in self._histograms.items()
            },
        }


# Global metrics instance
_metrics = PrometheusMetrics()


def get_metrics() -> PrometheusMetrics:
    """Get the global metrics instance"""
    return _metrics


def get_system_info() -> Dict[str, Any]:
    """Get current system information"""
    try:
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage("/")

        return {
            "platform": platform.system(),
            "platform_version": platform.version(),
            "python_version": platform.python_version(),
            "cpu": {
                "count": psutil.cpu_count(),
                "percent": cpu_percent,
            },
            "memory": {
                "total_gb": round(memory.total / (1024**3), 2),
                "available_gb": round(memory.available / (1024**3), 2),
                "used_percent": memory.percent,
            },
            "disk": {
                "total_gb": round(disk.total / (1024**3), 2),
                "free_gb": round(disk.free / (1024**3), 2),
                "used_percent": round(disk.used / disk.total * 100, 1),
            },
            "process": {
                "pid": os.getpid(),
                "memory_mb": round(psutil.Process().memory_info().rss / (1024**2), 2),
            },
        }
    except Exception as e:
        return {"error": str(e)}


class HealthChecker:
    """
    Comprehensive health checker for the RAG system.

    Checks all critical components and provides detailed status.
    """

    def __init__(self, version: str = "2.0"):
        self._start_time = time.time()
        self._version = version

    def check_component(
        self,
        name: str,
        check_func,
        critical: bool = True,
    ) -> ComponentHealth:
        """Check a single component's health"""
        start = time.time()
        try:
            result = check_func()
            latency = (time.time() - start) * 1000

            if isinstance(result, dict):
                status = result.get("status", "healthy")
                message = result.get("message")
                details = result.get("details")
            elif isinstance(result, bool):
                status = "healthy" if result else "unhealthy"
                message = None
                details = None
            else:
                status = "healthy"
                message = str(result) if result else None
                details = None

            return ComponentHealth(
                name=name,
                status=status,
                message=message,
                latency_ms=round(latency, 2),
                details=details,
            )
        except Exception as e:
            latency = (time.time() - start) * 1000
            return ComponentHealth(
                name=name,
                status="unhealthy",
                message=str(e),
                latency_ms=round(latency, 2),
            )

    def get_overall_status(self, components: Dict[str, ComponentHealth]) -> str:
        """Determine overall health status from components"""
        statuses = [c.status for c in components.values()]

        if all(s == "healthy" for s in statuses):
            return "healthy"
        elif any(s == "unhealthy" for s in statuses):
            return "unhealthy"
        else:
            return "degraded"

    def full_health_check(
        self,
        component_checks: Dict[str, callable],
    ) -> HealthCheckResponse:
        """Run a full health check on all components"""
        components = {}

        for name, check_func in component_checks.items():
            components[name] = self.check_component(name, check_func)

        return HealthCheckResponse(
            status=self.get_overall_status(components),
            timestamp=datetime.now().isoformat(),
            version=self._version,
            uptime_seconds=round(time.time() - self._start_time, 2),
            components=components,
            system=get_system_info(),
        )


# Convenience decorators for metrics
def track_request_time(metric_name: str):
    """Decorator to track request processing time"""

    def decorator(func):
        def wrapper(*args, **kwargs):
            start = time.time()
            try:
                result = func(*args, **kwargs)
                _metrics.observe_histogram(
                    f"{metric_name}_seconds",
                    time.time() - start,
                    {"status": "success"},
                )
                _metrics.inc_counter(
                    f"{metric_name}_total", labels={"status": "success"}
                )
                return result
            except Exception as e:
                _metrics.observe_histogram(
                    f"{metric_name}_seconds",
                    time.time() - start,
                    {"status": "error"},
                )
                _metrics.inc_counter(f"{metric_name}_total", labels={"status": "error"})
                raise

        return wrapper

    return decorator


async def track_async_request_time(metric_name: str):
    """Decorator for async functions to track request processing time"""

    def decorator(func):
        async def wrapper(*args, **kwargs):
            start = time.time()
            try:
                result = await func(*args, **kwargs)
                _metrics.observe_histogram(
                    f"{metric_name}_seconds",
                    time.time() - start,
                    {"status": "success"},
                )
                _metrics.inc_counter(
                    f"{metric_name}_total", labels={"status": "success"}
                )
                return result
            except Exception as e:
                _metrics.observe_histogram(
                    f"{metric_name}_seconds",
                    time.time() - start,
                    {"status": "error"},
                )
                _metrics.inc_counter(f"{metric_name}_total", labels={"status": "error"})
                raise

        return wrapper

    return decorator
