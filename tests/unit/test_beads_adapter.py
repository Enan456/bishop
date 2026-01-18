"""
Tests for Beads adapter.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path

from bishop.adapters.beads.adapter import BeadsAdapter
from bishop.adapters.beads.cli_wrapper import BeadsCLI, BeadsCLIError
from bishop.adapters.registry import AdapterRegistry
from bishop.models.work_item import (
    WorkItem,
    WorkItemCreate,
    WorkItemPriority,
    WorkItemStatus,
    WorkItemType,
    WorkItemUpdate,
)


class TestBeadsCLI:
    """Tests for BeadsCLI wrapper."""

    def test_init_with_working_dir(self, temp_workspace):
        """Test CLI initialization with working directory."""
        cli = BeadsCLI(working_dir=temp_workspace)
        assert cli.working_dir == temp_workspace

    def test_init_default_working_dir(self):
        """Test CLI initialization with default working directory."""
        cli = BeadsCLI()
        assert cli.working_dir == Path.cwd()

    @pytest.mark.asyncio
    async def test_is_initialized_true(self, mock_beads_dir):
        """Test is_initialized returns True when .beads exists."""
        cli = BeadsCLI(working_dir=mock_beads_dir.parent)
        result = await cli.is_initialized()
        assert result is True

    @pytest.mark.asyncio
    async def test_is_initialized_false(self, temp_workspace):
        """Test is_initialized returns False when .beads doesn't exist."""
        cli = BeadsCLI(working_dir=temp_workspace)
        result = await cli.is_initialized()
        assert result is False


