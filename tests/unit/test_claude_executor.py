"""
Tests for Claude Code executor.
"""

import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from bishop.claude_executor.executor import (
    ClaudeExecutor,
    ContainerNotFoundError,
    ExecutionResult,
    ExecutionTimeoutError,
    ExecutorError,
    SessionConfig,
    SessionState,
)
from bishop.claude_executor.session_manager import (
    Session,
    SessionLimitError,
    SessionManager,
    SessionNotFoundError,
)
from bishop.claude_executor.message_handler import (
    Conversation,
    Message,
    MessageHandler,
    MessageType,
)


class TestSessionConfig:
    """Tests for SessionConfig."""

    def test_create_config(self, tmp_path):
        """Test creating a session config."""
        config = SessionConfig(
            workspace_path=tmp_path,
            timeout_seconds=120,
            memory_limit="1g",
        )

        assert config.workspace_path == tmp_path
        assert config.timeout_seconds == 120
        assert config.memory_limit == "1g"
        assert config.cpu_quota == 100000
        assert config.network_mode == "bridge"

    def test_default_values(self, tmp_path):
        """Test default config values."""
        config = SessionConfig(workspace_path=tmp_path)

        assert config.timeout_seconds == 300
        assert config.memory_limit == "2g"
        assert config.environment == {}


class TestExecutionResult:
    """Tests for ExecutionResult."""

    def test_create_result(self):
        """Test creating an execution result."""
        result = ExecutionResult(
            session_id="test-123",
            exit_code=0,
            stdout="Hello World",
            stderr="",
            duration_ms=1500,
            state=SessionState.COMPLETED,
            started_at=datetime.now(),
        )

        assert result.session_id == "test-123"
        assert result.exit_code == 0
        assert result.stdout == "Hello World"
        assert result.state == SessionState.COMPLETED

    def test_failed_result(self):
        """Test a failed execution result."""
        result = ExecutionResult(
            session_id="test-456",
            exit_code=1,
            stdout="",
            stderr="Error: command failed",
            duration_ms=500,
            state=SessionState.FAILED,
            started_at=datetime.now(),
            error="Command failed",
        )

        assert result.exit_code == 1
        assert result.state == SessionState.FAILED
        assert result.error == "Command failed"


class TestClaudeExecutor:
    """Tests for ClaudeExecutor."""

    def test_init(self):
        """Test executor initialization."""
        executor = ClaudeExecutor(docker_image="test-image:latest")

        assert executor.docker_image == "test-image:latest"
        assert executor._containers == {}

    def test_build_container_config(self, tmp_path):
        """Test building Docker container config."""
        executor = ClaudeExecutor()

        config = SessionConfig(
            workspace_path=tmp_path,
            memory_limit="4g",
            cpu_quota=200000,
        )

        # Directly call the method - it doesn't need Docker client
        container_config = executor._build_container_config(config)

        assert str(tmp_path) in container_config["volumes"]
        assert container_config["mem_limit"] == "4g"
        assert container_config["cpu_quota"] == 200000
        assert container_config["working_dir"] == "/workspace"
        assert "no-new-privileges" in container_config["security_opt"]

    def test_list_sessions_empty(self):
        """Test listing sessions when none exist."""
        executor = ClaudeExecutor()
        assert executor.list_sessions() == []

    @pytest.mark.asyncio
    async def test_get_session_status_terminated(self):
        """Test getting status of non-existent session."""
        executor = ClaudeExecutor()
        status = await executor.get_session_status("nonexistent")
        assert status == SessionState.TERMINATED

    @pytest.mark.asyncio
    async def test_terminate_nonexistent(self):
        """Test terminating non-existent session."""
        executor = ClaudeExecutor()
        result = await executor.terminate("nonexistent")
        assert result is False

    @pytest.mark.asyncio
    async def test_cleanup_all_empty(self):
        """Test cleanup when no sessions exist."""
        executor = ClaudeExecutor()
        count = await executor.cleanup_all()
        assert count == 0


class TestSession:
    """Tests for Session dataclass."""

    def test_create_session(self, tmp_path):
        """Test creating a session."""
        config = SessionConfig(workspace_path=tmp_path)
        now = datetime.now()

        session = Session(
            id="test-session",
            config=config,
            state=SessionState.PENDING,
            created_at=now,
            last_activity=now,
        )

        assert session.id == "test-session"
        assert session.state == SessionState.PENDING
        assert session.is_active is True

    def test_is_active_running(self, tmp_path):
        """Test is_active for running session."""
        config = SessionConfig(workspace_path=tmp_path)
        session = Session(
            id="test",
            config=config,
            state=SessionState.RUNNING,
            created_at=datetime.now(),
            last_activity=datetime.now(),
        )
        assert session.is_active is True

    def test_is_active_completed(self, tmp_path):
        """Test is_active for completed session."""
        config = SessionConfig(workspace_path=tmp_path)
        session = Session(
            id="test",
            config=config,
            state=SessionState.COMPLETED,
            created_at=datetime.now(),
            last_activity=datetime.now(),
        )
        assert session.is_active is False


