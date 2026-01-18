"""
Instance Communicator

Enables communication between multiple Claude Code instances.
Supports task delegation, message passing, and coordinated workflows.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable

from bishop.claude_executor.executor import (
    ClaudeExecutor,
    ExecutionResult,
    SessionConfig,
    SessionState,
)
from bishop.claude_executor.session_manager import (
    Session,
    SessionManager,
    SessionNotFoundError,
)
from bishop.models.workspace import Project


class InstanceMessageType(str, Enum):
    """Types of messages between instances."""

    TASK = "task"  # Delegate a task
    QUERY = "query"  # Request information
    RESPONSE = "response"  # Response to a query
    BROADCAST = "broadcast"  # Broadcast to all instances
    STATUS = "status"  # Status update
    SYNC = "sync"  # Synchronization message
    TERMINATE = "terminate"  # Request termination
    DISCOVERY = "discovery"  # Auto-discovery announcement
    HEARTBEAT = "heartbeat"  # Keep-alive signal
    ACK = "ack"  # Acknowledgment


class InstanceState(str, Enum):
    """State of a Claude instance."""

    IDLE = "idle"
    BUSY = "busy"
    WAITING = "waiting"
    ERROR = "error"
    TERMINATED = "terminated"


@dataclass
class InstanceMessage:
    """A message between Claude instances."""

    id: str
    message_type: InstanceMessageType
    sender_id: str
    recipient_id: str | None  # None for broadcast
    content: dict[str, Any]
    created_at: datetime = field(default_factory=datetime.utcnow)
    processed: bool = False
    response_to: str | None = None  # ID of message this responds to

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "type": self.message_type.value,
            "sender": self.sender_id,
            "recipient": self.recipient_id,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
            "processed": self.processed,
            "response_to": self.response_to,
        }


@dataclass
class ClaudeInstance:
    """A managed Claude Code instance."""

    id: str
    name: str
    project: Project | None
    session: Session | None
    state: InstanceState = InstanceState.IDLE
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_activity: datetime = field(default_factory=datetime.utcnow)
    message_queue: list[InstanceMessage] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_available(self) -> bool:
        """Check if instance can accept new tasks."""
        return self.state in (InstanceState.IDLE, InstanceState.WAITING)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "project": self.project.name if self.project else None,
            "state": self.state.value,
            "created_at": self.created_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
            "pending_messages": len(self.message_queue),
        }


class InstanceCommunicator:
    """
    Manages communication between Claude Code instances.

    Features:
    - Create and manage multiple Claude instances
    - Send tasks and messages between instances
    - Broadcast messages to all instances
    - Coordinate multi-instance workflows
    - Track instance states and message queues
    """

    def __init__(
        self,
        session_manager: SessionManager | None = None,
        max_instances: int = 10,
    ):
        """
        Initialize instance communicator.

        Args:
            session_manager: Session manager for Claude execution
            max_instances: Maximum concurrent instances
        """
        self._session_manager = session_manager or SessionManager()
        self._max_instances = max_instances

        self._instances: dict[str, ClaudeInstance] = {}
        self._message_history: list[InstanceMessage] = []
        self._lock = asyncio.Lock()
        self._callbacks: dict[str, list[Callable]] = {
            "instance_created": [],
            "instance_terminated": [],
            "message_sent": [],
            "message_received": [],
            "task_completed": [],
            "instance_discovered": [],
            "response_received": [],
        }
        self._pending_responses: dict[str, asyncio.Future] = {}
        self._discovery_enabled = True
        self._heartbeat_interval = 30.0  # seconds

    # Instance Management
    async def create_instance(
        self,
        name: str,
        project: Project | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ClaudeInstance:
        """
        Create a new Claude instance.

        Args:
            name: Human-readable instance name
            project: Optional project context
            metadata: Optional metadata

        Returns:
            Created ClaudeInstance

        Raises:
            ValueError: If max instances reached
        """
        async with self._lock:
            if len(self._instances) >= self._max_instances:
                raise ValueError(
                    f"Maximum instances ({self._max_instances}) reached"
                )

            instance_id = str(uuid.uuid4())[:8]

            instance = ClaudeInstance(
                id=instance_id,
                name=name,
                project=project,
                session=None,
                metadata=metadata or {},
            )

            self._instances[instance_id] = instance

            await self._notify("instance_created", instance)

            # Auto-discovery: announce new instance to all existing instances
            if self._discovery_enabled and len(self._instances) > 1:
                await self._announce_discovery(instance)

            return instance

    async def terminate_instance(self, instance_id: str) -> bool:
        """
        Terminate a Claude instance.

        Args:
            instance_id: Instance to terminate

        Returns:
            True if terminated successfully
        """
        async with self._lock:
            instance = self._instances.get(instance_id)
            if not instance:
                return False

            # Terminate session if active
            if instance.session and instance.session.is_active:
                try:
                    await self._session_manager.terminate_session(
                        instance.session.id
                    )
                except Exception:
                    pass

            instance.state = InstanceState.TERMINATED

            await self._notify("instance_terminated", instance)

            del self._instances[instance_id]
            return True

    def get_instance(self, instance_id: str) -> ClaudeInstance | None:
        """Get instance by ID."""
        return self._instances.get(instance_id)

    def get_instance_by_name(self, name: str) -> ClaudeInstance | None:
        """Get instance by name."""
        for instance in self._instances.values():
            if instance.name.lower() == name.lower():
                return instance
        return None

    def list_instances(
        self,
        state: InstanceState | None = None,
    ) -> list[ClaudeInstance]:
        """List all instances, optionally filtered by state."""
        instances = list(self._instances.values())
        if state:
            instances = [i for i in instances if i.state == state]
        return instances

    def get_available_instances(self) -> list[ClaudeInstance]:
        """Get instances that can accept new tasks."""
        return [i for i in self._instances.values() if i.is_available]

    # Message Passing
    async def send_message(
        self,
        sender_id: str,
        recipient_id: str | None,
        message_type: InstanceMessageType,
        content: dict[str, Any],
        response_to: str | None = None,
    ) -> InstanceMessage:
        """
        Send a message between instances.

        Args:
            sender_id: Sending instance ID
            recipient_id: Receiving instance ID (None for broadcast)
            message_type: Type of message
            content: Message content
            response_to: ID of message this responds to

        Returns:
            Created InstanceMessage

        Raises:
            ValueError: If sender or recipient not found
        """
        sender = self._instances.get(sender_id)
        if not sender:
            raise ValueError(f"Sender instance not found: {sender_id}")

        if recipient_id and recipient_id not in self._instances:
            raise ValueError(f"Recipient instance not found: {recipient_id}")

        message = InstanceMessage(
            id=str(uuid.uuid4())[:8],
            message_type=message_type,
            sender_id=sender_id,
            recipient_id=recipient_id,
            content=content,
            response_to=response_to,
        )

        self._message_history.append(message)

        # Deliver to recipient(s)
        if recipient_id:
            # Direct message
            recipient = self._instances[recipient_id]
            recipient.message_queue.append(message)
            await self._notify("message_received", message, recipient)
        else:
            # Broadcast to all except sender
            for instance in self._instances.values():
                if instance.id != sender_id:
                    instance.message_queue.append(message)
                    await self._notify("message_received", message, instance)

        await self._notify("message_sent", message, sender)
        sender.last_activity = datetime.utcnow()

        return message

    async def send_task(
        self,
        sender_id: str,
        recipient_id: str,
        task_description: str,
        task_data: dict[str, Any] | None = None,
    ) -> InstanceMessage:
        """
        Send a task to another instance.

        Args:
            sender_id: Sending instance
            recipient_id: Receiving instance
            task_description: Description of the task
            task_data: Additional task data

        Returns:
            Created task message
        """
        content = {
            "description": task_description,
            "data": task_data or {},
        }

        return await self.send_message(
            sender_id=sender_id,
            recipient_id=recipient_id,
            message_type=InstanceMessageType.TASK,
            content=content,
        )

    async def broadcast(
        self,
        sender_id: str,
        message_content: str,
        data: dict[str, Any] | None = None,
    ) -> InstanceMessage:
        """
        Broadcast a message to all instances.

        Args:
            sender_id: Sending instance
            message_content: Message text
            data: Additional data

        Returns:
            Created broadcast message
        """
        content = {
            "message": message_content,
            "data": data or {},
        }

        return await self.send_message(
            sender_id=sender_id,
            recipient_id=None,
            message_type=InstanceMessageType.BROADCAST,
            content=content,
        )

    async def query_instance(
        self,
        sender_id: str,
        recipient_id: str,
        query: str,
        params: dict[str, Any] | None = None,
    ) -> InstanceMessage:
        """
        Send a query to another instance.

        Args:
            sender_id: Sending instance
            recipient_id: Receiving instance
            query: Query string
            params: Query parameters

        Returns:
            Created query message
        """
        content = {
            "query": query,
            "params": params or {},
        }

        return await self.send_message(
            sender_id=sender_id,
            recipient_id=recipient_id,
            message_type=InstanceMessageType.QUERY,
            content=content,
        )

    # Message Processing
    async def process_pending_messages(
        self,
        instance_id: str,
        handler: Callable[[InstanceMessage], Any],
    ) -> list[Any]:
        """
        Process all pending messages for an instance.

        Args:
            instance_id: Instance to process messages for
            handler: Async function to handle each message

        Returns:
            List of handler results
        """
        instance = self._instances.get(instance_id)
        if not instance:
            raise ValueError(f"Instance not found: {instance_id}")

        results = []
        while instance.message_queue:
            message = instance.message_queue.pop(0)
            message.processed = True
            result = await handler(message)
            results.append(result)
            instance.last_activity = datetime.utcnow()

        return results

    def get_pending_messages(
        self,
        instance_id: str,
    ) -> list[InstanceMessage]:
        """Get pending messages for an instance."""
        instance = self._instances.get(instance_id)
        if not instance:
            return []
        return list(instance.message_queue)

    # Task Coordination
    async def delegate_task_to_available(
        self,
        sender_id: str,
        task_description: str,
        task_data: dict[str, Any] | None = None,
        prefer_project: Project | None = None,
    ) -> tuple[ClaudeInstance, InstanceMessage] | None:
        """
        Delegate a task to an available instance.

        Args:
            sender_id: Sending instance
            task_description: Task description
            task_data: Task data
            prefer_project: Preferred project context

        Returns:
            Tuple of (recipient instance, message) or None if no available instance
        """
        available = self.get_available_instances()

        if not available:
            return None

        # Prefer instance with matching project
        recipient = None
        if prefer_project:
            for instance in available:
                if (
                    instance.project
                    and instance.project.path == prefer_project.path
                ):
                    recipient = instance
                    break

        # Fall back to first available
        if not recipient:
            recipient = available[0]

        message = await self.send_task(
            sender_id=sender_id,
            recipient_id=recipient.id,
            task_description=task_description,
            task_data=task_data,
        )

        recipient.state = InstanceState.BUSY

        return recipient, message

    async def wait_for_response(
        self,
        message_id: str,
        timeout_seconds: float = 60.0,
    ) -> InstanceMessage | None:
        """
        Wait for a response to a message.

        Args:
            message_id: Message to wait for response to
            timeout_seconds: Maximum wait time

        Returns:
            Response message or None if timeout
        """
        start = datetime.utcnow()
        while True:
            # Check for response
            for msg in self._message_history:
                if msg.response_to == message_id and msg.message_type == InstanceMessageType.RESPONSE:
                    return msg

            # Check timeout
            elapsed = (datetime.utcnow() - start).total_seconds()
            if elapsed >= timeout_seconds:
                return None

            await asyncio.sleep(0.1)

    # Status and Monitoring
    def get_status(self) -> dict[str, Any]:
        """Get overall communicator status."""
        return {
            "total_instances": len(self._instances),
            "active_instances": len(
                [i for i in self._instances.values() if i.state != InstanceState.TERMINATED]
            ),
            "available_instances": len(self.get_available_instances()),
            "total_messages": len(self._message_history),
            "pending_messages": sum(
                len(i.message_queue) for i in self._instances.values()
            ),
            "instances": [i.to_dict() for i in self._instances.values()],
        }

    # Callbacks
    def on(self, event: str, callback: Callable) -> None:
        """Register event callback."""
        if event in self._callbacks:
            self._callbacks[event].append(callback)

    async def _notify(self, event: str, *args: Any) -> None:
        """Notify callbacks of an event."""
        for callback in self._callbacks.get(event, []):
            if asyncio.iscoroutinefunction(callback):
                await callback(*args)
            else:
                callback(*args)

    # Auto-Discovery
    async def _announce_discovery(self, new_instance: ClaudeInstance) -> None:
        """Announce a new instance to all existing instances."""
        for instance in self._instances.values():
            if instance.id != new_instance.id:
                msg = InstanceMessage(
                    id=str(uuid.uuid4())[:8],
                    message_type=InstanceMessageType.DISCOVERY,
                    sender_id=new_instance.id,
                    recipient_id=instance.id,
                    content={
                        "name": new_instance.name,
                        "project": new_instance.project.name if new_instance.project else None,
                        "capabilities": new_instance.metadata.get("capabilities", []),
                    },
                )
                instance.message_queue.append(msg)
                self._message_history.append(msg)
                await self._notify("instance_discovered", new_instance, instance)

    async def discover_instances(self, sender_id: str) -> list[ClaudeInstance]:
        """
        Manually discover all other instances.

        Args:
            sender_id: Instance requesting discovery

        Returns:
            List of discovered instances
        """
        sender = self._instances.get(sender_id)
        if not sender:
            raise ValueError(f"Sender instance not found: {sender_id}")

        discovered = []
        for instance in self._instances.values():
            if instance.id != sender_id:
                discovered.append(instance)
                # Send discovery message
                msg = InstanceMessage(
                    id=str(uuid.uuid4())[:8],
                    message_type=InstanceMessageType.DISCOVERY,
                    sender_id=instance.id,
                    recipient_id=sender_id,
                    content={
                        "name": instance.name,
                        "state": instance.state.value,
                        "project": instance.project.name if instance.project else None,
                        "capabilities": instance.metadata.get("capabilities", []),
                    },
                )
                sender.message_queue.append(msg)
                self._message_history.append(msg)

        return discovered

    # Response Handling
    async def respond(
        self,
        sender_id: str,
        original_message: InstanceMessage,
        response_content: dict[str, Any],
    ) -> InstanceMessage:
        """
        Send a response to a message.

        Args:
            sender_id: Responding instance ID
            original_message: Message being responded to
            response_content: Response content

        Returns:
            Response message
        """
        response = await self.send_message(
            sender_id=sender_id,
            recipient_id=original_message.sender_id,
            message_type=InstanceMessageType.RESPONSE,
            content=response_content,
            response_to=original_message.id,
        )

        # Resolve any pending futures waiting for this response
        if original_message.id in self._pending_responses:
            future = self._pending_responses.pop(original_message.id)
            if not future.done():
                future.set_result(response)

        await self._notify("response_received", response, original_message)

        return response

    async def acknowledge(
        self,
        sender_id: str,
        original_message: InstanceMessage,
    ) -> InstanceMessage:
        """
        Send an acknowledgment for a message.

        Args:
            sender_id: Acknowledging instance ID
            original_message: Message being acknowledged

        Returns:
            Acknowledgment message
        """
        return await self.send_message(
            sender_id=sender_id,
            recipient_id=original_message.sender_id,
            message_type=InstanceMessageType.ACK,
            content={"ack": True, "original_id": original_message.id},
            response_to=original_message.id,
        )

    # Request-Response Pattern
    async def request(
        self,
        sender_id: str,
        recipient_id: str,
        query: str,
        params: dict[str, Any] | None = None,
        timeout_seconds: float = 30.0,
    ) -> InstanceMessage | None:
        """
        Send a request and wait for response (request-response pattern).

        Args:
            sender_id: Requesting instance
            recipient_id: Target instance
            query: Query string
            params: Query parameters
            timeout_seconds: Maximum wait time

        Returns:
            Response message or None if timeout
        """
        # Send the query
        query_msg = await self.query_instance(
            sender_id=sender_id,
            recipient_id=recipient_id,
            query=query,
            params=params,
        )

        # Create a future to wait for response
        loop = asyncio.get_event_loop()
        future: asyncio.Future = loop.create_future()
        self._pending_responses[query_msg.id] = future

        try:
            # Wait for response with timeout
            response = await asyncio.wait_for(future, timeout=timeout_seconds)
            return response
        except asyncio.TimeoutError:
            # Clean up on timeout
            self._pending_responses.pop(query_msg.id, None)
            return None

    async def request_task(
        self,
        sender_id: str,
        recipient_id: str,
        task_description: str,
        task_data: dict[str, Any] | None = None,
        timeout_seconds: float = 300.0,
    ) -> InstanceMessage | None:
        """
        Send a task and wait for completion response.

        Args:
            sender_id: Requesting instance
            recipient_id: Worker instance
            task_description: Task description
            task_data: Task data
            timeout_seconds: Maximum wait time (default 5 minutes)

        Returns:
            Response message with task result or None if timeout
        """
        # Send the task
        task_msg = await self.send_task(
            sender_id=sender_id,
            recipient_id=recipient_id,
            task_description=task_description,
            task_data=task_data,
        )

        # Create a future to wait for response
        loop = asyncio.get_event_loop()
        future: asyncio.Future = loop.create_future()
        self._pending_responses[task_msg.id] = future

        try:
            response = await asyncio.wait_for(future, timeout=timeout_seconds)
            return response
        except asyncio.TimeoutError:
            self._pending_responses.pop(task_msg.id, None)
            return None

    # Heartbeat
    async def send_heartbeat(self, sender_id: str) -> list[InstanceMessage]:
        """
        Send heartbeat to all other instances.

        Args:
            sender_id: Instance sending heartbeat

        Returns:
            List of heartbeat messages sent
        """
        sender = self._instances.get(sender_id)
        if not sender:
            raise ValueError(f"Sender instance not found: {sender_id}")

        messages = []
        for instance in self._instances.values():
            if instance.id != sender_id:
                msg = await self.send_message(
                    sender_id=sender_id,
                    recipient_id=instance.id,
                    message_type=InstanceMessageType.HEARTBEAT,
                    content={
                        "state": sender.state.value,
                        "timestamp": datetime.utcnow().isoformat(),
                    },
                )
                messages.append(msg)

        return messages

    # Conversation Tracking
    def get_conversation(
        self,
        message_id: str,
    ) -> list[InstanceMessage]:
        """
        Get all messages in a conversation chain.

        Args:
            message_id: Any message ID in the conversation

        Returns:
            List of messages in chronological order
        """
        # Find the root message
        def find_root(msg_id: str) -> str:
            for msg in self._message_history:
                if msg.id == msg_id:
                    if msg.response_to:
                        return find_root(msg.response_to)
                    return msg_id
            return msg_id

        root_id = find_root(message_id)

        # Collect all messages in the chain
        def collect_chain(root: str) -> list[InstanceMessage]:
            messages = []
            for msg in self._message_history:
                if msg.id == root:
                    messages.append(msg)
                    break

            # Find all responses
            for msg in self._message_history:
                if msg.response_to == root:
                    messages.extend(collect_chain(msg.id))

            return messages

        return sorted(collect_chain(root_id), key=lambda m: m.created_at)

    def get_messages_between(
        self,
        instance_a: str,
        instance_b: str,
    ) -> list[InstanceMessage]:
        """
        Get all messages exchanged between two instances.

        Args:
            instance_a: First instance ID
            instance_b: Second instance ID

        Returns:
            List of messages in chronological order
        """
        messages = []
        for msg in self._message_history:
            if (msg.sender_id == instance_a and msg.recipient_id == instance_b) or \
               (msg.sender_id == instance_b and msg.recipient_id == instance_a):
                messages.append(msg)

        return sorted(messages, key=lambda m: m.created_at)


def create_instance_communicator(
    max_instances: int = 10,
) -> InstanceCommunicator:
    """Factory function for creating instance communicator."""
    return InstanceCommunicator(max_instances=max_instances)
