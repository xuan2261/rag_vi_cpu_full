"""
=============================================================================
                    APPLICATION CONFIG MANAGER - HỆ THỐNG CẤU HÌNH
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================

Module quản lý cấu hình ứng dụng với persistence và hot-reload:
- Lưu trữ cài đặt người dùng
- Khôi phục cài đặt khi khởi động
- Hot-reload configuration
- Model preferences persistence
- User interface settings

Tác giả: Khoa Kỹ thuật Cơ sở - Học viện Hải quân
Phiên bản: 1.0 - Application Config System
"""

import os
import json
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from core.rag_logger import rag_logger


class ConfigCorruptedError(Exception):
    """Exception raised when the configuration file is corrupted."""
    pass


@dataclass
class ModelSettings:
    """Model configuration settings — CHI chua model paths + embedding config.
    Cac config runtime (context_length, gpu_layers, threads, hybrid_alpha, ...)
    da chuyen sang RAGConfig singleton (core/config_values.py)."""
    llm_model_path: str = ""
    embedding_model_path: str = ""
    reranker_model_path: str = ""
    normalize_embeddings: bool = True


@dataclass
class UISettings:
    """User interface settings"""
    theme: str = "dark"  # "dark" or "light"
    default_kb: str = "default"
    auto_save_chat: bool = True
    show_debug_info: bool = False
    
    # Chat settings
    force_vietnamese: bool = True
    use_hybrid_search: bool = True
    use_reranker: bool = True
    multi_hop_enabled: bool = False
    
    # Display settings
    show_citations: bool = True
    show_performance_metrics: bool = False
    compact_mode: bool = False


@dataclass
class AppConfig:
    """Main application configuration"""
    version: str = "2.0"
    created_at: str = ""
    updated_at: str = ""
    
    # Settings
    model_settings: Optional[ModelSettings] = None
    ui_settings: Optional[UISettings] = None

    # Advanced settings
    debug_enabled: bool = False
    performance_tracking: bool = True
    auto_migration: bool = True

    # Custom settings
    custom_settings: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.model_settings is None:
            self.model_settings = ModelSettings()
        if self.ui_settings is None:
            self.ui_settings = UISettings()
        if self.custom_settings is None:
            self.custom_settings = {}
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "version": self.version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "model_settings": asdict(self.model_settings) if self.model_settings else {},
            "ui_settings": asdict(self.ui_settings) if self.ui_settings else {},
            "debug_enabled": self.debug_enabled,
            "performance_tracking": self.performance_tracking,
            "auto_migration": self.auto_migration,
            "custom_settings": self.custom_settings or {}
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AppConfig':
        """Create from dictionary"""
        config = cls()
        config.version = data.get("version", "2.0")
        config.created_at = data.get("created_at", datetime.now().isoformat())
        config.updated_at = data.get("updated_at", datetime.now().isoformat())
        config.debug_enabled = data.get("debug_enabled", False)
        config.performance_tracking = data.get("performance_tracking", True)
        config.auto_migration = data.get("auto_migration", True)
        config.custom_settings = data.get("custom_settings", {})
        
        # Load model settings (backward-compatible: bo qua fields cu da chuyen sang RAGConfig)
        model_data = data.get("model_settings", {})
        _model_fields = {f.name for f in ModelSettings.__dataclass_fields__.values()}
        model_data = {k: v for k, v in model_data.items() if k in _model_fields}
        config.model_settings = ModelSettings(**model_data)
        
        # Load UI settings
        ui_data = data.get("ui_settings", {})
        config.ui_settings = UISettings(**ui_data)
        
        return config


from core.atomic_write import _write_text_atomic