class TestBeadsAdapter:
    """Tests for BeadsAdapter."""

    def test_adapter_registered(self):
        """Test that BeadsAdapter is registered in the registry."""
        # Re-register if needed (tests may clear the registry)
        if not AdapterRegistry.is_registered("beads"):
            AdapterRegistry.register("beads")(BeadsAdapter)
        assert AdapterRegistry.is_registered("beads")

    def test_source_name(self, temp_workspace):
        """Test source_name property."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        assert adapter.source_name == "beads"

    def test_init_with_working_dir(self, temp_workspace):
        """Test adapter initialization with working directory."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        assert adapter.working_dir == temp_workspace

    @pytest.mark.asyncio
    async def test_to_canonical(self, temp_workspace, sample_work_item_data):
        """Test conversion from Beads format to canonical WorkItem."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        work_item = await adapter._to_canonical(sample_work_item_data)

        assert isinstance(work_item, WorkItem)
        assert work_item.id == "bd-a1b2"
        assert work_item.title == "Implement user authentication"
        assert work_item.item_type == WorkItemType.EPIC

    @pytest.mark.asyncio
    async def test_from_canonical_work_item(self, temp_workspace):
        """Test conversion from WorkItem to Beads format."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        work_item = WorkItem(
            id="bd-test",
            title="Test Item",
            description="Test description",
            item_type=WorkItemType.TASK,
            status=WorkItemStatus.IN_PROGRESS,
            priority=WorkItemPriority.HIGH,
        )

        beads_dict = await adapter._from_canonical(work_item)

        assert beads_dict["id"] == "bd-test"
        assert beads_dict["title"] == "Test Item"
        assert beads_dict["type"] == "task"
        assert beads_dict["status"] == "in-progress"
        assert beads_dict["priority"] == 1

    @pytest.mark.asyncio
    async def test_from_canonical_work_item_create(self, temp_workspace):
        """Test conversion from WorkItemCreate to Beads format."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        create = WorkItemCreate(
            title="New Task",
            description="Task description",
            item_type=WorkItemType.STORY,
            priority=WorkItemPriority.MEDIUM,
            labels=["frontend"],
        )

        beads_dict = await adapter._from_canonical(create)

        assert beads_dict["title"] == "New Task"
        assert beads_dict["type"] == "task"  # Stories are stored as tasks
        assert beads_dict["priority"] == 2

    @pytest.mark.asyncio
    async def test_test_connection_success(self, temp_workspace, mock_beads_dir):
        """Test successful connection test."""
        adapter = BeadsAdapter(working_dir=mock_beads_dir.parent)

        mock_cli = AsyncMock()
        mock_cli.version = AsyncMock(return_value="1.0.0")
        mock_cli.is_initialized = AsyncMock(return_value=True)
        adapter._cli = mock_cli

        result = await adapter.test_connection()
        assert result is True

    @pytest.mark.asyncio
    async def test_test_connection_failure(self, temp_workspace):
        """Test failed connection test."""
        adapter = BeadsAdapter(working_dir=temp_workspace)

        mock_cli = AsyncMock()
        mock_cli.version = AsyncMock(side_effect=FileNotFoundError())
        adapter._cli = mock_cli

        result = await adapter.test_connection()
        assert result is False

    @pytest.mark.asyncio
    async def test_get_work_items(self, temp_workspace, sample_work_item_data):
        """Test getting work items."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        adapter._connected = True

        mock_cli = AsyncMock()
        mock_cli.list = AsyncMock(return_value=[sample_work_item_data])
        adapter._cli = mock_cli

        items = await adapter.get_work_items()

        assert len(items) == 1
        assert items[0].title == "Implement user authentication"
        mock_cli.list.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_work_items_with_filters(self, temp_workspace, sample_work_item_data):
        """Test getting work items with filters."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        adapter._connected = True

        mock_cli = AsyncMock()
        mock_cli.list = AsyncMock(return_value=[sample_work_item_data])
        adapter._cli = mock_cli

        items = await adapter.get_work_items(
            status="todo",
            item_type="epic",
        )

        # Check that filters were passed to CLI
        mock_cli.list.assert_called_once()
        call_kwargs = mock_cli.list.call_args.kwargs
        assert call_kwargs["status"] == "open"  # Mapped from todo
        assert call_kwargs["issue_type"] == "epic"

    @pytest.mark.asyncio
    async def test_get_ready_items(self, temp_workspace, sample_work_item_data):
        """Test getting ready items."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        adapter._connected = True

        mock_cli = AsyncMock()
        mock_cli.ready = AsyncMock(return_value=[sample_work_item_data])
        adapter._cli = mock_cli

        items = await adapter.get_ready_items()

        assert len(items) == 1
        mock_cli.ready.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_work_item(self, temp_workspace):
        """Test creating a work item."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        adapter._connected = True

        create_data = WorkItemCreate(
            title="New Feature",
            description="Feature description",
            item_type=WorkItemType.FEATURE,
            priority=WorkItemPriority.HIGH,
        )

        created_item_data = {
            "id": "bd-new1",
            "title": "New Feature",
            "description": "Feature description",
            "type": "feature",
            "status": "open",
            "priority": 1,
        }

        mock_cli = AsyncMock()
        mock_cli.create = AsyncMock(return_value={"id": "bd-new1"})
        mock_cli.show = AsyncMock(return_value=created_item_data)
        adapter._cli = mock_cli

        result = await adapter.create_work_item(create_data)

        assert result.id == "bd-new1"
        assert result.title == "New Feature"
        mock_cli.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_work_item(self, temp_workspace, sample_work_item_data):
        """Test updating a work item."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        adapter._connected = True

        update = WorkItemUpdate(
            status=WorkItemStatus.IN_PROGRESS,
            priority=WorkItemPriority.CRITICAL,
        )

        updated_data = {**sample_work_item_data, "status": "in-progress", "priority": 0}

        mock_cli = AsyncMock()
        mock_cli.update = AsyncMock(return_value=updated_data)
        mock_cli.show = AsyncMock(return_value=updated_data)
        adapter._cli = mock_cli

        result = await adapter.update_work_item("bd-a1b2", update)

        assert result.status == WorkItemStatus.IN_PROGRESS
        mock_cli.update.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_work_item(self, temp_workspace):
        """Test deleting a work item."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        adapter._connected = True

        mock_cli = AsyncMock()
        mock_cli.delete = AsyncMock(return_value=True)
        adapter._cli = mock_cli

        result = await adapter.delete_work_item("bd-a1b2")

        assert result is True
        mock_cli.delete.assert_called_once_with("bd-a1b2")

    @pytest.mark.asyncio
    async def test_add_dependency(self, temp_workspace):
        """Test adding a dependency between work items."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        adapter._connected = True

        mock_cli = AsyncMock()
        mock_cli.dep_add = AsyncMock(return_value={"success": True})
        adapter._cli = mock_cli

        result = await adapter.add_dependency(
            child_id="bd-child",
            parent_id="bd-parent",
            dependency_type="blocks",
        )

        assert result is True
        mock_cli.dep_add.assert_called_once_with("bd-child", "bd-parent", "blocks")

    @pytest.mark.asyncio
    async def test_get_statistics(self, temp_workspace):
        """Test getting project statistics."""
        adapter = BeadsAdapter(working_dir=temp_workspace)
        adapter._connected = True

        stats_data = {
            "total": 10,
            "open": 5,
            "in_progress": 3,
            "closed": 2,
        }

        mock_cli = AsyncMock()
        mock_cli.stats = AsyncMock(return_value=stats_data)
        adapter._cli = mock_cli

        result = await adapter.get_statistics()

        assert result["total"] == 10
        assert result["open"] == 5
        mock_cli.stats.assert_called_once()
