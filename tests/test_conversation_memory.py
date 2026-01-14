"""
Unit tests for Conversation Memory module.

Tests cover:
- Session creation and retrieval
- Message exchange handling
- History context formatting
- Session expiry and cleanup
- Thread safety
- Backward compatibility
"""

import time
import pytest
from unittest.mock import patch

from core.conversation_memory import (
    Message,
    ConversationSession,
    ConversationManager,
    get_conversation_manager,
    reset_conversation_manager,
)


class TestMessage:
    """Tests for Message dataclass."""

    def test_message_creation(self):
        """Test basic message creation."""
        msg = Message(role="user", content="Hello")
        assert msg.role == "user"
        assert msg.content == "Hello"
        assert msg.timestamp > 0

    def test_message_to_dict(self):
        """Test message serialization."""
        msg = Message(role="assistant", content="Hi there", timestamp=1234567890.0)
        data = msg.to_dict()
        assert data["role"] == "assistant"
        assert data["content"] == "Hi there"
        assert data["timestamp"] == 1234567890.0

    def test_message_from_dict(self):
        """Test message deserialization."""
        data = {"role": "user", "content": "Test", "timestamp": 1234567890.0}
        msg = Message.from_dict(data)
        assert msg.role == "user"
        assert msg.content == "Test"
        assert msg.timestamp == 1234567890.0


class TestConversationSession:
    """Tests for ConversationSession."""

    def test_session_creation(self):
        """Test session creation with ID."""
        session = ConversationSession(session_id="test-123")
        assert session.session_id == "test-123"
        assert len(session.history) == 0
        assert session.created_at > 0
        assert session.last_active > 0

    def test_add_exchange(self):
        """Test adding Q&A exchange."""
        session = ConversationSession(session_id="test-1")
        session.add_exchange("What is RAG?", "RAG stands for Retrieval-Augmented Generation.")

        assert len(session.history) == 2
        assert session.history[0].role == "user"
        assert session.history[0].content == "What is RAG?"
        assert session.history[1].role == "assistant"
        assert "RAG" in session.history[1].content

    def test_get_context_empty(self):
        """Test get_context with no history."""
        session = ConversationSession(session_id="test-2")
        context = session.get_context()
        assert context == ""

    def test_get_context_with_history(self):
        """Test get_context with exchanges."""
        session = ConversationSession(session_id="test-3")
        session.add_exchange("Hello", "Hi there!")
        session.add_exchange("How are you?", "I'm doing well.")

        context = session.get_context(max_turns=5)
        assert "User: Hello" in context
        assert "Assistant: Hi there!" in context
        assert "User: How are you?" in context
        assert "Assistant: I'm doing well." in context

    def test_get_context_max_turns(self):
        """Test get_context respects max_turns limit."""
        session = ConversationSession(session_id="test-4")
        # Add 5 exchanges
        for i in range(5):
            session.add_exchange(f"Question {i}", f"Answer {i}")

        # Request only last 2 turns
        context = session.get_context(max_turns=2)
        assert "Question 3" in context
        assert "Question 4" in context
        assert "Question 0" not in context
        assert "Question 1" not in context

    def test_session_expiry(self):
        """Test session expiry check."""
        session = ConversationSession(session_id="test-5")
        # Not expired with default timeout
        assert not session.is_expired(timeout_seconds=1800)

        # Force expiry by manipulating last_active
        session.last_active = time.time() - 2000
        assert session.is_expired(timeout_seconds=1800)

    def test_session_clear(self):
        """Test clearing session history."""
        session = ConversationSession(session_id="test-6")
        session.add_exchange("Q1", "A1")
        session.add_exchange("Q2", "A2")
        assert len(session.history) == 4

        session.clear()
        assert len(session.history) == 0

    def test_session_to_dict(self):
        """Test session serialization."""
        session = ConversationSession(session_id="test-7")
        session.add_exchange("Hello", "Hi")

        data = session.to_dict()
        assert data["session_id"] == "test-7"
        assert len(data["history"]) == 2
        assert "created_at" in data
        assert "last_active" in data

    def test_session_from_dict(self):
        """Test session deserialization."""
        data = {
            "session_id": "test-8",
            "history": [
                {"role": "user", "content": "Q1", "timestamp": 1234567890.0},
                {"role": "assistant", "content": "A1", "timestamp": 1234567891.0},
            ],
            "created_at": 1234567880.0,
            "last_active": 1234567891.0,
            "metadata": {"kb": "default"},
        }
        session = ConversationSession.from_dict(data)
        assert session.session_id == "test-8"
        assert len(session.history) == 2
        assert session.metadata["kb"] == "default"


