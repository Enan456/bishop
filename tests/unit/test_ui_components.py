"""
Tests for Bishop UI components.

Tests component logic without requiring NiceGUI server.
"""

import pytest
from datetime import datetime, timedelta
from uuid import uuid4

from bishop.models.work_item import WorkItem, WorkItemType, WorkItemStatus
from bishop.ui.components.work_item_tree import TreeNode, WorkItemTree
from bishop.ui.components.chat_interface import ChatMessage, ChatInterface
from bishop.ui.components.commit_viewer import CommitDisplay, CommitGroup, GroupedCommitViewer
from bishop.ui.components.workflow_card import WorkflowRun, WorkflowStatus, WorkflowCard


class TestTreeNode:
    """Tests for TreeNode dataclass."""

    def test_create_tree_node(self):
        """Test creating a tree node."""
        node = TreeNode(
            id="node-1",
            label="Epic: Test",
            icon="folder",
            item_type=WorkItemType.EPIC,
        )

        assert node.id == "node-1"
        assert node.label == "Epic: Test"
        assert node.icon == "folder"
        assert node.item_type == WorkItemType.EPIC
        assert node.children == []

    def test_tree_node_with_children(self):
        """Test tree node with children."""
        child = TreeNode(
            id="child-1",
            label="Story: Child",
            icon="description",
            item_type=WorkItemType.STORY,
        )
        parent = TreeNode(
            id="parent-1",
            label="Epic: Parent",
            icon="folder",
            item_type=WorkItemType.EPIC,
            children=[child],
        )

        assert len(parent.children) == 1
        assert parent.children[0].id == "child-1"

    def test_to_dict(self):
        """Test converting tree node to dictionary."""
        node = TreeNode(
            id="node-1",
            label="Test Node",
            icon="folder",
            item_type=WorkItemType.EPIC,
        )

        data = node.to_dict()

        assert data["id"] == "node-1"
        assert data["label"] == "Test Node"
        assert data["icon"] == "folder"
        assert "children" not in data

    def test_to_dict_with_children(self):
        """Test converting tree node with children to dictionary."""
        child = TreeNode(
            id="child-1",
            label="Child",
            icon="description",
            item_type=WorkItemType.STORY,
        )
        parent = TreeNode(
            id="parent-1",
            label="Parent",
            icon="folder",
            item_type=WorkItemType.EPIC,
            children=[child],
        )

        data = parent.to_dict()

        assert "children" in data
        assert len(data["children"]) == 1
        assert data["children"][0]["id"] == "child-1"


class TestWorkItemTree:
    """Tests for WorkItemTree component."""

    def test_init(self):
        """Test tree initialization."""
        tree = WorkItemTree()

        assert tree._nodes == []
        assert tree._selected == set()

    def test_init_with_callback(self):
        """Test tree with selection callback."""
        selected_items = []

        def on_select(items):
            selected_items.extend(items)

        tree = WorkItemTree(on_select=on_select)
        assert tree.on_select is not None

    def test_build_tree_empty(self):
        """Test building tree with no items."""
        tree = WorkItemTree()
        nodes = tree._build_tree([])
        assert nodes == []

    def test_build_tree_flat(self):
        """Test building tree with flat items (no hierarchy)."""
        items = [
            WorkItem(
                id="epic-1",
                title="Epic 1",
                item_type=WorkItemType.EPIC,
                status=WorkItemStatus.TODO,
            ),
            WorkItem(
                id="epic-2",
                title="Epic 2",
                item_type=WorkItemType.EPIC,
                status=WorkItemStatus.TODO,
            ),
        ]

        tree = WorkItemTree()
        nodes = tree._build_tree(items)

        assert len(nodes) == 2
        assert nodes[0].id == "epic-1"
        assert nodes[1].id == "epic-2"

    def test_build_tree_hierarchical(self):
        """Test building tree with parent-child relationships."""
        items = [
            WorkItem(
                id="epic-1",
                title="Epic 1",
                item_type=WorkItemType.EPIC,
                status=WorkItemStatus.TODO,
            ),
            WorkItem(
                id="story-1",
                title="Story 1",
                item_type=WorkItemType.STORY,
                status=WorkItemStatus.TODO,
                parent_id="epic-1",
            ),
        ]

        tree = WorkItemTree()
        nodes = tree._build_tree(items)

        assert len(nodes) == 1  # Only root
        assert nodes[0].id == "epic-1"
        assert len(nodes[0].children) == 1
        assert nodes[0].children[0].id == "story-1"

    def test_get_selected_empty(self):
        """Test getting selected items when none selected."""
        tree = WorkItemTree()
        assert tree.get_selected() == []

    def test_clear_selection(self):
        """Test clearing selection."""
        tree = WorkItemTree()
        tree._selected = {"item-1", "item-2"}

        tree.clear_selection()

        assert tree._selected == set()


