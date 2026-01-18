"""
Chat Interface Component

Real-time chat interface for Claude Code interactions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable
from uuid import uuid4

from nicegui import ui


@dataclass
class ChatMessage:
    """Represents a chat message."""

    id: str
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_user(self) -> bool:
        """Check if message is from user."""
        return self.role == "user"

    @property
    def is_assistant(self) -> bool:
        """Check if message is from assistant."""
        return self.role == "assistant"


class ChatInterface:
    """
    Interactive chat interface for Claude Code.

    Features:
    - Real-time message display
    - Streaming response support
    - Message history
    - Input handling
    """

    def __init__(
        self,
        on_send: Callable[[str], None] | None = None,
        on_cancel: Callable[[], None] | None = None,
        placeholder: str = "Type your message...",
    ):
        """
        Initialize chat interface.

        Args:
            on_send: Callback when user sends a message
            on_cancel: Callback to cancel current operation
            placeholder: Input placeholder text
        """
        self.on_send = on_send
        self.on_cancel = on_cancel
        self.placeholder = placeholder

        self._messages: list[ChatMessage] = []
        self._scroll_area: ui.scroll_area | None = None
        self._message_container: ui.column | None = None
        self._input: ui.input | None = None
        self._is_processing = False

    def add_message(self, role: str, content: str, **metadata: Any) -> ChatMessage:
        """
        Add a message to the chat.

        Args:
            role: Message role (user, assistant, system)
            content: Message content
            **metadata: Additional metadata

        Returns:
            Created message
        """
        message = ChatMessage(
            id=str(uuid4())[:8],
            role=role,
            content=content,
            metadata=metadata,
        )
        self._messages.append(message)
        self._render_message(message)
        self._scroll_to_bottom()
        return message

    def add_user_message(self, content: str) -> ChatMessage:
        """Add a user message."""
        return self.add_message("user", content)

    def add_assistant_message(self, content: str) -> ChatMessage:
        """Add an assistant message."""
        return self.add_message("assistant", content)

    def add_system_message(self, content: str) -> ChatMessage:
        """Add a system message."""
        return self.add_message("system", content)

    def update_last_message(self, content: str) -> None:
        """Update the content of the last message (for streaming)."""
        if self._messages:
            self._messages[-1].content = content
            self._refresh_messages()

    def clear_messages(self) -> None:
        """Clear all messages."""
        self._messages.clear()
        if self._message_container:
            self._message_container.clear()

    def set_processing(self, is_processing: bool) -> None:
        """Set processing state (disables input during processing)."""
        self._is_processing = is_processing
        if self._input:
            self._input.disable() if is_processing else self._input.enable()

    def _render_message(self, message: ChatMessage) -> None:
        """Render a single message."""
        if not self._message_container:
            return

        with self._message_container:
            alignment = "justify-end" if message.is_user else "justify-start"
            bg_class = (
                "bg-indigo-500 text-white"
                if message.is_user
                else "bg-gray-100 text-gray-800"
            )

            with ui.row().classes(f"w-full {alignment}"):
                ui.label(message.content).classes(
                    f"chat-message {message.role} {bg_class} max-w-[80%] "
                    "p-3 rounded-lg"
                )

    def _refresh_messages(self) -> None:
        """Refresh all messages display."""
        if self._message_container:
            self._message_container.clear()
            for message in self._messages:
                self._render_message(message)

    def _scroll_to_bottom(self) -> None:
        """Scroll to bottom of chat."""
        if self._scroll_area:
            self._scroll_area.scroll_to(percent=1.0)

    def _handle_send(self) -> None:
        """Handle send button click."""
        if not self._input or self._is_processing:
            return

        content = self._input.value
        if content and content.strip():
            self._input.value = ""
            self.add_user_message(content.strip())
            if self.on_send:
                self.on_send(content.strip())

    def _handle_key(self, e: Any) -> None:
        """Handle key press in input."""
        if e.key == "Enter" and not e.modifiers.shift:
            self._handle_send()

    def build(self, height: str = "h-64") -> "ChatInterface":
        """
        Build and render the chat interface.

        Args:
            height: Height class for scroll area

        Returns:
            Self for chaining
        """
        # Messages area
        with ui.scroll_area().classes(f"{height} w-full") as scroll:
            self._scroll_area = scroll
            with ui.column().classes("gap-2 p-2 w-full") as container:
                self._message_container = container
                # Render existing messages
                for message in self._messages:
                    self._render_message(message)

        # Input area
        with ui.row().classes("w-full gap-2 mt-2"):
            self._input = (
                ui.input(placeholder=self.placeholder)
                .classes("flex-grow")
                .on("keydown.enter", self._handle_send)
            )
            ui.button(icon="send", on_click=self._handle_send).props("round")

        return self


def create_chat_interface(
    on_send: Callable[[str], None] | None = None,
    initial_messages: list[tuple[str, str]] | None = None,
    height: str = "h-64",
) -> ChatInterface:
    """
    Create a chat interface component.

    Args:
        on_send: Callback when user sends message
        initial_messages: List of (role, content) tuples
        height: Height class

    Returns:
        ChatInterface instance
    """
    chat = ChatInterface(on_send=on_send)

    # Add initial messages before building
    if initial_messages:
        for role, content in initial_messages:
            chat._messages.append(
                ChatMessage(
                    id=str(uuid4())[:8],
                    role=role,
                    content=content,
                )
            )

    return chat.build(height=height)