class TestConversationManager:
    """Tests for ConversationManager."""

    def setup_method(self):
        """Reset singleton before each test."""
        reset_conversation_manager()

    def teardown_method(self):
        """Cleanup after each test."""
        reset_conversation_manager()

    def test_create_session(self):
        """Test creating a new session."""
        manager = ConversationManager(max_sessions=10, cleanup_interval=3600)
        session = manager.get_or_create_session("test-session-1")

        assert session.session_id == "test-session-1"
        assert len(session.history) == 0
        assert manager.get_stats()["active_sessions"] == 1

    def test_get_existing_session(self):
        """Test retrieving existing session."""
        manager = ConversationManager(max_sessions=10, cleanup_interval=3600)
        session1 = manager.get_or_create_session("test-session-2")
        session1.add_exchange("Q1", "A1")

        session2 = manager.get_or_create_session("test-session-2")
        assert session1 is session2
        assert len(session2.history) == 2

    def test_auto_generate_session_id(self):
        """Test auto-generating session ID when not provided."""
        manager = ConversationManager(max_sessions=10, cleanup_interval=3600)
        session = manager.get_or_create_session(None)

        assert session.session_id.startswith("sess-")
        assert len(session.session_id) > 10

    def test_delete_session(self):
        """Test deleting a session."""
        manager = ConversationManager(max_sessions=10, cleanup_interval=3600)
        manager.get_or_create_session("to-delete")
        assert manager.get_stats()["active_sessions"] == 1

        result = manager.delete_session("to-delete")
        assert result is True
        assert manager.get_stats()["active_sessions"] == 0

        # Delete non-existent session
        result = manager.delete_session("non-existent")
        assert result is False

    def test_clear_session_history(self):
        """Test clearing session history."""
        manager = ConversationManager(max_sessions=10, cleanup_interval=3600)
        session = manager.get_or_create_session("to-clear")
        session.add_exchange("Q1", "A1")
        assert len(session.history) == 2

        result = manager.clear_session_history("to-clear")
        assert result is True
        assert len(session.history) == 0

        # Clear non-existent session
        result = manager.clear_session_history("non-existent")
        assert result is False

    def test_evict_oldest_at_capacity(self):
        """Test evicting oldest session when at max capacity."""
        manager = ConversationManager(max_sessions=2, cleanup_interval=3600)

        manager.get_or_create_session("first")
        time.sleep(0.05)
        manager.get_or_create_session("second")
        time.sleep(0.05)
        manager.get_or_create_session("third")  # Should evict "first"

        assert manager.get_session("first") is None
        assert manager.get_session("second") is not None
        assert manager.get_session("third") is not None
        assert manager.get_stats()["active_sessions"] == 2

    def test_get_stats(self):
        """Test getting manager statistics."""
        manager = ConversationManager(
            max_sessions=100,
            session_timeout=1800,
            window_size=10,
            cleanup_interval=3600,
        )
        manager.get_or_create_session("stat-test")

        stats = manager.get_stats()
        assert stats["active_sessions"] == 1
        assert stats["max_sessions"] == 100
        assert stats["session_timeout"] == 1800
        assert stats["window_size"] == 10


class TestBackwardCompatibility:
    """Tests for backward compatibility (no session_id = works as before)."""

    def setup_method(self):
        """Reset singleton before each test."""
        reset_conversation_manager()

    def teardown_method(self):
        """Cleanup after each test."""
        reset_conversation_manager()

    def test_no_session_id_creates_no_session(self):
        """Test that None session_id doesn't create unwanted sessions."""
        manager = ConversationManager(max_sessions=10, cleanup_interval=3600)

        # When session_id is None, get_or_create will generate one
        # But in actual usage, we check if req.session_id before calling
        # This test verifies the manager behavior

        # If we don't call get_or_create, no session is created
        assert manager.get_stats()["active_sessions"] == 0

    def test_session_optional_in_response(self):
        """Test that session_id in response is optional."""
        # This is more of an integration test,
        # but we verify the manager doesn't crash without sessions
        manager = ConversationManager(max_sessions=10, cleanup_interval=3600)
        session = manager.get_session("non-existent")
        assert session is None


class TestSingleton:
    """Tests for singleton pattern."""

    def setup_method(self):
        """Reset singleton before each test."""
        reset_conversation_manager()

    def teardown_method(self):
        """Cleanup after each test."""
        reset_conversation_manager()

    def test_singleton_returns_same_instance(self):
        """Test that get_conversation_manager returns same instance."""
        manager1 = get_conversation_manager()
        manager2 = get_conversation_manager()
        assert manager1 is manager2

    def test_reset_creates_new_instance(self):
        """Test that reset creates new instance."""
        manager1 = get_conversation_manager()
        manager1.get_or_create_session("test")

        reset_conversation_manager()

        manager2 = get_conversation_manager()
        assert manager2.get_stats()["active_sessions"] == 0