class TestSessionManager:
    """Tests for SessionManager."""

    def test_init(self):
        """Test session manager initialization."""
        manager = SessionManager(max_sessions=10)

        assert manager.max_sessions == 10
        assert manager.active_session_count == 0
        assert manager.available_slots == 10

    @pytest.mark.asyncio
    async def test_create_session(self, tmp_path):
        """Test creating a session."""
        manager = SessionManager(max_sessions=5)
        config = SessionConfig(workspace_path=tmp_path)

        session = await manager.create_session(config)

        assert session.id is not None
        assert session.state == SessionState.PENDING
        assert manager.active_session_count == 1

    @pytest.mark.asyncio
    async def test_create_session_limit_exceeded(self, tmp_path):
        """Test session limit enforcement."""
        manager = SessionManager(max_sessions=2)
        config = SessionConfig(workspace_path=tmp_path)

        # Create max sessions
        await manager.create_session(config)
        await manager.create_session(config)

        # Third should fail
        with pytest.raises(SessionLimitError):
            await manager.create_session(config)

    @pytest.mark.asyncio
    async def test_terminate_session(self, tmp_path):
        """Test terminating a session."""
        executor = MagicMock()
        executor.terminate = AsyncMock(return_value=True)

        manager = SessionManager(executor=executor, max_sessions=5)
        config = SessionConfig(workspace_path=tmp_path)

        session = await manager.create_session(config)
        result = await manager.terminate_session(session.id)

        assert result is True
        assert await manager.get_session(session.id) is None

    @pytest.mark.asyncio
    async def test_list_sessions(self, tmp_path):
        """Test listing sessions."""
        manager = SessionManager(max_sessions=5)
        config = SessionConfig(workspace_path=tmp_path)

        await manager.create_session(config)
        await manager.create_session(config)

        sessions = manager.list_sessions()
        assert len(sessions) == 2

    @pytest.mark.asyncio
    async def test_list_sessions_active_only(self, tmp_path):
        """Test listing only active sessions."""
        manager = SessionManager(max_sessions=5)
        config = SessionConfig(workspace_path=tmp_path)

        session1 = await manager.create_session(config)
        session2 = await manager.create_session(config)

        # Mark one as completed
        session1.state = SessionState.COMPLETED

        active_sessions = manager.list_sessions(active_only=True)
        assert len(active_sessions) == 1
        assert active_sessions[0].id == session2.id

    def test_event_callbacks(self, tmp_path):
        """Test event callback registration."""
        manager = SessionManager()

        callback_called = []

        def on_created(session):
            callback_called.append("created")

        manager.on("session_created", on_created)

        # Callbacks are in the list
        assert len(manager._callbacks["session_created"]) == 1


class TestMessage:
    """Tests for Message dataclass."""

    def test_create_message(self):
        """Test creating a message."""
        message = Message(
            id="msg-123",
            type=MessageType.USER_MESSAGE,
            content="Hello Claude",
            role="user",
        )

        assert message.id == "msg-123"
        assert message.type == MessageType.USER_MESSAGE
        assert message.content == "Hello Claude"
        assert message.role == "user"

    def test_to_dict(self):
        """Test converting message to dictionary."""
        message = Message(
            id="msg-456",
            type=MessageType.ASSISTANT_MESSAGE,
            content="Hello! How can I help?",
            role="assistant",
        )

        data = message.to_dict()

        assert data["id"] == "msg-456"
        assert data["type"] == "assistant_message"
        assert data["content"] == "Hello! How can I help?"
        assert data["role"] == "assistant"
        assert "timestamp" in data

    def test_from_dict(self):
        """Test creating message from dictionary."""
        data = {
            "id": "msg-789",
            "type": "user_message",
            "content": "Test content",
            "role": "user",
            "timestamp": "2024-01-15T10:00:00",
        }

        message = Message.from_dict(data)

        assert message.id == "msg-789"
        assert message.type == MessageType.USER_MESSAGE
        assert message.content == "Test content"


