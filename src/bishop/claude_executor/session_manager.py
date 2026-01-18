"""
Session Manager

Manages Claude Code sessions with concurrency limits and lifecycle handling.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable

from bishop.claude_executor.executor import (
    ClaudeExecutor,
    ExecutionResult,
    ExecutorError,
    SessionConfig,
    SessionState,
)
from bishop.config import settings


class SessionLimitError(Exception):
    """Raised when session limit is exceeded."""
    pass


class SessionNotFoundError(Exception):
    """Raised when session is not found."""
    pass


@dataclass
class Session:
    """Represents a Claude session."""

    id: str
    config: SessionConfig
    state: SessionState
    created_at: datetime
    last_activity: datetime
    container_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_active(self) -> bool:
        """Check if session is active."""
        return self.state in (SessionState.PENDING, SessionState.RUNNING)

    @property
    def idle_seconds(self) -> float:
        """Get seconds since last activity."""
        return (datetime.now() - self.last_activity).total_seconds()


class SessionManager:
    """
    Manages Claude Code sessions with concurrency limits.

    Features:
    - Configurable maximum concurrent sessions
    - Idle timeout cleanup
    - Session lifecycle management
    - Event callbacks for session state changes
    """

    def __init__(
        self,
        executor: ClaudeExecutor | None = None,
        max_sessions: int | None = None,
        idle_timeout_seconds: int = 300,
    ):
        """
        Initialize session manager.

        Args:
            executor: Claude executor instance
            max_sessions: Maximum concurrent sessions
            idle_timeout_seconds: Timeout for idle sessions
        """
        self.executor = executor or ClaudeExecutor()
        self.max_sessions = max_sessions or settings.claude_max_sessions
        self.idle_timeout_seconds = idle_timeout_seconds

        self._sessions: dict[str, Session] = {}
        self._lock = asyncio.Lock()
        self._cleanup_task: asyncio.Task | None = None
        self._callbacks: dict[str, list[Callable]] = {
            "session_created": [],
            "session_started": [],
            "session_completed": [],
            "session_failed": [],
            "session_terminated": [],
        }

    async def start(self) -> None:
        """Start the session manager and cleanup task."""
        if self._cleanup_task is None:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def stop(self) -> None:
        """Stop the session manager and cleanup all sessions."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None

        # Cleanup all sessions
        for session_id in list(self._sessions.keys()):
            await self.terminate_session(session_id)

    def on(self, event: str, callback: Callable) -> None:
        """
        Register an event callback.

        Args:
            event: Event name (session_created, session_started, etc.)
            callback: Callback function
        """
        if event in self._callbacks:
            self._callbacks[event].append(callback)

    def _emit(self, event: str, session: Session, **kwargs) -> None:
        """Emit an event to registered callbacks."""
        for callback in self._callbacks.get(event, []):
            try:
                callback(session, **kwargs)
            except Exception:
                pass  # Don't let callback errors break the flow

    async def create_session(
        self,
        config: SessionConfig,
        session_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Session:
        """
        Create a new Claude session.

        Args:
            config: Session configuration
            session_id: Optional session ID
            metadata: Optional session metadata

        Returns:
            Created Session

        Raises:
            SessionLimitError: If max sessions exceeded
        """
        async with self._lock:
            # Check session limit
            active_count = sum(1 for s in self._sessions.values() if s.is_active)
            if active_count >= self.max_sessions:
                raise SessionLimitError(
                    f"Maximum sessions ({self.max_sessions}) exceeded"
                )

            session_id = session_id or str(uuid.uuid4())[:8]
            now = datetime.now()

            session = Session(
                id=session_id,
                config=config,
                state=SessionState.PENDING,
                created_at=now,
                last_activity=now,
                metadata=metadata or {},
            )

            self._sessions[session_id] = session
            self._emit("session_created", session)

            return session

    async def start_session(
        self,
        session_id: str,
    ) -> Session:
        """
        Start a pending session.

        Args:
            session_id: Session ID

        Returns:
            Updated Session
        """
        session = self._sessions.get(session_id)
        if not session:
            raise SessionNotFoundError(f"Session {session_id} not found")

        if session.state != SessionState.PENDING:
            raise ExecutorError(
                f"Cannot start session in state {session.state}"
            )

        try:
            # Start interactive session
            _, container = await self.executor.execute_interactive(
                session.config,
                session_id=session_id,
            )

            session.state = SessionState.RUNNING
            session.container_id = container.id if hasattr(container, 'id') else None
            session.last_activity = datetime.now()

            self._emit("session_started", session)
            return session

        except Exception as e:
            session.state = SessionState.FAILED
            self._emit("session_failed", session, error=str(e))
            raise

    async def execute_in_session(
        self,
        session_id: str,
        command: str,
    ) -> str:
        """
        Execute a command in an existing session.

        Args:
            session_id: Session ID
            command: Command to execute

        Returns:
            Command output
        """
        session = self._sessions.get(session_id)
        if not session:
            raise SessionNotFoundError(f"Session {session_id} not found")

        if session.state != SessionState.RUNNING:
            raise ExecutorError(
                f"Session {session_id} is not running (state: {session.state})"
            )

        try:
            result = await self.executor.send_message(session_id, command)
            session.last_activity = datetime.now()
            return result
        except Exception as e:
            session.state = SessionState.FAILED
            self._emit("session_failed", session, error=str(e))
            raise

    async def execute_oneshot(
        self,
        command: str,
        config: SessionConfig,
        metadata: dict[str, Any] | None = None,
    ) -> ExecutionResult:
        """
        Execute a single command without persistent session.

        Args:
            command: Command to execute
            config: Session configuration
            metadata: Optional metadata

        Returns:
            ExecutionResult
        """
        # Create temporary session for tracking
        session = await self.create_session(config, metadata=metadata)

        try:
            session.state = SessionState.RUNNING
            session.last_activity = datetime.now()
            self._emit("session_started", session)

            result = await self.executor.execute(
                command=command,
                session_config=config,
                session_id=session.id,
            )

            session.state = result.state
            session.last_activity = datetime.now()

            if result.state == SessionState.COMPLETED:
                self._emit("session_completed", session, result=result)
            else:
                self._emit("session_failed", session, result=result)

            return result

        finally:
            # Remove session after one-shot execution
            self._sessions.pop(session.id, None)

    async def terminate_session(self, session_id: str) -> bool:
        """
        Terminate a session.

        Args:
            session_id: Session ID

        Returns:
            True if terminated successfully
        """
        session = self._sessions.pop(session_id, None)
        if not session:
            return False

        result = await self.executor.terminate(session_id)
        session.state = SessionState.TERMINATED

        self._emit("session_terminated", session)
        return result

    async def get_session(self, session_id: str) -> Session | None:
        """
        Get a session by ID.

        Args:
            session_id: Session ID

        Returns:
            Session or None
        """
        return self._sessions.get(session_id)

    def list_sessions(
        self,
        active_only: bool = False,
    ) -> list[Session]:
        """
        List all sessions.

        Args:
            active_only: Only return active sessions

        Returns:
            List of sessions
        """
        sessions = list(self._sessions.values())
        if active_only:
            sessions = [s for s in sessions if s.is_active]
        return sessions

    async def _cleanup_loop(self) -> None:
        """Background task to cleanup idle sessions."""
        while True:
            try:
                await asyncio.sleep(30)  # Check every 30 seconds
                await self._cleanup_idle_sessions()
            except asyncio.CancelledError:
                break
            except Exception:
                pass  # Log error but continue

    async def _cleanup_idle_sessions(self) -> int:
        """
        Cleanup sessions that have been idle too long.

        Returns:
            Number of sessions cleaned up
        """
        count = 0
        for session_id, session in list(self._sessions.items()):
            if session.is_active and session.idle_seconds > self.idle_timeout_seconds:
                await self.terminate_session(session_id)
                count += 1
        return count

    @property
    def active_session_count(self) -> int:
        """Get number of active sessions."""
        return sum(1 for s in self._sessions.values() if s.is_active)

    @property
    def available_slots(self) -> int:
        """Get number of available session slots."""
        return max(0, self.max_sessions - self.active_session_count)

    async def wait_for_slot(self, timeout: float = 60.0) -> bool:
        """
        Wait for an available session slot.

        Args:
            timeout: Maximum time to wait

        Returns:
            True if slot became available
        """
        start_time = datetime.now()
        while self.available_slots == 0:
            if (datetime.now() - start_time).total_seconds() > timeout:
                return False
            await asyncio.sleep(1)
        return True
