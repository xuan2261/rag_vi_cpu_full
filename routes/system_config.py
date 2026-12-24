"""
App config management API endpoints: /config/*
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict

from core.auth import require_admin
from core.responses import error_response, ErrorCode
from .state import get_app_state

logger = logging.getLogger(__name__)

_ADMIN = [Depends(require_admin)]
router = APIRouter(tags=["Config"], dependencies=_ADMIN)


def _strict_mode() -> str:
    from core.config_values import get_config
    return "ignore" if get_config().STRICT_CONFIG_SCHEMA == "warn" else "forbid"


def _warn_on_unknown_keys(model_instance: BaseModel, raw_body: dict):
    unknown = set(raw_body.keys()) - set(model_instance.__class__.model_fields.keys())
    if unknown:
        logger.warning(f"Detected unknown config keys: {unknown}")
        from core.health import get_metrics
        get_metrics().inc_counter("config_unknown_keys_total", len(unknown))


class ConfigUpdateReq(BaseModel):
    # Model Settings
    llm_model_path: Optional[str] = Field(None, max_length=4096)
    embedding_model_path: Optional[str] = Field(None, max_length=4096)
    reranker_model_path: Optional[str] = Field(None, max_length=4096)
    normalize_embeddings: Optional[bool] = None
    
    # UI Settings
    theme: Optional[str] = Field(None, max_length=50)
    default_kb: Optional[str] = Field(None, max_length=100)
    auto_save_chat: Optional[bool] = None
    show_debug_info: Optional[bool] = None
    force_vietnamese: Optional[bool] = None
    use_hybrid_search: Optional[bool] = None
    use_reranker: Optional[bool] = None
    multi_hop_enabled: Optional[bool] = None
    show_citations: Optional[bool] = None
    show_performance_metrics: Optional[bool] = None
    compact_mode: Optional[bool] = None
    
    # Advanced settings
    debug_enabled: Optional[bool] = None
    performance_tracking: Optional[bool] = None
    auto_migration: Optional[bool] = None
    
    # RAGConfig values
    context_length: Optional[int] = Field(None, ge=512, le=131072)
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0)
    top_p: Optional[float] = Field(None, ge=0.0, le=1.0)
    repeat_penalty: Optional[float] = Field(None, ge=0.0, le=2.0)
    
    # Thresholds
    kb_router_thresholds: Optional[Dict[str, float]] = None

    model_config = ConfigDict(extra=_strict_mode())


class UIConfigUpdateReq(BaseModel):
    theme: Optional[str] = Field(None, max_length=50)
    default_kb: Optional[str] = Field(None, max_length=100)
    auto_save_chat: Optional[bool] = None
    show_debug_info: Optional[bool] = None
    force_vietnamese: Optional[bool] = None
    use_hybrid_search: Optional[bool] = None
    use_reranker: Optional[bool] = None
    multi_hop_enabled: Optional[bool] = None
    show_citations: Optional[bool] = None
    show_performance_metrics: Optional[bool] = None
    compact_mode: Optional[bool] = None

    model_config = ConfigDict(extra=_strict_mode())


class ConfigImportReq(BaseModel):
    version: Optional[str] = Field(None, max_length=50)
    created_at: Optional[str] = Field(None, max_length=100)
    updated_at: Optional[str] = Field(None, max_length=100)
    model_settings: Optional[Dict[str, Any]] = None
    ui_settings: Optional[Dict[str, Any]] = None
    debug_enabled: Optional[bool] = None
    performance_tracking: Optional[bool] = None
    auto_migration: Optional[bool] = None
    custom_settings: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra=_strict_mode())


@router.get("/config")
def api_get_config():
    """Get current application configuration"""
    app_config = get_app_state().app_config

    if app_config is None: return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    return {"ok": True, "config": app_config.export_config()}


@router.post("/config")
async def api_update_config(req: ConfigUpdateReq, request: Request):
    """Update application configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    if _strict_mode() == "ignore":
        try:
            raw_body = await request.json()
            _warn_on_unknown_keys(req, raw_body)
        except Exception as e:
            logger.exception("Failed to read raw body for unknown keys check")

    try:
        updates = req.model_dump(exclude_none=True)
        saved_keys = []
        for key, value in updates.items():
            if app_config.set_setting(key, value):
                saved_keys.append(key)
            elif app_config.validate_setting(key, value):
                # Validated but persistence failed → infra issue. Report which
                # keys were already persisted so the caller can reconcile.
                return error_response(
                    ErrorCode.INTERNAL_ERROR,
                    "Internal error: settings update failed; check server logs",
                    details={"saved_keys": saved_keys, "failed_key": key},
                    status_code=500,
                )
            else:
                # Rejected by validation (e.g. blocked path injection) → benign refuse.
                logger.warning(f"Config validation rejected: {key}={value}")

        return {
            "ok": True,
            "message": f"Updated {len(saved_keys)}/{len(updates)} settings",
            "config": app_config.export_config(),
        }
    except HTTPException:
        raise
    except (ValueError, KeyError) as e:
        logger.warning("Config update error: %s", e)
        return error_response(ErrorCode.VALIDATION_ERROR, str(e), status_code=400)
    except Exception as e:
        logger.exception("Unexpected error in /config POST")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/config/ui")
