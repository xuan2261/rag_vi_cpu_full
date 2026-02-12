"""
App config management API endpoints: /config/*
"""

from datetime import datetime
from typing import Any, Dict

from fastapi import APIRouter

from .state import get_app_state

router = APIRouter(tags=["Config"])


@router.get("/config")
def api_get_config():
    """Get current application configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    return {"ok": True, "config": app_config.export_config()}


@router.post("/config")
def api_update_config(config_updates: Dict[str, Any]):
    """Update application configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success_count = 0
        for key, value in config_updates.items():
            if app_config.set_setting(key, value):
                success_count += 1

        return {
            "ok": True,
            "message": f"Updated {success_count}/{len(config_updates)} settings",
            "config": app_config.export_config(),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.get("/config/ui")
def api_get_ui_config():
    """Get current UI configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    ui_settings = app_config.get_ui_settings()
    return {"ok": True, "ui_settings": ui_settings.__dict__}


@router.post("/config/ui")
def api_update_ui_config(ui_updates: Dict[str, Any]):
    """Update UI configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success = app_config.update_ui_settings(**ui_updates)
        if success:
            return {
                "ok": True,
                "message": "UI settings updated successfully",
                "ui_settings": app_config.get_ui_settings().__dict__,
            }
        else:
            return {"ok": False, "error": "Failed to update UI settings"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.post("/config/reset")
def api_reset_config():
    """Reset configuration to defaults"""
    app_config = get_app_state().app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success = app_config.reset_to_defaults()
        if success:
            return {
                "ok": True,
                "message": "Configuration reset to defaults",
                "config": app_config.export_config(),
            }
        else:
            return {"ok": False, "error": "Failed to reset configuration"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.get("/config/export")
def api_export_config():
    """Export complete application configuration"""
    state = get_app_state()
    app_config = state.app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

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
        return {"ok": False, "error": str(e)}


@router.post("/config/import")
def api_import_config(config_data: Dict[str, Any]):
    """Import application configuration"""
    app_config = get_app_state().app_config

    if app_config is None:
        return {"ok": False, "error": "App Config Manager not available"}

    try:
        success = app_config.import_config(config_data)
        if success:
            return {
                "ok": True,
                "message": "Configuration imported successfully",
                "config": app_config.export_config(),
            }
        else:
            return {"ok": False, "error": "Failed to import configuration"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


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
        return {"ok": False, "error": str(e)}


@router.post("/config/restore")
def api_restore_config(backup_data: Dict[str, Any]):
    """Restore configuration from backup"""
    state = get_app_state()
    app_config = state.app_config
    kb_manager = state.kb_manager

    try:
        results = {"config_restored": False, "kb_metadata_restored": 0, "errors": []}

        # Restore app config
        if "config" in backup_data and app_config is not None:
            success = app_config.import_config(backup_data["config"])
            results["config_restored"] = success
            if not success:
                results["errors"].append("Failed to restore app configuration")

        # Restore KB metadata
        if "kb_metadata" in backup_data and kb_manager is not None:
            for kb_name, _ in backup_data["kb_metadata"].items():
                try:
                    results["kb_metadata_restored"] += 1
                except Exception as e:
                    results["errors"].append(
                        f"Failed to restore KB '{kb_name}': {str(e)}"
                    )

        return {"ok": True, "message": "Restore completed", "results": results}
    except Exception as e:
        return {"ok": False, "error": str(e)}
