"""
Unit tests for Prompt Manager.

Tests template loading, rendering, hot-reload, and fallback behavior.
"""

import tempfile
import pytest
from pathlib import Path

from core.prompt_manager import (
    PromptManager,
    PromptTemplate,
    get_prompt_manager,
    reset_prompt_manager,
)


class TestPromptTemplate:
    """Tests for PromptTemplate class."""

    def test_basic_render(self):
        """Test basic variable substitution."""
        config = {
            "system": "You are a helpful assistant.",
            "user": "Question: {question}\nContext: {context}",
            "variables": ["question", "context"]
        }
        template = PromptTemplate("test", config)

        result = template.render(question="What is AI?", context="AI is artificial intelligence.")

        assert "What is AI?" in result["user"]
        assert "AI is artificial intelligence." in result["user"]
        assert result["system"] == "You are a helpful assistant."

    def test_render_with_optional_tail(self):
        """Test rendering with optional tail variable."""
        config = {
            "system": "System prompt",
            "user": "Question: {question}\n{tail}",
            "variables": ["question", "tail"]
        }
        template = PromptTemplate("test", config)

        # Without tail - should use empty default
        result = template.render(question="Test?")
        assert "Test?" in result["user"]

        # With tail
        result_with_tail = template.render(question="Test?", tail="Extra info")
        assert "Extra info" in result_with_tail["user"]

    def test_render_missing_required_variable(self):
        """Test that missing required variable raises ValueError."""
        config = {
            "system": "System",
            "user": "{question} {context}",
            "variables": ["question", "context"]
        }
        template = PromptTemplate("test", config)

        with pytest.raises(ValueError) as exc_info:
            template.render(question="Test?")  # Missing context

        assert "context" in str(exc_info.value)

    def test_get_required_variables(self):
        """Test getting required variables (excluding tail)."""
        config = {
            "variables": ["question", "context", "tail"]
        }
        template = PromptTemplate("test", config)

        required = template.get_required_variables()
        assert "question" in required
        assert "context" in required
        assert "tail" not in required

    def test_empty_system_prompt(self):
        """Test template with empty system prompt."""
        config = {
            "user": "Question: {question}",
            "variables": ["question"]
        }
        template = PromptTemplate("test", config)

        result = template.render(question="Test?")
        assert result["system"] == ""
        assert "Test?" in result["user"]


class TestPromptManager:
    """Tests for PromptManager class."""

    @pytest.fixture
    def temp_templates_dir(self):
        """Create temporary directory with test templates."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create test template file
            template_content = """
version: "1.0"
default_template: "test_default"

templates:
  test_default:
    name: "Test Default"
    description: "Default test template"
    system: "You are a test assistant."
    user: "Q: {question}\\nC: {context}"
    variables:
      - question
      - context

  test_with_history:
    name: "Test With History"
    description: "Template with history"
    system: "You are a test assistant with memory."
    user: "H: {history}\\nQ: {question}\\nC: {context}"
    variables:
      - history
      - question
      - context
"""
            template_file = Path(tmpdir) / "templates.yaml"
            template_file.write_text(template_content, encoding="utf-8")
            yield tmpdir

    def test_load_templates(self, temp_templates_dir):
        """Test loading templates from directory."""
        manager = PromptManager(temp_templates_dir)

        assert len(manager) == 2
        assert "test_default" in manager
        assert "test_with_history" in manager

    def test_get_template(self, temp_templates_dir):
        """Test getting template by name."""
        manager = PromptManager(temp_templates_dir)

        template = manager.get_template("test_default")
        assert template.name == "test_default"

    def test_get_default_template(self, temp_templates_dir):
        """Test getting default template when None passed."""
        manager = PromptManager(temp_templates_dir)

        template = manager.get_template(None)
        assert template.name == "test_default"

    def test_fallback_to_default(self, temp_templates_dir):
        """Test fallback to default when template not found."""
        manager = PromptManager(temp_templates_dir)

        template = manager.get_template("nonexistent")
        assert template.name == "test_default"

    def test_list_templates(self, temp_templates_dir):
        """Test listing all templates."""
        manager = PromptManager(temp_templates_dir)

        templates = manager.list_templates()
        assert "test_default" in templates
        assert templates["test_default"] == "Default test template"

    def test_reload_templates(self, temp_templates_dir):
        """Test hot-reload functionality."""
        manager = PromptManager(temp_templates_dir)
        original_count = len(manager)

        # Add new template file
        new_content = """
templates:
  new_template:
    name: "New Template"
    description: "Dynamically added"
    system: "New system"
    user: "{question}"
    variables:
      - question
"""
        new_file = Path(temp_templates_dir) / "new_templates.yaml"
        new_file.write_text(new_content, encoding="utf-8")

        # Reload
        result = manager.reload()

        assert result["status"] == "reloaded"
        assert len(manager) > original_count
        assert "new_template" in manager

    def test_get_template_info(self, temp_templates_dir):
        """Test getting detailed template info."""
        manager = PromptManager(temp_templates_dir)

        info = manager.get_template_info("test_default")

        assert info is not None
        assert info["name"] == "test_default"
        assert "variables" in info
        assert "question" in info["variables"]

    def test_nonexistent_template_info(self, temp_templates_dir):
        """Test getting info for nonexistent template."""
        manager = PromptManager(temp_templates_dir)

        info = manager.get_template_info("nonexistent")
        assert info is None

    def test_empty_directory(self):
        """Test loading from empty directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = PromptManager(tmpdir)
            assert len(manager) == 0

    def test_nonexistent_directory(self):
        """Test loading from nonexistent directory."""
        manager = PromptManager("/nonexistent/path/to/templates")
        assert len(manager) == 0

    def test_invalid_yaml(self):
        """Test handling invalid YAML file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_file = Path(tmpdir) / "bad.yaml"
            bad_file.write_text("invalid: yaml: content: [", encoding="utf-8")

            manager = PromptManager(tmpdir)
            # Should not crash, just log error
            assert len(manager) == 0


class TestPromptManagerSingleton:
    """Tests for singleton behavior."""

    def setup_method(self):
        """Reset singleton before each test."""
        reset_prompt_manager()

    def teardown_method(self):
        """Reset singleton after each test."""
        reset_prompt_manager()

    def test_singleton_returns_same_instance(self):
        """Test that get_prompt_manager returns same instance."""
        manager1 = get_prompt_manager()
        manager2 = get_prompt_manager()
        assert manager1 is manager2

    def test_reset_creates_new_instance(self):
        """Test that reset allows new instance creation."""
        manager1 = get_prompt_manager()
        reset_prompt_manager()
        manager2 = get_prompt_manager()
        assert manager1 is not manager2


class TestPromptManagerIntegration:
    """Integration tests with real prompts directory."""

    def test_load_real_templates(self):
        """Test loading templates from actual prompts directory."""
        # Use the actual prompts directory
        manager = PromptManager("prompts")

        # Should load qa_default at minimum
        if len(manager) > 0:
            assert "qa_default" in manager
            template = manager.get_template("qa_default")
            assert template is not None

    def test_render_qa_default(self):
        """Test rendering qa_default template."""
        manager = PromptManager("prompts")

        if "qa_default" in manager:
            template = manager.get_template("qa_default")
            result = template.render(
                context="Test context",
                question="Test question?",
                tail=""
            )
            assert "Test context" in result["user"]
            assert "Test question?" in result["user"]
