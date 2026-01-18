"""
Tests for Azure DevOps adapter.
"""

import pytest
import base64
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from bishop.adapters.azure_devops.adapter import (
    AzureDevOpsAdapter,
    AzureDevOpsClient,
    ADO_TYPE_MAP,
    ADO_STATUS_MAP,
    WORK_ITEM_TO_ADO,
)
from bishop.adapters.base import AdapterError, ItemNotFoundError
from bishop.models.work_item import WorkItem, WorkItemType, WorkItemStatus, WorkItemCreate, WorkItemUpdate


class TestADOTypeMappings:
    """Tests for Azure DevOps type mappings."""

    def test_ado_type_map_epic(self):
        """Test Epic mapping."""
        assert ADO_TYPE_MAP["Epic"] == WorkItemType.EPIC

    def test_ado_type_map_feature(self):
        """Test Feature mapping."""
        assert ADO_TYPE_MAP["Feature"] == WorkItemType.FEATURE

    def test_ado_type_map_user_story(self):
        """Test User Story mapping."""
        assert ADO_TYPE_MAP["User Story"] == WorkItemType.STORY

    def test_ado_type_map_task(self):
        """Test Task mapping."""
        assert ADO_TYPE_MAP["Task"] == WorkItemType.TASK

    def test_ado_type_map_bug(self):
        """Test Bug mapping."""
        assert ADO_TYPE_MAP["Bug"] == WorkItemType.BUG

    def test_work_item_to_ado_epic(self):
        """Test Epic reverse mapping."""
        assert WORK_ITEM_TO_ADO[WorkItemType.EPIC] == "Epic"

    def test_work_item_to_ado_story(self):
        """Test Story reverse mapping."""
        assert WORK_ITEM_TO_ADO[WorkItemType.STORY] == "User Story"


class TestADOStatusMappings:
    """Tests for Azure DevOps status mappings."""

    def test_status_new(self):
        """Test New status mapping."""
        assert ADO_STATUS_MAP["New"] == WorkItemStatus.BACKLOG

    def test_status_active(self):
        """Test Active status mapping."""
        assert ADO_STATUS_MAP["Active"] == WorkItemStatus.IN_PROGRESS

    def test_status_resolved(self):
        """Test Resolved status mapping."""
        assert ADO_STATUS_MAP["Resolved"] == WorkItemStatus.IN_REVIEW

    def test_status_closed(self):
        """Test Closed status mapping."""
        assert ADO_STATUS_MAP["Closed"] == WorkItemStatus.DONE

    def test_status_removed(self):
        """Test Removed status mapping."""
        assert ADO_STATUS_MAP["Removed"] == WorkItemStatus.CANCELLED


