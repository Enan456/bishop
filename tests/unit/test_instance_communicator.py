"""
Tests for Claude Code instance communication.
"""

import asyncio
from datetime import datetime

import pytest

from bishop.claude_executor.instance_communicator import (
    ClaudeInstance,
    InstanceCommunicator,
    InstanceMessage,
    InstanceMessageType,
    InstanceState,
    create_instance_communicator,
)
from bishop.models.workspace import Project


class TestInstanceMessageType:
    """Tests for InstanceMessageType enum."""

    def test_message_type_values(self):
        """Test all message type values exist."""
        assert InstanceMessageType.TASK.value == "task"
        assert InstanceMessageType.QUERY.value == "query"
        assert InstanceMessageType.RESPONSE.value == "response"
        assert InstanceMessageType.BROADCAST.value == "broadcast"
        assert InstanceMessageType.STATUS.value == "status"
        assert InstanceMessageType.SYNC.value == "sync"
        assert InstanceMessageType.TERMINATE.value == "terminate"


class TestInstanceState:
    """Tests for InstanceState enum."""

    def test_state_values(self):
        """Test all state values exist."""
        assert InstanceState.IDLE.value == "idle"
        assert InstanceState.BUSY.value == "busy"
        assert InstanceState.WAITING.value == "waiting"
        assert InstanceState.ERROR.value == "error"
        assert InstanceState.TERMINATED.value == "terminated"


class TestInstanceMessage:
    """Tests for InstanceMessage dataclass."""

    def test_message_creation(self):
        """Test basic message creation."""
        msg = InstanceMessage(
            id="msg-1",
            message_type=InstanceMessageType.TASK,
            sender_id="sender-1",
            recipient_id="recipient-1",
            content={"task": "do something"},
        )

        assert msg.id == "msg-1"
        assert msg.message_type == InstanceMessageType.TASK
        assert msg.sender_id == "sender-1"
        assert msg.recipient_id == "recipient-1"
        assert msg.content == {"task": "do something"}
        assert msg.processed is False
        assert msg.response_to is None

    def test_message_to_dict(self):
        """Test message serialization."""
        msg = InstanceMessage(
            id="msg-1",
            message_type=InstanceMessageType.QUERY,
            sender_id="sender-1",
            recipient_id="recipient-1",
            content={"query": "status"},
        )

        result = msg.to_dict()

        assert result["id"] == "msg-1"
        assert result["type"] == "query"
        assert result["sender"] == "sender-1"
        assert result["recipient"] == "recipient-1"

    def test_broadcast_message_no_recipient(self):
        """Test broadcast message without recipient."""
        msg = InstanceMessage(
            id="msg-1",
            message_type=InstanceMessageType.BROADCAST,
            sender_id="sender-1",
            recipient_id=None,
            content={"message": "hello all"},
        )

        assert msg.recipient_id is None


class TestClaudeInstance:
    """Tests for ClaudeInstance dataclass."""

    def test_instance_creation(self):
        """Test basic instance creation."""
        instance = ClaudeInstance(
            id="inst-1",
            name="Test Instance",
            project=None,
            session=None,
        )

        assert instance.id == "inst-1"
        assert instance.name == "Test Instance"
        assert instance.state == InstanceState.IDLE
        assert instance.is_available is True

    def test_instance_availability(self):
        """Test instance availability based on state."""
        instance = ClaudeInstance(
            id="inst-1",
            name="Test",
            project=None,
            session=None,
        )

        # IDLE is available
        instance.state = InstanceState.IDLE
        assert instance.is_available is True

        # WAITING is available
        instance.state = InstanceState.WAITING
        assert instance.is_available is True

        # BUSY is not available
        instance.state = InstanceState.BUSY
        assert instance.is_available is False

        # ERROR is not available
        instance.state = InstanceState.ERROR
        assert instance.is_available is False

        # TERMINATED is not available
        instance.state = InstanceState.TERMINATED
        assert instance.is_available is False

    def test_instance_to_dict(self):
        """Test instance serialization."""
        instance = ClaudeInstance(
            id="inst-1",
            name="Test Instance",
            project=None,
            session=None,
        )

        result = instance.to_dict()

        assert result["id"] == "inst-1"
        assert result["name"] == "Test Instance"
        assert result["state"] == "idle"
        assert result["project"] is None