def api_get_ui_config():
    """Get current UI configuration"""
    app_config = get_app_state().app_config

    if app_config is None: return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    ui_settings = app_config.get_ui_settings()
    return {"ok": True, "ui_settings": ui_settings.__dict__}


@router.post("/config/ui")
async def api_update_ui_config(req: UIConfigUpdateReq, request: Request):
    """Update UI configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    if _strict_mode() == "ignore":
        try:
            raw_body = await request.json()
            _warn_on_unknown_keys(req, raw_body)
        except Exception:
            pass

    try:
        ui_updates = req.model_dump(exclude_none=True)
        success = app_config.update_ui_settings(**ui_updates)
        if success:
            return {
                "ok": True,
                "message": "UI settings updated successfully",
                "ui_settings": app_config.get_ui_settings().__dict__,
            }
        else:
            return error_response(ErrorCode.INTERNAL_ERROR, "Failed to update UI settings", status_code=500)
    except (ValueError, TypeError) as e:
        logger.warning("UI config update error: %s", e)
        return error_response(ErrorCode.VALIDATION_ERROR, str(e), status_code=400)
    except Exception as e:
        logger.exception("Unexpected error in /config/ui POST")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.post("/config/reset")
def api_reset_config():
    """Reset configuration to defaults"""
    app_config = get_app_state().app_config

    if app_config is None: return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    try:
        success = app_config.reset_to_defaults()
        if success:
            return {
                "ok": True,
                "message": "Configuration reset to defaults",
                "config": app_config.export_config(),
            }
        else:
            return error_response(ErrorCode.INTERNAL_ERROR, "Failed to reset configuration", status_code=500)
    except Exception as e:
        logger.exception("Unexpected error in /config/reset")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/config/export")
def api_export_config():
    """Export complete application configuration"""
    state = get_app_state()
    app_config = state.app_config

    if app_config is None: return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    try:
        config_data = app_config.export_config()

        # Add system information
        system_info = {
            "export_timestamp": datetime.now().isoformat(),
            "app_version": "2.0",
            "current_models": {
                "llm": state.current_llm_path,
                "embedding": state.current_emb_path,
            },
        }

        return {"ok": True, "config": config_data, "system_info": system_info}
    except Exception as e:
        logger.exception("Unexpected error in /config/export")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.post("/config/import")
async def api_import_config(req: ConfigImportReq, request: Request):
    """Import application configuration"""
    app_config = get_app_state().app_config

    if app_config is None: return error_response(ErrorCode.SERVICE_UNAVAILABLE, "App Config Manager not available", status_code=503)

    if _strict_mode() == "ignore":
        try:
            raw_body = await request.json()
            _warn_on_unknown_keys(req, raw_body)
        except Exception:
            pass

    try:
        config_data = req.model_dump(exclude_none=True)
        success = app_config.import_config(config_data)
        if success:
            return {
                "ok": True,
                "message": "Configuration imported successfully",
                "config": app_config.export_config(),
            }
        else:
            return error_response(ErrorCode.INTERNAL_ERROR, "Failed to import configuration", status_code=500)
    except (json.JSONDecodeError, ValueError, KeyError) as e:
        logger.warning("Config import validation error: %s", e)
        return error_response(ErrorCode.VALIDATION_ERROR, str(e), status_code=400)
    except Exception as e:
        logger.exception("Unexpected error in /config/import")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/config/backup")
def api_backup_config():
    """Create a backup of current configuration and KB metadata"""
    state = get_app_state()
    app_config = state.app_config
    kb_manager = state.kb_manager

    try:
        backup_data = {
            "timestamp": datetime.now().isoformat(),
            "app_version": "2.0",
            "config": app_config.export_config() if app_config else {},
            "kb_metadata": {},
            "system_info": {
                "current_models": {
                    "llm": state.current_llm_path,
                    "embedding": state.current_emb_path,
                }
            },
        }

        # Include KB metadata if KB Manager is available
        if kb_manager is not None:
            kbs = kb_manager.list_kbs()
            for kb_name in kbs:
                kb_info = kb_manager.get_kb_info(kb_name)
                if kb_info:
                    backup_data["kb_metadata"][kb_name] = kb_info

        return {"ok": True, "backup": backup_data}
    except Exception as e:
        logger.exception("Unexpected error in /config/backup")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)
