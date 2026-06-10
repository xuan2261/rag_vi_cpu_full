"""
Advanced RAG Logging System
Provides granular control over different types of logging with hot-reload capability
"""

import hashlib
import os
import json
import logging
import re
import time
import threading
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict
from datetime import datetime
import psutil
import traceback


# H10-sec — query redaction. When RAG_LOG_REDACT_QUERIES=1 we swap raw user
# query text in log lines for <redacted-{sha256(value)[:8]}>. The hash gives
# ops a stable correlation key without leaking the plaintext into logs that
# may be shipped off-host. Default off so dev / on-prem debug ergonomics
# survive — production deploy guides flip the flag. The value group captures
# the rest of the line (not just one token) so multi-word queries are fully
# redacted; a trailing ellipsis from truncation is preserved.
_REDACT_PATTERNS = (
    re.compile(r"(?i)(question received:)\s*(.+?)(\.{3})?\s*$"),
    re.compile(r"(?i)(question:)\s*(.+?)(\.{3})?\s*$"),
    re.compile(r"(?i)(query:)\s*(.+?)(\.{3})?\s*$"),
)


def _redact_if_needed(msg: str) -> str:
    if os.environ.get("RAG_LOG_REDACT_QUERIES", "0") != "1":
        return msg
    if not isinstance(msg, str):
        return msg

    def _replace(match: "re.Match[str]") -> str:
        prefix, value = match.group(1), match.group(2)
        suffix = match.group(3) or ""
        digest = hashlib.sha256(value.encode("utf-8", errors="replace")).hexdigest()[:8]
        return f"{prefix} <redacted-{digest}>{suffix}"

    out = msg
    for pat in _REDACT_PATTERNS:
        out = pat.sub(_replace, out)
    return out

@dataclass
class LogConfig:
    """Configuration for RAG logging system"""
    # Global settings
    enabled: bool = True
    level: str = "INFO"
    to_file: bool = False
    file_path: str = "rag.log"
    
    # Granular controls
    model_loading: bool = True
    retrieval_performance: bool = True
    llm_generation: bool = True
    timing_benchmark: bool = True
    model_evaluation: bool = False
    step_debugging: bool = False
    quality_analysis: bool = False
    
    # Advanced settings
    trace_level: bool = False
    performance_level: bool = False
    model_eval_level: bool = False
    
    # Hot reload
    config_file: str = "rag_log_config.json"
    auto_reload: bool = True
    reload_interval: float = 5.0