class TestChatMessage:
    """Tests for ChatMessage dataclass."""

    def test_create_message(self):
        """Test creating a chat message."""
        message = ChatMessage(
            id="msg-1",
            role="user",
            content="Hello",
        )

        assert message.id == "msg-1"
        assert message.role == "user"
        assert message.content == "Hello"
        assert message.is_user is True
        assert message.is_assistant is False

    def test_assistant_message(self):
        """Test assistant message."""
        message = ChatMessage(
            id="msg-2",
            role="assistant",
            content="Hi there!",
        )

        assert message.is_user is False
        assert message.is_assistant is True

    def test_message_with_metadata(self):
        """Test message with metadata."""
        message = ChatMessage(
            id="msg-3",
            role="user",
            content="Test",
            metadata={"tool": "read"},
        )

        assert message.metadata["tool"] == "read"


class TestChatInterface:
    """Tests for ChatInterface component."""

    def test_init(self):
        """Test chat interface initialization."""
        chat = ChatInterface()

        assert chat._messages == []
        assert chat._is_processing is False

    def test_init_with_callback(self):
        """Test chat with send callback."""
        sent_messages = []

        def on_send(content):
            sent_messages.append(content)

        chat = ChatInterface(on_send=on_send)
        assert chat.on_send is not None

    def test_add_message(self):
        """Test adding a message."""
        chat = ChatInterface()

        message = chat.add_message("user", "Hello")

        assert len(chat._messages) == 1
        assert message.role == "user"
        assert message.content == "Hello"

    def test_add_user_message(self):
        """Test adding user message helper."""
        chat = ChatInterface()

        message = chat.add_user_message("Test")

        assert message.role == "user"

    def test_add_assistant_message(self):
        """Test adding assistant message helper."""
        chat = ChatInterface()

        message = chat.add_assistant_message("Response")

        assert message.role == "assistant"

    def test_clear_messages(self):
        """Test clearing messages."""
        chat = ChatInterface()
        chat.add_message("user", "Hello")
        chat.add_message("assistant", "Hi")

        chat.clear_messages()

        assert chat._messages == []

    def test_set_processing(self):
        """Test setting processing state."""
        chat = ChatInterface()

        chat.set_processing(True)
        assert chat._is_processing is True

        chat.set_processing(False)
        assert chat._is_processing is False

    def test_update_last_message(self):
        """Test updating last message (streaming)."""
        chat = ChatInterface()
        chat.add_message("assistant", "Initial")

        chat.update_last_message("Updated content")

        assert chat._messages[-1].content == "Updated content"


class TestCommitDisplay:
    """Tests for CommitDisplay dataclass."""

    def test_create_commit_display(self):
        """Test creating a commit display."""
        commit = CommitDisplay(
            sha="abc123def456",
            message="feat: Add new feature",
            author="Test User",
            timestamp=datetime.now(),
            files_changed=5,
        )

        assert commit.sha == "abc123def456"
        assert commit.short_sha == "abc123d"
        assert commit.first_line == "feat: Add new feature"

    def test_time_ago_days(self):
        """Test time ago with days."""
        commit = CommitDisplay(
            sha="abc123",
            message="Test",
            author="Test",
            timestamp=datetime.now() - timedelta(days=3),
        )

        assert "3d ago" in commit.time_ago

    def test_time_ago_hours(self):
        """Test time ago with hours."""
        commit = CommitDisplay(
            sha="abc123",
            message="Test",
            author="Test",
            timestamp=datetime.now() - timedelta(hours=5),
        )

        assert "5h ago" in commit.time_ago

    def test_time_ago_minutes(self):
        """Test time ago with minutes."""
        commit = CommitDisplay(
            sha="abc123",
            message="Test",
            author="Test",
            timestamp=datetime.now() - timedelta(minutes=30),
        )

        assert "30m ago" in commit.time_ago

    def test_first_line_long_message(self):
        """Test first line truncation."""
        long_message = "This is a very long commit message that should be truncated to 60 characters for display purposes"
        commit = CommitDisplay(
            sha="abc123",
            message=long_message,
            author="Test",
            timestamp=datetime.now(),
        )

        assert len(commit.first_line) <= 60


