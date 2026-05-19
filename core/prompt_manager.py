"""
Prompt Template Manager - Singleton pattern for managing prompt templates.

Provides hot-reload capability for prompt templates stored in YAML files.
Templates support variable substitution for context, question, history, etc.
"""

import logging
import threading
import time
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
        render_kwargs = kwargs.copy()

        try:
            system = self.system_prompt.format(**render_kwargs) if self.system_prompt else ""
            user = self.user_prompt.format(**render_kwargs)
            return {"system": system.strip(), "user": user.strip()}
        except KeyError as e:
            raise ValueError(f"Missing variable {e} for template '{self.name}'")

    def get_required_variables(self) -> List[str]:
        """Return list of required variables for this template."""
        return list(self.variables)

    def __repr__(self) -> str:
        return f"PromptTemplate(name='{self.name}', variables={self.variables})"


class PromptManager:
    """
    Manages prompt templates with hot-reload capability.

    Loads templates from YAML files in specified directory.
    Supports hot-reload without server restart.
    """

    def __init__(self, templates_dir: str = "prompts", db_path: Optional[str] = None):
        self.templates_dir = Path(templates_dir)
        self.templates: Dict[str, PromptTemplate] = {}
        self.default_template = "qa_default"
        self.db_path = db_path
        self._swap_lock = threading.RLock()
        self._load_all_templates()

    def _build_templates_from_disk(self) -> Dict[str, PromptTemplate]:
        """Read every YAML in templates_dir and return a fresh dict.

        Pure function — does NOT mutate self.templates. The caller swaps the
        reference atomically under self._swap_lock so readers never see an
        empty / half-cleared dict (P3-conc atomic swap).
        """
        new_templates: Dict[str, PromptTemplate] = {}
        new_default = self.default_template

        if not self.templates_dir.exists():
            logger.warning(f"Templates dir not found: {self.templates_dir}")
            return new_templates

        for yaml_file in self.templates_dir.glob("*.yaml"):
            try:
                with open(yaml_file, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                if not data:
                    logger.warning(f"Empty template file: {yaml_file}")
                    continue
                if "default_template" in data:
                    new_default = data["default_template"]
                for name, config in data.get("templates", {}).items():
                    new_templates[name] = PromptTemplate(name, config)
                    logger.debug(f"Loaded template: {name}")
            except yaml.YAMLError as e:
                logger.error(f"YAML parse error in {yaml_file}: {e}")
            except Exception as e:
                logger.error(f"Failed to load {yaml_file}: {e}")

        self.default_template = new_default
        return new_templates

    def _load_all_templates(self) -> None:
        """Initial load — build dict and assign under lock."""
        new_templates = self._build_templates_from_disk()
        with self._swap_lock:
            self.templates = new_templates
        logger.info(f"Loaded {len(new_templates)} templates from {self.templates_dir}")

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

        Atomic swap: builds a fresh dict from disk, THEN swaps the reference
        under _swap_lock. Readers always see either the old or the new dict —
        never an empty / half-cleared one (P3-conc).

        Writes a row to reload_signals so other workers detect the change.

        Returns:
            Dict with reload status and template count.
        """
        new_templates = self._build_templates_from_disk()
        with self._swap_lock:
            old_count = len(self.templates)
            self.templates = new_templates
        new_count = len(new_templates)

        if self.db_path:
            self._write_reload_signal()

        logger.info(f"Templates reloaded: {old_count} -> {new_count}")
        return {
            "status": "reloaded",
            "previous_count": old_count,
            "current_count": new_count,
            "templates": list(new_templates.keys())
        }

    def _write_reload_signal(self) -> None:
        """Tell other workers via reload_signals that prompts changed."""
        try:
            from core.shared_store import open_durable_connection

            conn = open_durable_connection(self.db_path)
            try:
                conn.execute(
                    "INSERT INTO reload_signals(component, signal_at, payload) "
                    "VALUES (?, ?, ?) "
                    "ON CONFLICT(component) DO UPDATE SET "
                    "signal_at=excluded.signal_at, payload=excluded.payload",
                    ("prompts", time.time(), None),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception as e:
            logger.warning(f"Failed to write prompts reload signal: {e}")

    def check_remote_reload_signal(self) -> Optional[float]:
        """Return latest signal_at for prompts, or None if no signal recorded.

        Workers poll this to decide whether their template cache is stale.
        """
        if not self.db_path:
            return None
        try:
            from core.shared_store import open_durable_connection

            conn = open_durable_connection(self.db_path)
            try:
                row = conn.execute(
                    "SELECT signal_at FROM reload_signals WHERE component=?",
                    ("prompts",),
                ).fetchone()
            finally:
                conn.close()
            return row[0] if row else None
        except Exception as e:
            logger.warning(f"Failed to read prompts reload signal: {e}")
            return None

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
