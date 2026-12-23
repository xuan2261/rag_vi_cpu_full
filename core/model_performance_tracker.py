"""
Model Performance Tracking System
Comprehensive tracking and analysis of model performance metrics
"""

import json
import time
import threading
import uuid
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import statistics
import psutil
import hashlib
from core.atomic_write import _write_text_atomic

@dataclass
class ModelInfo:
    """Information about a model"""
    name: str
    path: str
    type: str  # "llm" or "embedding"
    size_bytes: int
    parameters: Optional[int] = None
    architecture: Optional[str] = None
    quantization: Optional[str] = None
    
    def get_id(self) -> str:
        """Get unique identifier for this model"""
        return hashlib.md5(f"{self.name}_{self.path}_{self.type}".encode()).hexdigest()[:8]

@dataclass
class PerformanceMetric:
    """Single performance measurement"""
    timestamp: str
    model_id: str
    metric_type: str
    value: float
    context: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class ModelBenchmark:
    """Benchmark results for a model"""
    model_id: str
    model_info: ModelInfo
    metrics: Dict[str, List[PerformanceMetric]]
    benchmark_date: str
    total_requests: int
    
    def get_average(self, metric_type: str) -> Optional[float]:
        """Get average value for a metric type"""
        if metric_type not in self.metrics:
            return None
        values = [m.value for m in self.metrics[metric_type]]
        return statistics.mean(values) if values else None
    
    def get_percentile(self, metric_type: str, percentile: float) -> Optional[float]:
        """Get percentile value for a metric type"""
        if metric_type not in self.metrics:
            return None
        values = sorted([m.value for m in self.metrics[metric_type]])
        if not values:
            return None
        index = int(len(values) * percentile / 100)
        return values[min(index, len(values) - 1)]