class TestAzureDevOpsClient:
    """Tests for AzureDevOpsClient."""

    def test_init(self):
        """Test client initialization."""
        client = AzureDevOpsClient(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
            project="MyProject",
        )

        assert client.organization_url == "https://dev.azure.com/myorg"
        assert client.pat == "test-pat"
        assert client.project == "MyProject"

    def test_organization_url_strips_trailing_slash(self):
        """Test URL normalization."""
        client = AzureDevOpsClient(
            organization_url="https://dev.azure.com/myorg/",
            personal_access_token="test-pat",
        )

        assert client.organization_url == "https://dev.azure.com/myorg"

    def test_get_auth_header(self):
        """Test auth header generation."""
        client = AzureDevOpsClient(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        header = client._get_auth_header()

        assert header.startswith("Basic ")
        # Decode and verify
        encoded = header.replace("Basic ", "")
        decoded = base64.b64decode(encoded).decode()
        assert decoded == ":test-pat"

    def test_api_version(self):
        """Test API version constant."""
        assert AzureDevOpsClient.API_VERSION == "7.1"


class TestAzureDevOpsAdapter:
    """Tests for AzureDevOpsAdapter."""

    def test_init(self):
        """Test adapter initialization."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
            project="MyProject",
        )

        assert adapter.organization_url == "https://dev.azure.com/myorg"
        assert adapter.pat == "test-pat"
        assert adapter.project == "MyProject"
        assert adapter.source_name == "azure_devops"

    def test_client_property_creates_client(self):
        """Test client property creates AzureDevOpsClient."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        client = adapter.client
        assert isinstance(client, AzureDevOpsClient)

    def test_client_property_raises_without_credentials(self):
        """Test client raises error without credentials."""
        adapter = AzureDevOpsAdapter()

        with pytest.raises(AdapterError):
            _ = adapter.client

    @pytest.mark.asyncio
    async def test_test_connection_success(self):
        """Test successful connection test."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        mock_client = AsyncMock()
        mock_client.get_current_user = AsyncMock(return_value={
            "authenticatedUser": {"id": "123"}
        })
        adapter._client = mock_client

        result = await adapter.test_connection()
        assert result is True

    @pytest.mark.asyncio
    async def test_test_connection_failure(self):
        """Test failed connection test."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        mock_client = AsyncMock()
        mock_client.get_current_user = AsyncMock(side_effect=Exception("Connection failed"))
        adapter._client = mock_client

        result = await adapter.test_connection()
        assert result is False

    @pytest.mark.asyncio
    async def test_to_canonical(self):
        """Test converting ADO work item to WorkItem."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        ado_item = {
            "id": 123,
            "fields": {
                "System.Title": "Test Work Item",
                "System.Description": "Test description",
                "System.WorkItemType": "User Story",
                "System.State": "Active",
                "System.Tags": "bug; urgent",
                "System.AssignedTo": {"displayName": "John Doe"},
                "System.CreatedDate": "2024-01-15T10:00:00Z",
                "System.ChangedDate": "2024-01-16T10:00:00Z",
                "System.AreaPath": "MyProject\\Area",
                "System.IterationPath": "MyProject\\Sprint1",
            },
            "relations": [],
            "_links": {"html": {"href": "https://dev.azure.com/myorg/MyProject/_workitems/edit/123"}},
        }

        work_item = await adapter._to_canonical(ado_item)

        assert work_item.id == "123"
        assert work_item.title == "Test Work Item"
        assert work_item.item_type == WorkItemType.STORY
        assert work_item.status == WorkItemStatus.IN_PROGRESS
        assert work_item.assignee == "John Doe"
        assert "bug" in work_item.labels
        assert "urgent" in work_item.labels
        assert work_item.external_source == "azure_devops"

    @pytest.mark.asyncio
    async def test_to_canonical_with_parent(self):
        """Test converting item with parent relation."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        ado_item = {
            "id": 124,
            "fields": {
                "System.Title": "Child Work Item",
                "System.WorkItemType": "Task",
                "System.State": "New",
            },
            "relations": [
                {
                    "rel": "System.LinkTypes.Hierarchy-Reverse",
                    "url": "https://dev.azure.com/myorg/_apis/wit/workitems/123",
                }
            ],
        }

        work_item = await adapter._to_canonical(ado_item)

        assert work_item.parent_id == "123"

    def test_from_canonical_create(self):
        """Test converting WorkItemCreate to ADO patch operations."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
            project="MyProject",
        )

        create = WorkItemCreate(
            title="New Story",
            description="Story description",
            item_type=WorkItemType.STORY,
            labels=["feature", "urgent"],
        )

        operations = adapter._from_canonical_create(create)

        # Check title operation
        title_op = next(op for op in operations if op["path"] == "/fields/System.Title")
        assert title_op["op"] == "add"
        assert title_op["value"] == "New Story"

        # Check description operation
        desc_op = next(op for op in operations if op["path"] == "/fields/System.Description")
        assert desc_op["value"] == "Story description"

        # Check tags operation
        tags_op = next(op for op in operations if op["path"] == "/fields/System.Tags")
        assert "feature" in tags_op["value"]
        assert "urgent" in tags_op["value"]

    def test_from_canonical_update(self):
        """Test converting WorkItemUpdate to ADO patch operations."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        update = WorkItemUpdate(
            title="Updated Title",
            status=WorkItemStatus.DONE,
        )

        operations = adapter._from_canonical_update(update)

        # Check title operation
        title_op = next(op for op in operations if op["path"] == "/fields/System.Title")
        assert title_op["op"] == "replace"
        assert title_op["value"] == "Updated Title"

        # Check state operation
        state_op = next(op for op in operations if op["path"] == "/fields/System.State")
        assert state_op["value"] == "done"

    @pytest.mark.asyncio
    async def test_get_work_items_requires_project(self):
        """Test get_work_items requires project name."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        with pytest.raises(AdapterError) as exc_info:
            await adapter.get_work_items()

        assert "Project name required" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_work_items_success(self):
        """Test successful get_work_items."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
            project="MyProject",
        )

        mock_client = AsyncMock()
        mock_client.query_work_items = AsyncMock(return_value=[
            {
                "id": 1,
                "fields": {
                    "System.Title": "Work Item 1",
                    "System.WorkItemType": "User Story",
                    "System.State": "New",
                },
                "relations": [],
            },
        ])
        adapter._client = mock_client

        items = await adapter.get_work_items()

        assert len(items) == 1
        assert items[0].id == "1"
        assert items[0].title == "Work Item 1"

    @pytest.mark.asyncio
    async def test_create_work_item_requires_project(self):
        """Test create_work_item requires project."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        create = WorkItemCreate(
            title="Test",
            item_type=WorkItemType.TASK,
        )

        with pytest.raises(AdapterError) as exc_info:
            await adapter.create_work_item(create)

        assert "Project name required" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing the adapter."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        mock_client = AsyncMock()
        mock_client.close = AsyncMock()
        adapter._client = mock_client

        await adapter.close()

        mock_client.close.assert_called_once()
        assert adapter._client is None

    @pytest.mark.asyncio
    async def test_to_canonical_empty_tags(self):
        """Test converting item with no tags."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        ado_item = {
            "id": 125,
            "fields": {
                "System.Title": "No Tags Item",
                "System.WorkItemType": "Task",
                "System.State": "New",
                "System.Tags": "",
            },
            "relations": [],
        }

        work_item = await adapter._to_canonical(ado_item)

        assert work_item.labels == []

    def test_from_canonical_create_with_parent(self):
        """Test creating item with parent link."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
            project="MyProject",
        )

        create = WorkItemCreate(
            title="Child Task",
            item_type=WorkItemType.TASK,
            parent_id="123",
        )

        operations = adapter._from_canonical_create(create)

        # Check relation operation
        relation_op = next(
            (op for op in operations if op["path"] == "/relations/-"),
            None
        )
        assert relation_op is not None
        assert relation_op["value"]["rel"] == "System.LinkTypes.Hierarchy-Reverse"
        assert "123" in relation_op["value"]["url"]

    @pytest.mark.asyncio
    async def test_from_canonical(self):
        """Test _from_canonical method."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
            project="MyProject",
        )

        create = WorkItemCreate(
            title="New Task",
            item_type=WorkItemType.TASK,
        )

        result = await adapter._from_canonical(create)
        # Result is a list of patch operations
        title_op = next(op for op in result if op["path"] == "/fields/System.Title")
        assert title_op["value"] == "New Task"

    @pytest.mark.asyncio
    async def test_initialize_client(self):
        """Test _initialize_client method."""
        adapter = AzureDevOpsAdapter(
            organization_url="https://dev.azure.com/myorg",
            personal_access_token="test-pat",
        )

        await adapter._initialize_client()
        assert adapter._client is not None
