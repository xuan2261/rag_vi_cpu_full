"""
Prompt Template Manager - Singleton pattern for managing prompt templates.

Provides hot-reload capability for prompt templates stored in YAML files.
Templates support variable substitution for context, question, history, etc.
"""

import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

logger = logging.getLogger(__name__)


class PromptTemplate:
    """Single prompt template with variable substitution."""

    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.description = config.get("description", "")
        self.system_prompt = config.get("system", "")
        self.user_prompt = config.get("user", "")
        self.variables = config.get("variables", [])

    def render(self, **kwargs) -> Dict[str, str]:
        """
        Render template with variables.

        Args:
            **kwargs: Variable values to substitute (context, question, etc.)

        Returns:
            Dict with 'system' and 'user' keys containing rendered prompts.

        Raises:
            ValueError: If required variable is missing.
        """
        # Provide default values for optional variables
        render_kwargs = kwargs.copy()

        # Handle optional 'tail' variable with empty default
        if "tail" not in render_kwargs and "tail" in self.variables:
            render_kwargs["tail"] = ""

        try:
            system = self.system_prompt.format(**render_kwargs) if self.system_prompt else ""
            user = self.user_prompt.format(**render_kwargs)
            return {"system": system.strip(), "user": user.strip()}
        except KeyError as e:
            raise ValueError(f"Missing variable {e} for template '{self.name}'")

    def get_required_variables(self) -> List[str]:
        """Return list of required variables for this template."""
        return [v for v in self.variables if v != "tail"]

    def __repr__(self) -> str:
        return f"PromptTemplate(name='{self.name}', variables={self.variables})"


class PromptManager:
    """
    Manages prompt templates with hot-reload capability.

    Loads templates from YAML files in specified directory.
    Supports hot-reload without server restart.
    """

    def __init__(self, templates_dir: str = "prompts"):
        self.templates_dir = Path(templates_dir)
        self.templates: Dict[str, PromptTemplate] = {}
        self.default_template = "qa_default"
        self._load_all_templates()

    def _load_all_templates(self) -> None:
        """Load all YAML template files from templates directory."""
        if not self.templates_dir.exists():
            logger.warning(f"Templates dir not found: {self.templates_dir}")
            return

        loaded_count = 0
        for yaml_file in self.templates_dir.glob("*.yaml"):
            count = self._load_template_file(yaml_file)
            loaded_count += count

        logger.info(f"Loaded {loaded_count} templates from {self.templates_dir}")

    def _load_template_file(self, filepath: Path) -> int:
        """
        Load templates from a single YAML file.

        Returns:
            Number of templates loaded from this file.
        """
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)

            if not data:
                logger.warning(f"Empty template file: {filepath}")
                return 0

            # Set default template if specified
            if "default_template" in data:
                self.default_template = data["default_template"]

            # Load templates
            templates_data = data.get("templates", {})
            count = 0
            for name, config in templates_data.items():
                self.templates[name] = PromptTemplate(name, config)
                logger.debug(f"Loaded template: {name}")
                count += 1

            return count

        except yaml.YAMLError as e:
            logger.error(f"YAML parse error in {filepath}: {e}")
            return 0
        except Exception as e:
            logger.error(f"Failed to load {filepath}: {e}")
            return 0

    def get_template(self, name: Optional[str] = None) -> PromptTemplate:
        """
        Get template by name, fallback to default if not found.

        Args:
            name: Template name. If None, returns default template.

        Returns:
            PromptTemplate instance.
        """
        template_name = name or self.default_template

        if template_name not in self.templates:
            logger.warning(f"Template '{template_name}' not found, using default")
            template_name = self.default_template

        if template_name not in self.templates:
            # Fallback: create minimal default template
            logger.error("Default template not found, creating minimal fallback")
            return PromptTemplate("fallback", {
                "system": "Bạn là trợ lý AI của Học viện Hải quân Việt Nam.",
                "user": "Câu hỏi: {question}\n\nThông tin:\n{context}\n\nTrả lời:",
                "variables": ["context", "question"]
            })

        return self.templates[template_name]

    def reload(self) -> Dict[str, Any]:
        """
        Hot-reload templates from disk.

        Returns:
            Dict with reload status and template count.
        """
        old_count = len(self.templates)
        self.templates.clear()
        self._load_all_templates()
        new_count = len(self.templates)

        logger.info(f"Templates reloaded: {old_count} -> {new_count}")
        return {
            "status": "reloaded",
            "previous_count": old_count,
            "current_count": new_count,
            "templates": list(self.templates.keys())
        }

    def list_templates(self) -> Dict[str, str]:
        """
        List all available templates with descriptions.

        Returns:
            Dict mapping template name to description.
        """
        return {name: t.description for name, t in self.templates.items()}

    def get_template_info(self, name: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed info about a specific template.

        Returns:
            Dict with template details or None if not found.
        """
        if name not in self.templates:
            return None

        template = self.templates[name]
        return {
            "name": template.name,
            "description": template.description,
            "variables": template.variables,
            "system_prompt_preview": template.system_prompt[:200] + "..."
            if len(template.system_prompt) > 200 else template.system_prompt,
            "user_prompt_preview": template.user_prompt[:200] + "..."
            if len(template.user_prompt) > 200 else template.user_prompt,
        }

    def __len__(self) -> int:
        return len(self.templates)

    def __contains__(self, name: str) -> bool:
        return name in self.templates


# Singleton instance with thread safety
_prompt_manager: Optional[PromptManager] = None
_prompt_manager_lock = threading.Lock()


def get_prompt_manager(templates_dir: str = "prompts") -> PromptManager:
    """
    Get the singleton PromptManager instance (thread-safe).

    Args:
        templates_dir: Directory containing template YAML files.

    Returns:
        PromptManager singleton instance.
    """
    global _prompt_manager
    if _prompt_manager is None:
        with _prompt_manager_lock:
            # Double-check locking pattern
            if _prompt_manager is None:
                _prompt_manager = PromptManager(templates_dir)
    return _prompt_manager


def reset_prompt_manager() -> None:
    """Reset singleton for testing purposes (thread-safe)."""
    global _prompt_manager
    with _prompt_manager_lock:
        _prompt_manager = None
