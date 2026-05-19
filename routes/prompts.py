"""
Prompts API Router - Endpoints for managing prompt templates.

Provides endpoints to list, view, and hot-reload prompt templates.
All endpoints require admin authentication (Phase 01 Cycle 3 — H4-sec:
template content can leak prompt-injection guard structure to attackers,
so even read paths are gated).
"""

from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException

from core.auth import require_admin
from core.prompt_manager import get_prompt_manager
from core.responses import success_response

router = APIRouter(prefix="/prompts", tags=["prompts"], dependencies=[Depends(require_admin)])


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
def reload_prompts() -> Dict:
    """
    Hot-reload all prompt templates from disk.

    Returns:
        Reload status with previous and current template counts.
    """
    manager = get_prompt_manager()
    result = manager.reload()
    return success_response(data=result)