class TestCommitGroup:
    """Tests for CommitGroup dataclass."""

    def test_create_commit_group(self):
        """Test creating a commit group."""
        commits = [
            CommitDisplay(sha="abc123", message="Commit 1", author="Test", timestamp=datetime.now()),
            CommitDisplay(sha="def456", message="Commit 2", author="Test", timestamp=datetime.now()),
        ]

        group = CommitGroup(
            group_id=1,
            commits=commits,
            summary="Group summary",
        )

        assert group.group_id == 1
        assert len(group.commits) == 2
        assert group.summary == "Group summary"

    def test_commit_range_single(self):
        """Test commit range with single commit."""
        commits = [
            CommitDisplay(sha="abc123", message="Test", author="Test", timestamp=datetime.now()),
        ]

        group = CommitGroup(group_id=1, commits=commits)

        assert group.commit_range == "abc123"

    def test_commit_range_multiple(self):
        """Test commit range with multiple commits."""
        commits = [
            CommitDisplay(sha="abc123", message="Test 1", author="Test", timestamp=datetime.now()),
            CommitDisplay(sha="def456", message="Test 2", author="Test", timestamp=datetime.now()),
        ]

        group = CommitGroup(group_id=1, commits=commits)

        assert "abc123" in group.commit_range
        assert "def456" in group.commit_range


class TestGroupedCommitViewer:
    """Tests for GroupedCommitViewer component."""

    def test_get_interval_many(self):
        """Test interval for many commits (>=15)."""
        assert GroupedCommitViewer._get_interval(15) == 5
        assert GroupedCommitViewer._get_interval(20) == 5

    def test_get_interval_moderate(self):
        """Test interval for moderate commits (6-14)."""
        assert GroupedCommitViewer._get_interval(6) == 3
        assert GroupedCommitViewer._get_interval(14) == 3

    def test_get_interval_few(self):
        """Test interval for few commits (<6)."""
        assert GroupedCommitViewer._get_interval(1) == 1
        assert GroupedCommitViewer._get_interval(5) == 1


class TestWorkflowRun:
    """Tests for WorkflowRun dataclass."""

    def test_create_workflow_run(self):
        """Test creating a workflow run."""
        run = WorkflowRun(
            id="run-1",
            name="CI Pipeline",
            status=WorkflowStatus.COMPLETED,
            conclusion="success",
            started_at=datetime.now(),
        )

        assert run.id == "run-1"
        assert run.name == "CI Pipeline"
        assert run.is_success is True
        assert run.is_running is False

    def test_display_status_completed(self):
        """Test display status for completed run."""
        run = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.COMPLETED,
            conclusion="success",
        )

        assert run.display_status == "success"

    def test_display_status_in_progress(self):
        """Test display status for running workflow."""
        run = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.IN_PROGRESS,
        )

        assert run.display_status == "In Progress"
        assert run.is_running is True

    def test_is_running(self):
        """Test is_running property."""
        queued = WorkflowRun(id="1", name="Test", status=WorkflowStatus.QUEUED)
        in_progress = WorkflowRun(id="2", name="Test", status=WorkflowStatus.IN_PROGRESS)
        completed = WorkflowRun(id="3", name="Test", status=WorkflowStatus.COMPLETED)

        assert queued.is_running is True
        assert in_progress.is_running is True
        assert completed.is_running is False

    def test_last_run_ago_never(self):
        """Test last run ago when never run."""
        run = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.IDLE,
        )

        assert run.last_run_ago == "Never"

    def test_last_run_ago_days(self):
        """Test last run ago with days."""
        run = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.COMPLETED,
            started_at=datetime.now() - timedelta(days=2),
        )

        assert "2d ago" in run.last_run_ago


class TestWorkflowCard:
    """Tests for WorkflowCard component."""

    def test_init(self):
        """Test workflow card initialization."""
        workflow = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.IDLE,
        )
        card = WorkflowCard(workflow)

        assert card.workflow == workflow

    def test_get_status_color_success(self):
        """Test status color for success."""
        workflow = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.COMPLETED,
            conclusion="success",
        )
        card = WorkflowCard(workflow)

        assert card._get_status_color() == "positive"

    def test_get_status_color_failed(self):
        """Test status color for failed."""
        workflow = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.FAILED,
        )
        card = WorkflowCard(workflow)

        assert card._get_status_color() == "negative"

    def test_get_status_icon_success(self):
        """Test status icon for success."""
        workflow = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.COMPLETED,
            conclusion="success",
        )
        card = WorkflowCard(workflow)

        assert card._get_status_icon() == "check_circle"

    def test_get_status_icon_failure(self):
        """Test status icon for failure."""
        workflow = WorkflowRun(
            id="run-1",
            name="Test",
            status=WorkflowStatus.COMPLETED,
            conclusion="failure",
        )
        card = WorkflowCard(workflow)

        assert card._get_status_icon() == "error"