def _validate_config_path(key: str, value: Any) -> bool:
    """Xác thực model paths sử dụng _validate_model_path chia sẻ từ routes.models."""
    whitelist = {"llm_model_path", "embedding_model_path", "reranker_model_path"}
    
    # Default-Deny: Chặn bất kỳ key nào kết thúc bằng _path hoặc chứa path nhưng không nằm trong whitelist
    is_path_key = "path" in key.lower() or key.endswith("_path")
    if is_path_key and key not in whitelist:
        rag_logger.warning("CONFIG", f"Rejected untrusted path key: {key}")
        return False
        
    if key in whitelist:
        try:
            from routes.models import _validate_model_path
            from core.config_values import get_config
            config = get_config()
            
            # Giải quyết base directory tương ứng
            if key == "llm_model_path":
                _validate_model_path(value, config.LLM_MODELS_DIR, "LLM")
            elif key == "embedding_model_path":
                _validate_model_path(value, config.EMBEDDING_MODELS_DIR, "EMBEDDING")
            elif key == "reranker_model_path":
                _validate_model_path(value, config.RERANKER_MODELS_DIR, "RERANKER")
        except Exception as e:
            rag_logger.warning("CONFIG", f"Path validation failed for {key}={value}: {e}")
            return False
            
    return True


