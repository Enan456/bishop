"""
Claude Code Executor

Provides Docker-based isolated execution of Claude Code.
Implements security constraints and resource limits.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, AsyncIterator

import docker
from docker.errors import ContainerError, DockerException, ImageNotFound

from bishop.config import settings


class ExecutorError(Exception):
    """Base error for executor operations."""
    pass


class ContainerNotFoundError(ExecutorError):
    """Container not found or not running."""
    pass


class ExecutionTimeoutError(ExecutorError):
    """Execution exceeded timeout."""
    pass


class SessionState(str, Enum):
    """State of a Claude session."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TERMINATED = "terminated"


@dataclass
class ExecutionResult:
    """Result of a Claude Code execution."""

    session_id: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    state: SessionState
    started_at: datetime
    completed_at: datetime | None = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SessionConfig:
    """Configuration for a Claude session."""

    workspace_path: Path
    beads_path: Path | None = None
    timeout_seconds: int = 300
    memory_limit: str = "2g"
    cpu_quota: int = 100000  # 1 CPU
    network_mode: str = "bridge"
    environment: dict[str, str] = field(default_factory=dict)


class ClaudeExecutor:
    """
    Docker-based Claude Code executor.

    Provides secure, isolated execution of Claude Code with:
    - Resource limits (memory, CPU)
    - Timeout handling
    - Workspace and Beads directory mounting
    - Streaming output support
    """

    DEFAULT_IMAGE = "bishop-claude:latest"

    def __init__(
        self,
        docker_image: str | None = None,
        docker_client: docker.DockerClient | None = None,
    ):
        """
        Initialize Claude executor.

        Args:
            docker_image: Docker image for Claude Code execution.
            docker_client: Pre-configured Docker client (for testing).
        """
        self.docker_image = docker_image or settings.claude_docker_image
        self._client = docker_client
        self._containers: dict[str, Any] = {}

    @property
    def client(self) -> docker.DockerClient:
        """Get or create Docker client."""
        if self._client is None:
            try:
                self._client = docker.from_env()
            except DockerException as e:
                raise ExecutorError(f"Failed to connect to Docker: {e}")
        return self._client

    def _ensure_image_exists(self) -> bool:
        """Check if the Docker image exists, build if not."""
        try:
            self.client.images.get(self.docker_image)
            return True
        except ImageNotFound:
            return False

    def _build_container_config(
        self,
        session_config: SessionConfig,
    ) -> dict[str, Any]:
        """
        Build Docker container configuration.

        Args:
            session_config: Session configuration

        Returns:
            Docker container create kwargs
        """
        # Build volume mounts
        volumes = {
            str(session_config.workspace_path): {
                "bind": "/workspace",
                "mode": "rw",
            }
        }

        # Mount Beads directory if specified
        if session_config.beads_path and session_config.beads_path.exists():
            volumes[str(session_config.beads_path)] = {
                "bind": "/workspace/.beads",
                "mode": "rw",
            }

        # Build environment variables
        environment = {
            "ANTHROPIC_API_KEY": (
                settings.anthropic_api_key.get_secret_value()
                if settings.anthropic_api_key
                else ""
            ),
            "TERM": "xterm-256color",
            **session_config.environment,
        }

        return {
            "image": self.docker_image,
            "volumes": volumes,
            "environment": environment,
            "working_dir": "/workspace",
            "network_mode": session_config.network_mode,
            "mem_limit": session_config.memory_limit,
            "cpu_quota": session_config.cpu_quota,
            "stdin_open": True,
            "tty": True,
            "detach": True,
            "remove": False,  # We'll clean up manually
            "security_opt": ["no-new-privileges"],
            "cap_drop": ["ALL"],
            "cap_add": ["NET_BIND_SERVICE"],  # Minimal capability
        }

    async def execute(
        self,
        command: str,
        session_config: SessionConfig,
        session_id: str | None = None,
    ) -> ExecutionResult:
        """
        Execute a Claude Code command.

        Args:
            command: Command/prompt to execute
            session_config: Session configuration
            session_id: Optional session ID (generated if not provided)

        Returns:
            ExecutionResult with output and status
        """
        session_id = session_id or str(uuid.uuid4())[:8]
        started_at = datetime.now()

        if not self._ensure_image_exists():
            raise ExecutorError(
                f"Docker image {self.docker_image} not found. "
                "Please build the image first."
            )

        container = None
        try:
            # Create container
            container_config = self._build_container_config(session_config)
            container_config["name"] = f"bishop-claude-{session_id}"
            container_config["command"] = [
                "claude",
                "--print",
                command,
            ]

            container = self.client.containers.create(**container_config)
            self._containers[session_id] = container

            # Start container
            container.start()

            # Wait for completion with timeout
            result = await asyncio.wait_for(
                asyncio.to_thread(
                    container.wait,
                    timeout=session_config.timeout_seconds,
                ),
                timeout=session_config.timeout_seconds + 5,
            )

            # Get logs
            stdout = container.logs(stdout=True, stderr=False).decode("utf-8")
            stderr = container.logs(stdout=False, stderr=True).decode("utf-8")

            completed_at = datetime.now()
            duration_ms = int((completed_at - started_at).total_seconds() * 1000)

            exit_code = result.get("StatusCode", -1)
            state = SessionState.COMPLETED if exit_code == 0 else SessionState.FAILED

            return ExecutionResult(
                session_id=session_id,
                exit_code=exit_code,
                stdout=stdout,
                stderr=stderr,
                duration_ms=duration_ms,
                state=state,
                started_at=started_at,
                completed_at=completed_at,
            )

        except asyncio.TimeoutError:
            if container:
                container.kill()
            raise ExecutionTimeoutError(
                f"Execution exceeded timeout of {session_config.timeout_seconds}s"
            )

        except ContainerError as e:
            return ExecutionResult(
                session_id=session_id,
                exit_code=e.exit_status,
                stdout="",
                stderr=str(e),
                duration_ms=0,
                state=SessionState.FAILED,
                started_at=started_at,
                error=str(e),
            )

        except Exception as e:
            raise ExecutorError(f"Execution failed: {e}")

        finally:
            # Cleanup container
            if container:
                try:
                    container.remove(force=True)
                except Exception:
                    pass
                self._containers.pop(session_id, None)

    async def execute_interactive(
        self,
        session_config: SessionConfig,
        session_id: str | None = None,
    ) -> tuple[str, Any]:
        """
        Start an interactive Claude session.

        Args:
            session_config: Session configuration
            session_id: Optional session ID

        Returns:
            Tuple of (session_id, container)
        """
        session_id = session_id or str(uuid.uuid4())[:8]

        if not self._ensure_image_exists():
            raise ExecutorError(
                f"Docker image {self.docker_image} not found. "
                "Please build the image first."
            )

        container_config = self._build_container_config(session_config)
        container_config["name"] = f"bishop-claude-{session_id}"
        container_config["command"] = ["claude"]

        container = self.client.containers.create(**container_config)
        self._containers[session_id] = container
        container.start()

        return session_id, container

    async def send_message(
        self,
        session_id: str,
        message: str,
    ) -> str:
        """
        Send a message to an interactive session.

        Args:
            session_id: Session ID
            message: Message to send

        Returns:
            Response from Claude
        """
        container = self._containers.get(session_id)
        if not container:
            raise ContainerNotFoundError(f"Session {session_id} not found")

        # Execute command in running container
        exec_result = container.exec_run(
            cmd=["claude", "--print", message],
            stdin=False,
            tty=True,
        )

        return exec_result.output.decode("utf-8")

    async def stream_output(
        self,
        session_id: str,
    ) -> AsyncIterator[str]:
        """
        Stream output from a running session.

        Args:
            session_id: Session ID

        Yields:
            Output chunks
        """
        container = self._containers.get(session_id)
        if not container:
            raise ContainerNotFoundError(f"Session {session_id} not found")

        for chunk in container.logs(stream=True, follow=True):
            yield chunk.decode("utf-8")

    async def terminate(self, session_id: str) -> bool:
        """
        Terminate a running session.

        Args:
            session_id: Session ID

        Returns:
            True if terminated successfully
        """
        container = self._containers.pop(session_id, None)
        if not container:
            return False

        try:
            container.kill()
            container.remove(force=True)
            return True
        except Exception:
            return False

    async def get_session_status(self, session_id: str) -> SessionState:
        """
        Get the status of a session.

        Args:
            session_id: Session ID

        Returns:
            Current session state
        """
        container = self._containers.get(session_id)
        if not container:
            return SessionState.TERMINATED

        try:
            container.reload()
            status = container.status

            if status == "running":
                return SessionState.RUNNING
            elif status == "exited":
                return SessionState.COMPLETED
            elif status == "created":
                return SessionState.PENDING
            else:
                return SessionState.FAILED
        except Exception:
            return SessionState.TERMINATED

    async def cleanup_all(self) -> int:
        """
        Cleanup all running sessions.

        Returns:
            Number of sessions cleaned up
        """
        count = 0
        for session_id in list(self._containers.keys()):
            if await self.terminate(session_id):
                count += 1
        return count

    def list_sessions(self) -> list[str]:
        """
        List all active session IDs.

        Returns:
            List of session IDs
        """
        return list(self._containers.keys())
