"""
Message Handler

Handles Claude Code message processing and WebSocket communication.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, AsyncIterator, Callable
from uuid import uuid4


class MessageType(str, Enum):
    """Types of messages in the Claude communication protocol."""

    # Client to Claude
    USER_MESSAGE = "user_message"
    SYSTEM_MESSAGE = "system_message"
    TOOL_RESULT = "tool_result"
    CANCEL = "cancel"

    # Claude to Client
    ASSISTANT_MESSAGE = "assistant_message"
    TOOL_USE = "tool_use"
    THINKING = "thinking"
    ERROR = "error"
    COMPLETE = "complete"

    # Status
    STATUS = "status"
    PROGRESS = "progress"


@dataclass
class Message:
    """Represents a message in the conversation."""

    id: str
    type: MessageType
    content: str | dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)
    role: str = "user"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "type": self.type.value,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
            "role": self.role,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Message":
        """Create from dictionary."""
        return cls(
            id=data.get("id", str(uuid4())),
            type=MessageType(data["type"]),
            content=data["content"],
            timestamp=datetime.fromisoformat(data["timestamp"])
            if "timestamp" in data
            else datetime.now(),
            metadata=data.get("metadata", {}),
            role=data.get("role", "user"),
        )


@dataclass
class Conversation:
    """Represents a conversation with Claude."""

    id: str
    session_id: str
    messages: list[Message] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)

    def add_message(self, message: Message) -> None:
        """Add a message to the conversation."""
        self.messages.append(message)

    @property
    def last_message(self) -> Message | None:
        """Get the last message in the conversation."""
        return self.messages[-1] if self.messages else None

    def get_context(self, max_messages: int = 50) -> list[dict[str, Any]]:
        """
        Get conversation context for Claude.

        Args:
            max_messages: Maximum messages to include

        Returns:
            List of message dicts
        """
        return [
            {"role": m.role, "content": m.content}
            for m in self.messages[-max_messages:]
            if m.type in (MessageType.USER_MESSAGE, MessageType.ASSISTANT_MESSAGE)
        ]


class MessageHandler:
    """
    Handles message processing for Claude Code interactions.

    Features:
    - Message queuing and processing
    - Streaming response handling
    - Tool use confirmation flow
    - Conversation history management
    """

    def __init__(
        self,
        on_message: Callable[[Message], Any] | None = None,
        on_error: Callable[[str], Any] | None = None,
    ):
        """
        Initialize message handler.

        Args:
            on_message: Callback for outgoing messages
            on_error: Callback for errors
        """
        self.on_message = on_message
        self.on_error = on_error

        self._conversations: dict[str, Conversation] = {}
        self._pending_tool_confirmations: dict[str, asyncio.Future] = {}
        self._message_queue: asyncio.Queue = asyncio.Queue()
        self._processing = False

    async def start_processing(self) -> None:
        """Start message queue processing."""
        self._processing = True
        asyncio.create_task(self._process_queue())

    async def stop_processing(self) -> None:
        """Stop message queue processing."""
        self._processing = False

    def create_conversation(
        self,
        session_id: str,
        conversation_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Conversation:
        """
        Create a new conversation.

        Args:
            session_id: Session ID
            conversation_id: Optional conversation ID
            metadata: Optional metadata

        Returns:
            Created conversation
        """
        conversation_id = conversation_id or str(uuid4())[:8]
        conversation = Conversation(
            id=conversation_id,
            session_id=session_id,
            metadata=metadata or {},
        )
        self._conversations[conversation_id] = conversation
        return conversation

    def get_conversation(self, conversation_id: str) -> Conversation | None:
        """Get a conversation by ID."""
        return self._conversations.get(conversation_id)

    async def send_message(
        self,
        conversation_id: str,
        content: str,
        message_type: MessageType = MessageType.USER_MESSAGE,
        metadata: dict[str, Any] | None = None,
    ) -> Message:
        """
        Send a message in a conversation.

        Args:
            conversation_id: Conversation ID
            content: Message content
            message_type: Type of message
            metadata: Optional metadata

        Returns:
            Created message
        """
        conversation = self._conversations.get(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation {conversation_id} not found")

        message = Message(
            id=str(uuid4()),
            type=message_type,
            content=content,
            metadata=metadata or {},
            role="user" if message_type == MessageType.USER_MESSAGE else "system",
        )

        conversation.add_message(message)
        await self._message_queue.put((conversation_id, message))

        return message

    async def receive_response(
        self,
        conversation_id: str,
        response: dict[str, Any],
    ) -> Message:
        """
        Process a response from Claude.

        Args:
            conversation_id: Conversation ID
            response: Response data

        Returns:
            Created message
        """
        conversation = self._conversations.get(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation {conversation_id} not found")

        # Determine message type based on response
        if "tool_use" in response:
            message_type = MessageType.TOOL_USE
        elif "thinking" in response:
            message_type = MessageType.THINKING
        elif "error" in response:
            message_type = MessageType.ERROR
        else:
            message_type = MessageType.ASSISTANT_MESSAGE

        message = Message(
            id=response.get("id", str(uuid4())),
            type=message_type,
            content=response.get("content", response),
            metadata=response.get("metadata", {}),
            role="assistant",
        )

        conversation.add_message(message)

        # Notify callback
        if self.on_message:
            await asyncio.to_thread(self.on_message, message)

        return message

    async def request_tool_confirmation(
        self,
        conversation_id: str,
        tool_use: dict[str, Any],
        timeout: float = 300.0,
    ) -> bool:
        """
        Request user confirmation for tool use.

        Args:
            conversation_id: Conversation ID
            tool_use: Tool use details
            timeout: Timeout in seconds

        Returns:
            True if confirmed, False if denied
        """
        confirmation_id = str(uuid4())[:8]

        # Create a future for the confirmation response
        future: asyncio.Future = asyncio.Future()
        self._pending_tool_confirmations[confirmation_id] = future

        # Send confirmation request
        confirmation_message = Message(
            id=confirmation_id,
            type=MessageType.TOOL_USE,
            content={
                "tool_name": tool_use.get("name"),
                "tool_input": tool_use.get("input"),
                "requires_confirmation": True,
            },
            metadata={"awaiting_confirmation": True},
            role="assistant",
        )

        if self.on_message:
            await asyncio.to_thread(self.on_message, confirmation_message)

        try:
            result = await asyncio.wait_for(future, timeout=timeout)
            return result
        except asyncio.TimeoutError:
            return False
        finally:
            self._pending_tool_confirmations.pop(confirmation_id, None)

    async def confirm_tool_use(
        self,
        confirmation_id: str,
        confirmed: bool,
    ) -> None:
        """
        Confirm or deny a tool use request.

        Args:
            confirmation_id: Confirmation request ID
            confirmed: True to confirm, False to deny
        """
        future = self._pending_tool_confirmations.get(confirmation_id)
        if future and not future.done():
            future.set_result(confirmed)

    async def send_tool_result(
        self,
        conversation_id: str,
        tool_use_id: str,
        result: Any,
        is_error: bool = False,
    ) -> Message:
        """
        Send a tool result to Claude.

        Args:
            conversation_id: Conversation ID
            tool_use_id: Tool use ID
            result: Tool result
            is_error: Whether the result is an error

        Returns:
            Created message
        """
        return await self.send_message(
            conversation_id=conversation_id,
            content={
                "tool_use_id": tool_use_id,
                "result": result,
                "is_error": is_error,
            },
            message_type=MessageType.TOOL_RESULT,
        )

    async def stream_response(
        self,
        conversation_id: str,
    ) -> AsyncIterator[Message]:
        """
        Stream responses for a conversation.

        Args:
            conversation_id: Conversation ID

        Yields:
            Response messages
        """
        conversation = self._conversations.get(conversation_id)
        if not conversation:
            return

        last_index = len(conversation.messages)

        while True:
            await asyncio.sleep(0.1)

            # Check for new messages
            if len(conversation.messages) > last_index:
                for message in conversation.messages[last_index:]:
                    if message.role == "assistant":
                        yield message
                last_index = len(conversation.messages)

            # Check if conversation is complete
            if conversation.last_message and conversation.last_message.type in (
                MessageType.COMPLETE,
                MessageType.ERROR,
            ):
                break

    async def _process_queue(self) -> None:
        """Process the message queue."""
        while self._processing:
            try:
                conversation_id, message = await asyncio.wait_for(
                    self._message_queue.get(),
                    timeout=1.0,
                )

                # Here we would send to the actual Claude executor
                # For now, just track the message
                self._message_queue.task_done()

            except asyncio.TimeoutError:
                continue
            except Exception as e:
                if self.on_error:
                    await asyncio.to_thread(self.on_error, str(e))

    def clear_conversation(self, conversation_id: str) -> bool:
        """
        Clear a conversation.

        Args:
            conversation_id: Conversation ID

        Returns:
            True if cleared
        """
        return self._conversations.pop(conversation_id, None) is not None

    def get_conversation_history(
        self,
        conversation_id: str,
        message_types: list[MessageType] | None = None,
    ) -> list[Message]:
        """
        Get conversation history.

        Args:
            conversation_id: Conversation ID
            message_types: Filter by message types

        Returns:
            List of messages
        """
        conversation = self._conversations.get(conversation_id)
        if not conversation:
            return []

        messages = conversation.messages
        if message_types:
            messages = [m for m in messages if m.type in message_types]

        return messages

    def export_conversation(
        self,
        conversation_id: str,
    ) -> dict[str, Any] | None:
        """
        Export a conversation to a dictionary.

        Args:
            conversation_id: Conversation ID

        Returns:
            Conversation data or None
        """
        conversation = self._conversations.get(conversation_id)
        if not conversation:
            return None

        return {
            "id": conversation.id,
            "session_id": conversation.session_id,
            "messages": [m.to_dict() for m in conversation.messages],
            "created_at": conversation.created_at.isoformat(),
            "metadata": conversation.metadata,
        }