class AppConfigManager:
    """Application Configuration Manager"""
    
    def __init__(self, config_file: str = "app_config.json"):
        try:
            self.config_file = Path(config_file)
            self.config = AppConfig()
            self.lock = threading.RLock()  # Use RLock to prevent deadlock

            rag_logger.info("CONFIG", f"Initializing config manager with file: {self.config_file}")

            # Load existing config or create default
            if not self.load_config():
                rag_logger.info("CONFIG", "Creating default configuration")
                if not self.save_config():
                    rag_logger.error("CONFIG", "Failed to save default configuration")

            rag_logger.info("CONFIG", f"App Config Manager initialized successfully")

        except ConfigCorruptedError:
            raise
        except Exception as e:
            rag_logger.error("CONFIG", f"Failed to initialize config manager: {e}")
            import traceback
            rag_logger.error("CONFIG", f"Init traceback: {traceback.format_exc()}")
            # Fallback to basic config
            self.config = AppConfig()
            self.lock = threading.RLock()
    
    def load_config(self) -> bool:
        """Load configuration from file"""
        try:
            if self.config_file.exists():
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.config = AppConfig.from_dict(data)
                    rag_logger.info("CONFIG", f"Loaded configuration from {self.config_file}")
                    return True
            else:
                rag_logger.info("CONFIG", "No existing config file found, using defaults")
                self.save_config()  # Create default config file
                return True
        except (json.JSONDecodeError, OSError, ValueError) as e:
            rag_logger.error("CONFIG", f"Corrupted config at {self.config_file}: {e}. "
                                      f"Restore from VCS or filesystem snapshot.")
            raise ConfigCorruptedError(f"Corrupted config at {self.config_file}: {e}") from e
        except Exception as e:
            rag_logger.error("CONFIG", f"Failed to load config: {e}")
            self.config = AppConfig()  # Use defaults
            return False

    def save_config(self) -> bool:
        """Save configuration to file atomically"""
        try:
            rag_logger.debug("CONFIG", f"Attempting to save config to {self.config_file}")

            # Update timestamp
            self.config.updated_at = datetime.now().isoformat()

            # Convert to dict outside of file operations
            config_dict = self.config.to_dict()
            rag_logger.debug("CONFIG", f"Config converted to dict, keys: {list(config_dict.keys())}")

            # Ensure directory exists
            self.config_file.parent.mkdir(parents=True, exist_ok=True)

            content = json.dumps(config_dict, ensure_ascii=False, indent=2)
            _write_text_atomic(self.config_file, content)

            rag_logger.info("CONFIG", f"Successfully saved configuration to {self.config_file}")
            return True
        except Exception as e:
            rag_logger.error("CONFIG", f"Failed to save config: {e}")
            import traceback
            rag_logger.error("CONFIG", f"Save config traceback: {traceback.format_exc()}")
            return False
    
    def get_model_settings(self) -> ModelSettings:
        """Get current model settings"""
        if self.config.model_settings is None:
            self.config.model_settings = ModelSettings()
        return self.config.model_settings
    
    def update_model_settings(self, **kwargs) -> bool:
        """Update model settings"""
        try:
            with self.lock:
                # Validate all path keys before mutating in-memory settings.
                if self.config.model_settings is None:
                    self.config.model_settings = ModelSettings()
                updates: Dict[str, Any] = {}
                for key, value in kwargs.items():
                    if hasattr(self.config.model_settings, key):
                        if (
                            ("path" in key.lower() or key.endswith("_path"))
                            and value != ""
                            and not _validate_config_path(key, value)
                        ):
                            raise ValueError(f"Invalid model path for {key}")
                        updates[key] = value
                for key, value in updates.items():
                    setattr(self.config.model_settings, key, value)

                return self.save_config()
        except ValueError:
            raise
        except Exception as e:
            rag_logger.error("CONFIG", f"Failed to update model settings: {e}")
            return False
    
    def get_ui_settings(self) -> UISettings:
        """Get current UI settings"""
        if self.config.ui_settings is None:
            self.config.ui_settings = UISettings()
        return self.config.ui_settings
    
    def update_ui_settings(self, **kwargs) -> bool:
        """Update UI settings"""
        try:
            with self.lock:
                for key, value in kwargs.items():
                    if hasattr(self.config.ui_settings, key):
                        setattr(self.config.ui_settings, key, value)

                return self.save_config()
        except Exception as e:
            rag_logger.error("CONFIG", f"Failed to update UI settings: {e}")
            return False

    def get_kb_router_thresholds(self) -> Dict[str, float]:
        """Return persisted KB router thresholds with defaults from core.kb_router."""
        from core.kb_router import (
            DEFAULT_ABS_FLOOR,
            DEFAULT_DELTA_HIGH,
            DEFAULT_DELTA_LOW,
        )
        custom = self.config.custom_settings or {}
        stored = custom.get("kb_router_thresholds") or {}
        return {
            "delta_high": float(stored.get("delta_high", DEFAULT_DELTA_HIGH)),
            "delta_low": float(stored.get("delta_low", DEFAULT_DELTA_LOW)),
            "abs_floor": float(stored.get("abs_floor", DEFAULT_ABS_FLOOR)),
        }

    def update_kb_router_thresholds(self, **kwargs) -> bool:
        """Validate + persist KB router threshold overrides.

        Returns False on negative values or when delta_low >= delta_high after merge.
        """
        new_vals = self.get_kb_router_thresholds()
        for key in ("delta_high", "delta_low", "abs_floor"):
            if key in kwargs and kwargs[key] is not None:
                try:
                    new_vals[key] = float(kwargs[key])
                except (TypeError, ValueError):
                    return False
        if any(v < 0 for v in new_vals.values()):
            return False
        if new_vals["delta_low"] >= new_vals["delta_high"]:
            return False
        try:
            with self.lock:
                if self.config.custom_settings is None:
                    self.config.custom_settings = {}
                self.config.custom_settings["kb_router_thresholds"] = new_vals
            return self.save_config()
        except Exception as e:
            rag_logger.error(
                "CONFIG", f"Failed to update kb router thresholds: {e}"
            )
            return False
    
    def get_setting(self, key: str, default: Any = None) -> Any:
        """Get a specific setting value"""
        try:
            # Ensure custom_settings is initialized
            if self.config.custom_settings is None:
                self.config.custom_settings = {}

            # Check in custom settings first
            if key in self.config.custom_settings:
                return self.config.custom_settings[key]

            # Check in main config
            if hasattr(self.config, key):
                return getattr(self.config, key)

            # Check in model settings
            if self.config.model_settings and hasattr(self.config.model_settings, key):
                return getattr(self.config.model_settings, key)

            # Check in UI settings
            if self.config.ui_settings and hasattr(self.config.ui_settings, key):
                return getattr(self.config.ui_settings, key)

            return default
        except Exception:
            return default
    
    def validate_setting(self, key: str, value: Any) -> bool:
        """Pure validation of a setting (no persistence, no I/O).

        Lets a caller tell a benign validation reject apart from an
        infrastructure save failure when set_setting returns False.
        """
        return _validate_config_path(key, value)

    def set_setting(self, key: str, value: Any) -> bool:
        """Set a specific setting value"""
        # Validate path keys first (fail closed)
        if not _validate_config_path(key, value):
            return False

        try:
            rag_logger.debug("CONFIG", f"Acquiring lock to set {key} = {value}")

            with self.lock:
                rag_logger.debug("CONFIG", f"Lock acquired, setting {key} = {value}")

                # Ensure all settings objects are initialized
                if self.config.model_settings is None:
                    self.config.model_settings = ModelSettings()
                if self.config.ui_settings is None:
                    self.config.ui_settings = UISettings()
                if self.config.custom_settings is None:
                    self.config.custom_settings = {}

                # Check if it's a main config setting
                if hasattr(self.config, key):
                    setattr(self.config, key, value)
                    self.config.custom_settings.pop(key, None)
                    rag_logger.debug("CONFIG", f"Set main config setting: {key}")
                # Check if it's a model setting
                elif hasattr(self.config.model_settings, key):
                    setattr(self.config.model_settings, key, value)
                    self.config.custom_settings.pop(key, None)
                    rag_logger.debug("CONFIG", f"Set model setting: {key}")
                # Check if it's a UI setting
                elif hasattr(self.config.ui_settings, key):
                    setattr(self.config.ui_settings, key, value)
                    self.config.custom_settings.pop(key, None)
                    rag_logger.debug("CONFIG", f"Set UI setting: {key}")
                # Store in custom settings
                else:
                    self.config.custom_settings[key] = value
                    rag_logger.debug("CONFIG", f"Set custom setting: {key}")

                rag_logger.debug("CONFIG", f"About to save config after setting {key}")
                result = self.save_config()
                rag_logger.debug("CONFIG", f"Config save result for {key}: {result}")
                return result

        except Exception as e:
            rag_logger.error("CONFIG", f"Failed to set setting {key}: {e}")
            import traceback
            rag_logger.error("CONFIG", f"Set setting traceback: {traceback.format_exc()}")
            return False
    
    def reset_to_defaults(self) -> bool:
        """Reset configuration to defaults"""
        try:
            with self.lock:
                self.config = AppConfig()
                return self.save_config()
        except Exception as e:
            rag_logger.error("CONFIG", f"Failed to reset config: {e}")
            return False
    
    def export_config(self) -> Dict[str, Any]:
        """Export configuration as dictionary"""
        return self.config.to_dict()
    
    def import_config(self, config_data: Dict[str, Any]) -> bool:
        """Import configuration from dictionary"""
        try:
            model_data = config_data.get("model_settings") or {}
            if isinstance(model_data, dict):
                for key, value in model_data.items():
                    if (
                        ("path" in key.lower() or key.endswith("_path"))
                        and value != ""
                        and not _validate_config_path(key, value)
                    ):
                        raise ValueError(f"Invalid model path in import: {key}")

            custom_data = config_data.get("custom_settings") or {}
            if isinstance(custom_data, dict):
                for key, value in custom_data.items():
                    if not _validate_config_path(key, value):
                        raise ValueError(f"Invalid custom path setting in import: {key}")

            with self.lock:
                self.config = AppConfig.from_dict(config_data)
                return self.save_config()
        except ValueError:
            raise
        except Exception as e:
            rag_logger.error("CONFIG", f"Failed to import config: {e}")
            return False


# Global instance
app_config_manager = None

def get_app_config() -> AppConfigManager:
    """Get global App Config Manager instance"""
    global app_config_manager
    
    if app_config_manager is None:
        app_config_manager = AppConfigManager()
    
    return app_config_manager