class RAGLogger:
    """Advanced logging system for RAG with granular control"""
    
    def __init__(self, config: Optional[LogConfig] = None):
        self.config = config or LogConfig()
        self.instance_key = "default"
        self.logger = logging.getLogger("RAG")
        self.performance_logger = logging.getLogger("RAG.PERFORMANCE")
        self.model_logger = logging.getLogger("RAG.MODEL")
        self.trace_logger = logging.getLogger("RAG.TRACE")

        # Performance tracking
        self.metrics = {}
        self.timers = {}
        self.model_stats = {}

        # Hot reload
        self._config_lock = threading.Lock()
        self._last_config_check = 0

        self._setup_loggers()
        self._load_config_from_env()

        if self.config.auto_reload:
            self._start_config_watcher()

    def _init_keyed(self, log_file: Optional[str] = None,
                    instance_key: str = "default",
                    config: Optional[LogConfig] = None) -> None:
        """Per-worker isolated init.

        Each worker gets distinct ``logging.getLogger`` names — so calling
        ``handlers.clear()`` in one instance never wipes another instance's
        handlers (P3-conc keyed instances).
        """
        self.config = config or LogConfig()
        if log_file:
            self.config.to_file = True
            self.config.file_path = log_file
        self.instance_key = instance_key
        suffix = f".{instance_key}" if instance_key and instance_key != "default" else ""
        self.logger = logging.getLogger(f"RAG{suffix}")
        self.performance_logger = logging.getLogger(f"RAG.PERFORMANCE{suffix}")
        self.model_logger = logging.getLogger(f"RAG.MODEL{suffix}")
        self.trace_logger = logging.getLogger(f"RAG.TRACE{suffix}")

        self.metrics = {}
        self.timers = {}
        self.model_stats = {}

        self._config_lock = threading.Lock()
        self._last_config_check = 0

        self._setup_loggers()
        self._load_config_from_env()
    
    def _setup_loggers(self):
        """Setup logging handlers and formatters"""
        # Clear existing handlers
        for logger in [self.logger, self.performance_logger, self.model_logger, self.trace_logger]:
            logger.handlers.clear()
            logger.setLevel(logging.DEBUG)
        
        # Create formatters
        detailed_formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s:%(funcName)s:%(lineno)d - %(message)s"
        )
        
        performance_formatter = logging.Formatter(
            "%(asctime)s [PERF] %(message)s"
        )
        
        trace_formatter = logging.Formatter(
            "%(asctime)s [TRACE] %(name)s:%(funcName)s:%(lineno)d - %(message)s"
        )
        
        # Setup handlers
        if self.config.to_file:
            file_handler = logging.FileHandler(self.config.file_path, encoding='utf-8')
            file_handler.setFormatter(detailed_formatter)
            self.logger.addHandler(file_handler)
            
            # Separate performance log file
            perf_handler = logging.FileHandler(
                self.config.file_path.replace('.log', '_performance.log'), 
                encoding='utf-8'
            )
            perf_handler.setFormatter(performance_formatter)
            self.performance_logger.addHandler(perf_handler)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(detailed_formatter)
        self.logger.addHandler(console_handler)
        
        # Set levels
        level = getattr(logging, self.config.level.upper(), logging.INFO)
        self.logger.setLevel(level)
        self.performance_logger.setLevel(logging.INFO)
        self.model_logger.setLevel(level)
        self.trace_logger.setLevel(logging.DEBUG)
    
    def _load_config_from_env(self):
        """Load configuration from environment variables"""
        env_mapping = {
            'RAG_LOG': 'enabled',
            'RAG_LOG_LEVEL': 'level',
            'RAG_LOG_TO_FILE': 'to_file',
            'RAG_LOG_FILE': 'file_path',
            'RAG_LOG_MODEL_LOADING': 'model_loading',
            'RAG_LOG_RETRIEVAL': 'retrieval_performance',
            'RAG_LOG_LLM': 'llm_generation',
            'RAG_LOG_TIMING': 'timing_benchmark',
            'RAG_LOG_EVAL': 'model_evaluation',
            'RAG_LOG_DEBUG': 'step_debugging',
            'RAG_LOG_QUALITY': 'quality_analysis',
            'RAG_LOG_TRACE': 'trace_level',
            'RAG_LOG_PERFORMANCE': 'performance_level',
            'RAG_LOG_MODEL_EVAL': 'model_eval_level',
        }
        
        for env_var, config_attr in env_mapping.items():
            value = os.environ.get(env_var)
            if value is not None:
                if config_attr in ['enabled', 'to_file', 'model_loading', 'retrieval_performance', 
                                 'llm_generation', 'timing_benchmark', 'model_evaluation', 
                                 'step_debugging', 'quality_analysis', 'trace_level', 
                                 'performance_level', 'model_eval_level']:
                    setattr(self.config, config_attr, value == "1")
                else:
                    setattr(self.config, config_attr, value)
    
    def _start_config_watcher(self):
        """Start background thread to watch for config changes"""
        def watch_config():
            while True:
                try:
                    self._check_config_reload()
                    time.sleep(self.config.reload_interval)
                except Exception as e:
                    self.logger.error(f"Config watcher error: {e}")
        
        watcher_thread = threading.Thread(target=watch_config, daemon=True)
        watcher_thread.start()
    
    def _check_config_reload(self):
        """Check if config file has changed and reload if necessary"""
        config_path = Path(self.config.config_file)
        if not config_path.exists():
            return
        
        try:
            mtime = config_path.stat().st_mtime
            if mtime > self._last_config_check:
                with self._config_lock:
                    self.reload_config()
                    self._last_config_check = mtime
        except Exception as e:
            self.logger.error(f"Config reload check failed: {e}")
    
    def reload_config(self):
        """Reload configuration from file"""
        config_path = Path(self.config.config_file)
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                
                # Update config
                for key, value in config_data.items():
                    if hasattr(self.config, key):
                        setattr(self.config, key, value)
                
                self._setup_loggers()
                self.info("CONFIG", "Configuration reloaded successfully")
            except Exception as e:
                self.error("CONFIG", f"Failed to reload config: {e}")
    
    def save_config(self):
        """Save current configuration to file"""
        try:
            config_data = asdict(self.config)
            with open(self.config.config_file, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=2, ensure_ascii=False)
            self.info("CONFIG", "Configuration saved successfully")
        except Exception as e:
            self.error("CONFIG", f"Failed to save config: {e}")
    
    # Logging methods with granular control
    def model_loading(self, message: str, **kwargs):
        """Log model loading events"""
        if self.config.enabled and self.config.model_loading:
            self.model_logger.info(f"[MODEL] {message}", extra=kwargs)
    
    def retrieval_performance(self, message: str, **kwargs):
        """Log retrieval performance events"""
        if self.config.enabled and self.config.retrieval_performance:
            self.performance_logger.info(f"[RETRIEVE] {message}", extra=kwargs)
    
    def llm_generation(self, message: str, **kwargs):
        """Log LLM generation events"""
        if self.config.enabled and self.config.llm_generation:
            self.logger.info(f"[LLM] {message}", extra=kwargs)
    
    def timing_benchmark(self, message: str, **kwargs):
        """Log timing and benchmark events"""
        if self.config.enabled and self.config.timing_benchmark:
            self.performance_logger.info(f"[TIMING] {message}", extra=kwargs)
    
    def model_evaluation(self, message: str, **kwargs):
        """Log model evaluation events"""
        if self.config.enabled and self.config.model_evaluation:
            self.model_logger.info(f"[EVAL] {message}", extra=kwargs)
    
    def step_debugging(self, message: str, **kwargs):
        """Log step-by-step debugging events"""
        if self.config.enabled and self.config.step_debugging:
            self.trace_logger.debug(f"[DEBUG] {message}", extra=kwargs)
    
    def quality_analysis(self, message: str, **kwargs):
        """Log quality analysis events"""
        if self.config.enabled and self.config.quality_analysis:
            self.logger.info(f"[QUALITY] {message}", extra=kwargs)
    
    # Standard logging methods
    def info(self, category: str, message: str, **kwargs):
        """General info logging"""
        if self.config.enabled:
            exc_info = kwargs.pop("exc_info", None)
            self.logger.info(_redact_if_needed(f"[{category}] {message}"), exc_info=exc_info, extra=kwargs)

    def debug(self, category: str, message: str, **kwargs):
        """Debug logging"""
        if self.config.enabled:
            exc_info = kwargs.pop("exc_info", None)
            self.logger.debug(_redact_if_needed(f"[{category}] {message}"), exc_info=exc_info, extra=kwargs)

    def warning(self, category: str, message: str, **kwargs):
        """Warning logging"""
        if self.config.enabled:
            exc_info = kwargs.pop("exc_info", None)
            self.logger.warning(_redact_if_needed(f"[{category}] {message}"), exc_info=exc_info, extra=kwargs)

    def error(self, category: str, message: str, **kwargs):
        """Error logging"""
        if self.config.enabled:
            exc_info = kwargs.pop("exc_info", None)
            self.logger.error(_redact_if_needed(f"[{category}] {message}"), exc_info=exc_info, extra=kwargs)
    
    # Performance tracking methods
    def start_timer(self, name: str):
        """Start a performance timer"""
        self.timers[name] = time.perf_counter()
    
    def end_timer(self, name: str, log_result: bool = True) -> float:
        """End a performance timer and return elapsed time"""
        if name not in self.timers:
            return 0.0
        
        elapsed = time.perf_counter() - self.timers[name]
        del self.timers[name]
        
        if log_result:
            self.timing_benchmark(f"{name}: {elapsed:.3f}s")
        
        return elapsed
    
    def track_metric(self, name: str, value: Any, category: str = "general"):
        """Track a performance metric"""
        if category not in self.metrics:
            self.metrics[category] = {}
        
        if name not in self.metrics[category]:
            self.metrics[category][name] = []
        
        self.metrics[category][name].append({
            'value': value,
            'timestamp': datetime.now().isoformat()
        })
        
        # Keep only last 1000 entries per metric
        if len(self.metrics[category][name]) > 1000:
            self.metrics[category][name] = self.metrics[category][name][-1000:]
    
    def get_system_info(self) -> Dict[str, Any]:
        """Get current system information"""
        try:
            return {
                'cpu_percent': psutil.cpu_percent(),
                'memory_percent': psutil.virtual_memory().percent,
                'memory_available_gb': psutil.virtual_memory().available / (1024**3),
                'disk_usage_percent': psutil.disk_usage('/').percent if os.name != 'nt' else psutil.disk_usage('C:').percent,
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            self.error("SYSTEM", f"Failed to get system info: {e}")
            return {}
    
    def log_exception(self, category: str, exception: Exception, context: str = ""):
        """Log exception with full traceback"""
        tb_str = traceback.format_exc()
        self.error(category, f"Exception in {context}: {str(exception)}\nTraceback:\n{tb_str}")

# Global logger instance
rag_logger = RAGLogger()
