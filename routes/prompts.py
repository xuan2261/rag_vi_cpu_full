"""
Prompts API Router - Endpoints for managing prompt templates.

Provides endpoints to list, view, and hot-reload prompt templates.
"""

from typing import Dict, List

from fastapi import APIRouter, HTTPException, Request

from core.prompt_manager import get_prompt_manager
from core.responses import success_response

router = APIRouter(prefix="/prompts", tags=["prompts"])

# Allowed hosts for admin operations (reload)
ADMIN_ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _check_admin_access(request: Request) -> None:
    """
    Check if request is from allowed host for admin operations.

    Raises HTTPException 403 if access denied.
    """
    client_host = request.client.host if request.client else None

    # Allow localhost only for admin operations
    if client_host not in ADMIN_ALLOWED_HOSTS:
        raise HTTPException(
            status_code=403,
            detail="Admin operation only allowed from localhost"
        )


@router.get("/")
def list_prompts() -> Dict:
    """
    List all available prompt templates.

    Returns:
        Dict mapping template name to description.
    """
    manager = get_prompt_manager()
    templates = manager.list_templates()
    return success_response(
        data={
            "templates": templates,
            "count": len(templates),
            "default": manager.default_template
        }
    )


@router.get("/{template_name}")
def get_prompt_info(template_name: str) -> Dict:
    """
    Get detailed info about a specific template.

    Args:
        template_name: Name of the template to get info for.

    Returns:
        Template details including variables and preview.
    """
    manager = get_prompt_manager()
    info = manager.get_template_info(template_name)

    if info is None:
        raise HTTPException(
            status_code=404,
            detail=f"Template '{template_name}' not found"
        )

    return success_response(data=info)


@router.post("/reload")
def reload_prompts(request: Request) -> Dict:
    """
    Hot-reload all prompt templates from disk.

    Requires localhost access for security.

    Returns:
        Reload status with previous and current template counts.
    """
    # Admin operation - check access
    _check_admin_access(request)

    manager = get_prompt_manager()
    result = manager.reload()
    return success_response(
        data=result,
        message="Templates reloaded successfully"
    )