class TestConversation:
    """Tests for Conversation dataclass."""

    def test_create_conversation(self):
        """Test creating a conversation."""
        conversation = Conversation(
            id="conv-123",
            session_id="session-456",
        )

        assert conversation.id == "conv-123"
        assert conversation.session_id == "session-456"
        assert conversation.messages == []

    def test_add_message(self):
        """Test adding messages to conversation."""
        conversation = Conversation(id="conv-1", session_id="sess-1")

        message = Message(
            id="msg-1",
            type=MessageType.USER_MESSAGE,
            content="Hello",
        )

        conversation.add_message(message)

        assert len(conversation.messages) == 1
        assert conversation.last_message == message

    def test_get_context(self):
        """Test getting conversation context."""
        conversation = Conversation(id="conv-1", session_id="sess-1")

        conversation.add_message(
            Message(id="1", type=MessageType.USER_MESSAGE, content="Hi", role="user")
        )
        conversation.add_message(
            Message(
                id="2",
                type=MessageType.ASSISTANT_MESSAGE,
                content="Hello!",
                role="assistant",
            )
        )
        conversation.add_message(
            Message(
                id="3", type=MessageType.USER_MESSAGE, content="Help me", role="user"
            )
        )

        context = conversation.get_context()

        assert len(context) == 3
        assert context[0]["role"] == "user"
        assert context[0]["content"] == "Hi"
        assert context[1]["role"] == "assistant"


class TestMessageHandler:
    """Tests for MessageHandler."""

    def test_init(self):
        """Test message handler initialization."""
        handler = MessageHandler()

        assert handler._conversations == {}
        assert handler._processing is False

    def test_create_conversation(self):
        """Test creating a conversation."""
        handler = MessageHandler()

        conversation = handler.create_conversation(
            session_id="session-123",
            metadata={"user": "test"},
        )

        assert conversation.session_id == "session-123"
        assert conversation.metadata["user"] == "test"
        assert conversation.id in handler._conversations

    def test_get_conversation(self):
        """Test getting a conversation."""
        handler = MessageHandler()

        created = handler.create_conversation(session_id="sess-1")
        retrieved = handler.get_conversation(created.id)

        assert retrieved == created

    def test_get_conversation_not_found(self):
        """Test getting non-existent conversation."""
        handler = MessageHandler()

        result = handler.get_conversation("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_send_message(self):
        """Test sending a message."""
        handler = MessageHandler()
        conversation = handler.create_conversation(session_id="sess-1")

        message = await handler.send_message(
            conversation_id=conversation.id,
            content="Hello Claude",
        )

        assert message.type == MessageType.USER_MESSAGE
        assert message.content == "Hello Claude"
        assert len(conversation.messages) == 1

    @pytest.mark.asyncio
    async def test_send_message_conversation_not_found(self):
        """Test sending message to non-existent conversation."""
        handler = MessageHandler()

        with pytest.raises(ValueError) as exc_info:
            await handler.send_message(
                conversation_id="nonexistent",
                content="Hello",
            )

        assert "not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_receive_response(self):
        """Test receiving a response."""
        handler = MessageHandler()
        conversation = handler.create_conversation(session_id="sess-1")

        message = await handler.receive_response(
            conversation_id=conversation.id,
            response={"content": "Hello! How can I help?"},
        )

        assert message.type == MessageType.ASSISTANT_MESSAGE
        assert message.role == "assistant"
        assert len(conversation.messages) == 1

    @pytest.mark.asyncio
    async def test_receive_tool_use_response(self):
        """Test receiving a tool use response."""
        handler = MessageHandler()
        conversation = handler.create_conversation(session_id="sess-1")

        message = await handler.receive_response(
            conversation_id=conversation.id,
            response={
                "tool_use": True,
                "content": {"name": "read_file", "input": {"path": "/test"}},
            },
        )

        assert message.type == MessageType.TOOL_USE

    def test_clear_conversation(self):
        """Test clearing a conversation."""
        handler = MessageHandler()
        conversation = handler.create_conversation(session_id="sess-1")

        result = handler.clear_conversation(conversation.id)

        assert result is True
        assert handler.get_conversation(conversation.id) is None

    def test_export_conversation(self):
        """Test exporting a conversation."""
        handler = MessageHandler()
        conversation = handler.create_conversation(
            session_id="sess-1",
            metadata={"project": "bishop"},
        )

        exported = handler.export_conversation(conversation.id)

        assert exported is not None
        assert exported["id"] == conversation.id
        assert exported["session_id"] == "sess-1"
        assert exported["metadata"]["project"] == "bishop"
        assert "created_at" in exported