class ModelPerformanceTracker:
    """Advanced model performance tracking system"""
    
    def __init__(self, data_file: str = "model_performance.json"):
        self.data_file = Path(data_file)
        self.models: Dict[str, ModelInfo] = {}
        self.benchmarks: Dict[str, ModelBenchmark] = {}
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
        self.lock = threading.Lock()
        self._last_save_at = 0.0
        
        # Performance thresholds
        self.thresholds = {
            "response_time": {"good": 2.0, "warning": 5.0},
            "memory_usage": {"good": 70.0, "warning": 85.0},
            "cpu_usage": {"good": 60.0, "warning": 80.0},
            "tokens_per_sec": {"good": 50.0, "warning": 20.0}
        }
        
        self.load_data()
    
    def register_model(self, model_info: ModelInfo) -> str:
        """Register a new model for tracking"""
        model_id = model_info.get_id()

        with self.lock:
            existing = self.models.get(model_id)
            if (
                existing is not None
                and model_id in self.benchmarks
                and (existing.name, existing.path, existing.type, existing.size_bytes)
                == (model_info.name, model_info.path, model_info.type, model_info.size_bytes)
            ):
                return model_id

            self.models[model_id] = model_info

            if model_id not in self.benchmarks:
                self.benchmarks[model_id] = ModelBenchmark(
                    model_id=model_id,
                    model_info=model_info,
                    metrics={},
                    benchmark_date=datetime.now().isoformat(),
                    total_requests=0
                )

        self.save_data(force=True)
        return model_id

    def start_session(self, model_id: str, session_type: str, context: Dict[str, Any] = None) -> str:
        """Start a performance tracking session"""
        with self.lock:
            session_id = f"{model_id}_{time.time_ns()}_{uuid.uuid4().hex[:8]}"
            self.active_sessions[session_id] = {
                "model_id": model_id,
                "session_type": session_type,
                "start_time": time.perf_counter(),
                "start_memory": psutil.virtual_memory().percent,
                "start_cpu": psutil.cpu_percent(),
                "context": context or {}
            }

        return session_id

    def end_session(self, session_id: str, additional_metrics: Dict[str, float] = None) -> Dict[str, float]:
        """End a performance tracking session and record metrics"""
        with self.lock:
            session = self.active_sessions.pop(session_id, None)
            if session is None:
                return {}

        end_time = time.perf_counter()
        end_memory = psutil.virtual_memory().percent
        end_cpu = psutil.cpu_percent()

        # Calculate basic metrics
        metrics = {
            "response_time": end_time - session["start_time"],
            "memory_usage": max(end_memory, session["start_memory"]),
            "cpu_usage": max(end_cpu, session["start_cpu"]),
        }

        # Add additional metrics
        if additional_metrics:
            metrics.update(additional_metrics)

        # Record metrics
        model_id = session["model_id"]
        timestamp = datetime.now().isoformat()

        with self.lock:
            if model_id in self.benchmarks:
                benchmark = self.benchmarks[model_id]
                benchmark.total_requests += 1

                for metric_type, value in metrics.items():
                    if metric_type not in benchmark.metrics:
                        benchmark.metrics[metric_type] = []

                    metric = PerformanceMetric(
                        timestamp=timestamp,
                        model_id=model_id,
                        metric_type=metric_type,
                        value=value,
                        context=session["context"]
                    )

                    benchmark.metrics[metric_type].append(metric)

                    # Keep only last 1000 metrics per type
                    if len(benchmark.metrics[metric_type]) > 1000:
                        benchmark.metrics[metric_type] = benchmark.metrics[metric_type][-1000:]

        self.save_data()
        return metrics
    
    def record_metric(self, model_id: str, metric_type: str, value: float, context: Dict[str, Any] = None):
        """Record a single metric for a model"""
        timestamp = datetime.now().isoformat()
        
        with self.lock:
            if model_id in self.benchmarks:
                benchmark = self.benchmarks[model_id]
                
                if metric_type not in benchmark.metrics:
                    benchmark.metrics[metric_type] = []
                
                metric = PerformanceMetric(
                    timestamp=timestamp,
                    model_id=model_id,
                    metric_type=metric_type,
                    value=value,
                    context=context or {}
                )
                
                benchmark.metrics[metric_type].append(metric)
                
                # Keep only last 1000 metrics per type
                if len(benchmark.metrics[metric_type]) > 1000:
                    benchmark.metrics[metric_type] = benchmark.metrics[metric_type][-1000:]
        
        self.save_data()
    
    def get_model_performance(self, model_id: str) -> Optional[Dict[str, Any]]:
        """Get comprehensive performance data for a model"""
        if model_id not in self.benchmarks:
            return None
        
        benchmark = self.benchmarks[model_id]
        
        performance = {
            "model_info": asdict(benchmark.model_info),
            "total_requests": benchmark.total_requests,
            "benchmark_date": benchmark.benchmark_date,
            "metrics_summary": {},
            "recent_performance": {},
            "performance_grade": "Unknown"
        }
        
        # Calculate summary statistics
        for metric_type, metrics in benchmark.metrics.items():
            if not metrics:
                continue
            
            values = [m.value for m in metrics]
            recent_values = [m.value for m in metrics[-10:]]  # Last 10 measurements
            
            performance["metrics_summary"][metric_type] = {
                "count": len(values),
                "average": statistics.mean(values),
                "median": statistics.median(values),
                "min": min(values),
                "max": max(values),
                "std_dev": statistics.stdev(values) if len(values) > 1 else 0,
                "p95": self._percentile(values, 95),
                "p99": self._percentile(values, 99)
            }
            
            if recent_values:
                performance["recent_performance"][metric_type] = {
                    "average": statistics.mean(recent_values),
                    "trend": self._calculate_trend(values[-20:]) if len(values) >= 20 else "stable"
                }
        
        # Calculate overall performance grade
        performance["performance_grade"] = self._calculate_performance_grade(performance["metrics_summary"])
        
        return performance
    
    def compare_models(self, model_ids: List[str], metric_type: str = "response_time") -> Dict[str, Any]:
        """Compare performance between multiple models"""
        # Canonicalize metric_type for transitional window
        original_metric_type = metric_type
        if metric_type == "tokens_per_second":
            metric_type = "tokens_per_sec"

        comparison = {
            "metric_type": original_metric_type,
            "models": {},
            "ranking": [],
            "recommendations": []
        }
        
        model_scores = []
        
        for model_id in model_ids:
            if model_id not in self.benchmarks:
                continue
            
            benchmark = self.benchmarks[model_id]
            if metric_type not in benchmark.metrics:
                continue
            
            values = [m.value for m in benchmark.metrics[metric_type]]
            if not values:
                continue
            
            avg_value = statistics.mean(values)
            model_scores.append((model_id, avg_value))
            
            comparison["models"][model_id] = {
                "model_name": benchmark.model_info.name,
                "average": avg_value,
                "median": statistics.median(values),
                "p95": self._percentile(values, 95),
                "sample_size": len(values)
            }
        
        # Sort by performance (lower is better for time metrics, higher for throughput)
        reverse_sort = metric_type in ["tokens_per_sec", "tokens_per_second", "throughput"]
        model_scores.sort(key=lambda x: x[1], reverse=reverse_sort)
        
        comparison["ranking"] = [
            {"rank": i+1, "model_id": model_id, "score": score}
            for i, (model_id, score) in enumerate(model_scores)
        ]
        
        # Generate recommendations
        if len(model_scores) >= 2:
            best_model = model_scores[0]
            worst_model = model_scores[-1]
            
            improvement = abs(worst_model[1] - best_model[1]) / best_model[1] * 100
            
            comparison["recommendations"].append(
                f"Best performing model: {self.benchmarks[best_model[0]].model_info.name}"
            )
            
            if improvement > 20:
                comparison["recommendations"].append(
                    f"Consider switching from {self.benchmarks[worst_model[0]].model_info.name} "
                    f"to {self.benchmarks[best_model[0]].model_info.name} for {improvement:.1f}% improvement"
                )
        
        return comparison
    
    def get_performance_trends(self, model_id: str, hours: int = 24) -> Dict[str, Any]:
        """Get performance trends over time"""
        if model_id not in self.benchmarks:
            return {}
        
        cutoff_time = datetime.now() - timedelta(hours=hours)
        benchmark = self.benchmarks[model_id]
        
        trends = {}
        
        for metric_type, metrics in benchmark.metrics.items():
            # Filter metrics within time window
            recent_metrics = [
                m for m in metrics
                if datetime.fromisoformat(m.timestamp) >= cutoff_time
            ]
            
            if len(recent_metrics) < 2:
                continue
            
            values = [m.value for m in recent_metrics]
            timestamps = [datetime.fromisoformat(m.timestamp) for m in recent_metrics]
            
            trends[metric_type] = {
                "data_points": len(values),
                "time_span_hours": hours,
                "trend": self._calculate_trend(values),
                "volatility": statistics.stdev(values) if len(values) > 1 else 0,
                "recent_average": statistics.mean(values[-10:]) if len(values) >= 10 else statistics.mean(values)
            }
        
        return trends
    
    def _percentile(self, values: List[float], percentile: float) -> float:
        """Calculate percentile value"""
        sorted_values = sorted(values)
        index = int(len(sorted_values) * percentile / 100)
        return sorted_values[min(index, len(sorted_values) - 1)]
    
    def _calculate_trend(self, values: List[float]) -> str:
        """Calculate trend direction"""
        if len(values) < 2:
            return "stable"
        
        # Simple linear trend calculation
        n = len(values)
        x_sum = sum(range(n))
        y_sum = sum(values)
        xy_sum = sum(i * values[i] for i in range(n))
        x2_sum = sum(i * i for i in range(n))
        
        slope = (n * xy_sum - x_sum * y_sum) / (n * x2_sum - x_sum * x_sum)
        
        if abs(slope) < 0.01:
            return "stable"
        elif slope > 0:
            return "increasing"
        else:
            return "decreasing"
    
    def _calculate_performance_grade(self, metrics_summary: Dict[str, Any]) -> str:
        """Calculate overall performance grade"""
        scores = []
        
        for metric_type, summary in metrics_summary.items():
            if metric_type not in self.thresholds:
                continue
            
            avg_value = summary["average"]
            thresholds = self.thresholds[metric_type]
            
            if avg_value <= thresholds["good"]:
                scores.append(3)  # Good
            elif avg_value <= thresholds["warning"]:
                scores.append(2)  # Warning
            else:
                scores.append(1)  # Poor
        
        if not scores:
            return "Unknown"
        
        avg_score = sum(scores) / len(scores)
        
        if avg_score >= 2.5:
            return "Excellent"
        elif avg_score >= 2.0:
            return "Good"
        elif avg_score >= 1.5:
            return "Fair"
        else:
            return "Poor"
    
    def save_data(self, force: bool = False):
        """Save tracking data to file"""
        try:
            with self.lock:
                now = time.monotonic()
                if not force and (now - self._last_save_at < 1.0):
                    return
                self._last_save_at = now
                
                # Snapshot the state under lock safely to prevent thread interleave / corruption
                snapshot = {
                    "models": {k: asdict(v) for k, v in self.models.items()},
                    "benchmarks": {
                        model_id: {
                            "model_id": benchmark.model_id,
                            "model_info": asdict(benchmark.model_info),
                            "metrics": {
                                metric_type: [m.to_dict() for m in metrics]
                                for metric_type, metrics in benchmark.metrics.items()
                            },
                            "benchmark_date": benchmark.benchmark_date,
                            "total_requests": benchmark.total_requests
                        }
                        for model_id, benchmark in self.benchmarks.items()
                    },
                    "thresholds": self.thresholds
                }
            
            # Write to file atomically OUTSIDE lock to avoid long I/O contention
            content = json.dumps(snapshot, ensure_ascii=False, indent=2)
            _write_text_atomic(self.data_file, content)
        
        except Exception as e:
            print(f"Error saving performance data: {e}")
    
    def load_data(self):
        """Load tracking data from file"""
        if not self.data_file.exists():
            return
        
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Load models
            for model_id, model_data in data.get("models", {}).items():
                self.models[model_id] = ModelInfo(**model_data)
            
            # Load benchmarks
            for model_id, benchmark_data in data.get("benchmarks", {}).items():
                model_info = ModelInfo(**benchmark_data["model_info"])
                
                metrics = {}
                for metric_type, metric_list in benchmark_data.get("metrics", {}).items():
                    metrics[metric_type] = [
                        PerformanceMetric(**metric_data) for metric_data in metric_list
                    ]
                
                self.benchmarks[model_id] = ModelBenchmark(
                    model_id=model_id,
                    model_info=model_info,
                    metrics=metrics,
                    benchmark_date=benchmark_data.get("benchmark_date", datetime.now().isoformat()),
                    total_requests=benchmark_data.get("total_requests", 0)
                )
            
            # Load thresholds
            if "thresholds" in data:
                self.thresholds.update(data["thresholds"])
        
        except Exception as e:
            print(f"Error loading performance data: {e}")

# Global performance tracker instance
model_tracker = ModelPerformanceTracker()