class TestInstanceCommunicator:
    """Tests for InstanceCommunicator."""

    @pytest.mark.asyncio
    async def test_create_instance(self):
        """Test creating a new instance."""
        comm = InstanceCommunicator(max_instances=5)

        instance = await comm.create_instance(name="Test Instance")

        assert instance.name == "Test Instance"
        assert instance.state == InstanceState.IDLE
        assert len(comm.list_instances()) == 1

    @pytest.mark.asyncio
    async def test_max_instances_limit(self):
        """Test max instances limit."""
        comm = InstanceCommunicator(max_instances=2)

        await comm.create_instance(name="Instance 1")
        await comm.create_instance(name="Instance 2")

        with pytest.raises(ValueError, match="Maximum instances"):
            await comm.create_instance(name="Instance 3")

    @pytest.mark.asyncio
    async def test_terminate_instance(self):
        """Test terminating an instance."""
        comm = InstanceCommunicator()

        instance = await comm.create_instance(name="Test")
        result = await comm.terminate_instance(instance.id)

        assert result is True
        assert len(comm.list_instances()) == 0

    @pytest.mark.asyncio
    async def test_terminate_nonexistent_instance(self):
        """Test terminating non-existent instance."""
        comm = InstanceCommunicator()

        result = await comm.terminate_instance("nonexistent")

        assert result is False

    def test_get_instance_by_id(self):
        """Test getting instance by ID."""
        comm = InstanceCommunicator()
        instance = ClaudeInstance(
            id="test-id",
            name="Test",
            project=None,
            session=None,
        )
        comm._instances["test-id"] = instance

        result = comm.get_instance("test-id")

        assert result == instance

    def test_get_instance_by_name(self):
        """Test getting instance by name."""
        comm = InstanceCommunicator()
        instance = ClaudeInstance(
            id="test-id",
            name="My Instance",
            project=None,
            session=None,
        )
        comm._instances["test-id"] = instance

        result = comm.get_instance_by_name("my instance")

        assert result == instance

    def test_list_instances_by_state(self):
        """Test listing instances filtered by state."""
        comm = InstanceCommunicator()
        inst1 = ClaudeInstance(id="1", name="Idle", project=None, session=None)
        inst1.state = InstanceState.IDLE

        inst2 = ClaudeInstance(id="2", name="Busy", project=None, session=None)
        inst2.state = InstanceState.BUSY

        comm._instances["1"] = inst1
        comm._instances["2"] = inst2

        idle_instances = comm.list_instances(state=InstanceState.IDLE)
        busy_instances = comm.list_instances(state=InstanceState.BUSY)

        assert len(idle_instances) == 1
        assert idle_instances[0].name == "Idle"
        assert len(busy_instances) == 1
        assert busy_instances[0].name == "Busy"

    def test_get_available_instances(self):
        """Test getting available instances."""
        comm = InstanceCommunicator()
        inst1 = ClaudeInstance(id="1", name="Available", project=None, session=None)
        inst1.state = InstanceState.IDLE

        inst2 = ClaudeInstance(id="2", name="Busy", project=None, session=None)
        inst2.state = InstanceState.BUSY

        comm._instances["1"] = inst1
        comm._instances["2"] = inst2

        available = comm.get_available_instances()

        assert len(available) == 1
        assert available[0].name == "Available"

    @pytest.mark.asyncio
    async def test_send_message(self):
        """Test sending a message between instances."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient = await comm.create_instance(name="Recipient")

        msg = await comm.send_message(
            sender_id=sender.id,
            recipient_id=recipient.id,
            message_type=InstanceMessageType.TASK,
            content={"task": "do something"},
        )

        assert msg.sender_id == sender.id
        assert msg.recipient_id == recipient.id
        assert len(recipient.message_queue) == 1

    @pytest.mark.asyncio
    async def test_send_message_invalid_sender(self):
        """Test sending message with invalid sender."""
        comm = InstanceCommunicator()

        with pytest.raises(ValueError, match="Sender instance not found"):
            await comm.send_message(
                sender_id="nonexistent",
                recipient_id="anyone",
                message_type=InstanceMessageType.TASK,
                content={},
            )

    @pytest.mark.asyncio
    async def test_send_task(self):
        """Test sending a task message."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient = await comm.create_instance(name="Recipient")

        msg = await comm.send_task(
            sender_id=sender.id,
            recipient_id=recipient.id,
            task_description="Implement feature X",
            task_data={"priority": "high"},
        )

        assert msg.message_type == InstanceMessageType.TASK
        assert msg.content["description"] == "Implement feature X"
        assert msg.content["data"]["priority"] == "high"

    @pytest.mark.asyncio
    async def test_broadcast(self):
        """Test broadcasting a message to all instances."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient1 = await comm.create_instance(name="Recipient 1")
        recipient2 = await comm.create_instance(name="Recipient 2")

        # Clear discovery messages from queue
        sender.message_queue.clear()
        recipient1.message_queue.clear()
        recipient2.message_queue.clear()

        msg = await comm.broadcast(
            sender_id=sender.id,
            message_content="Hello everyone!",
            data={"type": "greeting"},
        )

        assert msg.message_type == InstanceMessageType.BROADCAST
        assert msg.recipient_id is None
        # Sender doesn't receive their own broadcast
        assert len(sender.message_queue) == 0
        assert len(recipient1.message_queue) == 1
        assert len(recipient2.message_queue) == 1

    @pytest.mark.asyncio
    async def test_query_instance(self):
        """Test sending a query to another instance."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient = await comm.create_instance(name="Recipient")

        msg = await comm.query_instance(
            sender_id=sender.id,
            recipient_id=recipient.id,
            query="status",
            params={"verbose": True},
        )

        assert msg.message_type == InstanceMessageType.QUERY
        assert msg.content["query"] == "status"
        assert msg.content["params"]["verbose"] is True

    @pytest.mark.asyncio
    async def test_process_pending_messages(self):
        """Test processing pending messages."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient = await comm.create_instance(name="Recipient")

        await comm.send_message(
            sender_id=sender.id,
            recipient_id=recipient.id,
            message_type=InstanceMessageType.TASK,
            content={"task": "task 1"},
        )
        await comm.send_message(
            sender_id=sender.id,
            recipient_id=recipient.id,
            message_type=InstanceMessageType.TASK,
            content={"task": "task 2"},
        )

        results = []

        async def handler(msg: InstanceMessage):
            results.append(msg.content["task"])
            return msg.content["task"]

        processed = await comm.process_pending_messages(recipient.id, handler)

        assert len(processed) == 2
        assert results == ["task 1", "task 2"]
        assert len(recipient.message_queue) == 0

    def test_get_pending_messages(self):
        """Test getting pending messages."""
        comm = InstanceCommunicator()
        instance = ClaudeInstance(id="1", name="Test", project=None, session=None)

        msg = InstanceMessage(
            id="msg-1",
            message_type=InstanceMessageType.TASK,
            sender_id="sender",
            recipient_id="1",
            content={},
        )
        instance.message_queue.append(msg)
        comm._instances["1"] = instance

        pending = comm.get_pending_messages("1")

        assert len(pending) == 1
        assert pending[0].id == "msg-1"

    @pytest.mark.asyncio
    async def test_delegate_task_to_available(self):
        """Test delegating task to available instance."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        sender.state = InstanceState.BUSY  # Make sender unavailable
        worker = await comm.create_instance(name="Worker")

        result = await comm.delegate_task_to_available(
            sender_id=sender.id,
            task_description="Do this work",
        )

        assert result is not None
        instance, msg = result
        assert instance.id == worker.id
        assert instance.state == InstanceState.BUSY
        assert msg.content["description"] == "Do this work"

    @pytest.mark.asyncio
    async def test_delegate_task_no_available(self):
        """Test delegating when no instances available."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        sender.state = InstanceState.BUSY

        result = await comm.delegate_task_to_available(
            sender_id=sender.id,
            task_description="Do this work",
        )

        assert result is None

    def test_get_status(self):
        """Test getting communicator status."""
        comm = InstanceCommunicator()
        inst1 = ClaudeInstance(id="1", name="Active", project=None, session=None)
        inst1.state = InstanceState.IDLE

        inst2 = ClaudeInstance(id="2", name="Busy", project=None, session=None)
        inst2.state = InstanceState.BUSY

        comm._instances["1"] = inst1
        comm._instances["2"] = inst2

        status = comm.get_status()

        assert status["total_instances"] == 2
        assert status["active_instances"] == 2
        assert status["available_instances"] == 1
        assert len(status["instances"]) == 2

    @pytest.mark.asyncio
    async def test_callback_registration(self):
        """Test registering and triggering callbacks."""
        comm = InstanceCommunicator()
        callback_data = []

        def on_created(instance):
            callback_data.append(("created", instance.name))

        comm.on("instance_created", on_created)

        await comm.create_instance(name="Test")

        assert ("created", "Test") in callback_data


class TestAutoDiscovery:
    """Tests for auto-discovery feature."""

    @pytest.mark.asyncio
    async def test_auto_discovery_on_create(self):
        """Test that new instances are announced to existing ones."""
        comm = InstanceCommunicator()

        # Create first instance
        inst1 = await comm.create_instance(name="Instance 1")
        assert len(inst1.message_queue) == 0  # No messages yet

        # Create second instance - should trigger discovery
        inst2 = await comm.create_instance(name="Instance 2")

        # inst1 should have received a discovery message
        assert len(inst1.message_queue) == 1
        msg = inst1.message_queue[0]
        assert msg.message_type == InstanceMessageType.DISCOVERY
        assert msg.content["name"] == "Instance 2"

    @pytest.mark.asyncio
    async def test_manual_discovery(self):
        """Test manual instance discovery."""
        comm = InstanceCommunicator()
        comm._discovery_enabled = False  # Disable auto-discovery

        inst1 = await comm.create_instance(name="Instance 1")
        inst2 = await comm.create_instance(name="Instance 2")
        inst3 = await comm.create_instance(name="Instance 3")

        # Manually discover from inst1
        discovered = await comm.discover_instances(inst1.id)

        assert len(discovered) == 2
        assert len(inst1.message_queue) == 2  # Two discovery messages


class TestResponseHandling:
    """Tests for response handling."""

    @pytest.mark.asyncio
    async def test_respond_to_message(self):
        """Test responding to a message."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient = await comm.create_instance(name="Recipient")

        # Clear discovery messages
        recipient.message_queue.clear()
        sender.message_queue.clear()

        # Send a query
        query = await comm.query_instance(
            sender_id=sender.id,
            recipient_id=recipient.id,
            query="What is your status?",
        )

        # Respond to the query
        response = await comm.respond(
            sender_id=recipient.id,
            original_message=query,
            response_content={"status": "healthy", "load": 0.5},
        )

        assert response.message_type == InstanceMessageType.RESPONSE
        assert response.response_to == query.id
        assert response.content["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_acknowledge_message(self):
        """Test acknowledging a message."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient = await comm.create_instance(name="Recipient")

        recipient.message_queue.clear()
        sender.message_queue.clear()

        # Send a task
        task = await comm.send_task(
            sender_id=sender.id,
            recipient_id=recipient.id,
            task_description="Do something",
        )

        # Acknowledge
        ack = await comm.acknowledge(
            sender_id=recipient.id,
            original_message=task,
        )

        assert ack.message_type == InstanceMessageType.ACK
        assert ack.content["ack"] is True
        assert ack.response_to == task.id


class TestRequestResponse:
    """Tests for request-response pattern."""

    @pytest.mark.asyncio
    async def test_request_timeout(self):
        """Test request times out when no response."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient = await comm.create_instance(name="Recipient")

        # Request with short timeout (no one will respond)
        result = await comm.request(
            sender_id=sender.id,
            recipient_id=recipient.id,
            query="ping",
            timeout_seconds=0.1,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_request_with_response(self):
        """Test request-response pattern with actual response."""
        comm = InstanceCommunicator()

        sender = await comm.create_instance(name="Sender")
        recipient = await comm.create_instance(name="Recipient")

        recipient.message_queue.clear()
        sender.message_queue.clear()

        async def respond_to_queries():
            # Wait a bit then respond
            await asyncio.sleep(0.05)
            pending = comm.get_pending_messages(recipient.id)
            for msg in pending:
                if msg.message_type == InstanceMessageType.QUERY:
                    await comm.respond(
                        sender_id=recipient.id,
                        original_message=msg,
                        response_content={"answer": "pong"},
                    )

        # Start responder in background
        responder_task = asyncio.create_task(respond_to_queries())

        # Send request
        result = await comm.request(
            sender_id=sender.id,
            recipient_id=recipient.id,
            query="ping",
            timeout_seconds=1.0,
        )

        await responder_task

        assert result is not None
        assert result.content["answer"] == "pong"


class TestConversationTracking:
    """Tests for conversation tracking."""

    @pytest.mark.asyncio
    async def test_get_messages_between(self):
        """Test getting messages between two instances."""
        comm = InstanceCommunicator()
        comm._discovery_enabled = False  # Disable auto-discovery for this test

        inst1 = await comm.create_instance(name="Instance 1")
        inst2 = await comm.create_instance(name="Instance 2")
        inst3 = await comm.create_instance(name="Instance 3")

        # Send messages between inst1 and inst2
        await comm.send_task(inst1.id, inst2.id, "Task 1")
        await comm.send_task(inst2.id, inst1.id, "Task 2")
        await comm.send_task(inst1.id, inst3.id, "Task 3")  # Different pair

        messages = comm.get_messages_between(inst1.id, inst2.id)

        assert len(messages) == 2

    @pytest.mark.asyncio
    async def test_get_conversation_chain(self):
        """Test getting conversation chain."""
        comm = InstanceCommunicator()

        inst1 = await comm.create_instance(name="Instance 1")
        inst2 = await comm.create_instance(name="Instance 2")

        inst1.message_queue.clear()
        inst2.message_queue.clear()

        # Start a conversation
        query = await comm.query_instance(inst1.id, inst2.id, "Question 1")
        response = await comm.respond(inst2.id, query, {"answer": "Answer 1"})

        conversation = comm.get_conversation(response.id)

        assert len(conversation) == 2
        assert conversation[0].id == query.id
        assert conversation[1].id == response.id


class TestHeartbeat:
    """Tests for heartbeat functionality."""

    @pytest.mark.asyncio
    async def test_send_heartbeat(self):
        """Test sending heartbeat to all instances."""
        comm = InstanceCommunicator()

        inst1 = await comm.create_instance(name="Instance 1")
        inst2 = await comm.create_instance(name="Instance 2")
        inst3 = await comm.create_instance(name="Instance 3")

        # Clear discovery messages
        inst1.message_queue.clear()
        inst2.message_queue.clear()
        inst3.message_queue.clear()

        # Send heartbeat from inst1
        heartbeats = await comm.send_heartbeat(inst1.id)

        assert len(heartbeats) == 2
        assert all(h.message_type == InstanceMessageType.HEARTBEAT for h in heartbeats)
        assert len(inst2.message_queue) == 1
        assert len(inst3.message_queue) == 1


class TestFactoryFunction:
    """Tests for factory function."""

    def test_create_instance_communicator(self):
        """Test factory function."""
        comm = create_instance_communicator(max_instances=3)

        assert isinstance(comm, InstanceCommunicator)
        assert comm._max_instances == 3
