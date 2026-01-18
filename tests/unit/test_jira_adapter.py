"""
Tests for Jira adapter.
"""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from bishop.adapters.jira.adapter import (
    JiraAdapter,
    JiraClient,
    JIRA_TYPE_MAP,
    JIRA_STATUS_MAP,
    WORK_ITEM_TO_JIRA,
)
from bishop.adapters.base import AdapterError, ItemNotFoundError
from bishop.models.work_item import WorkItem, WorkItemType, WorkItemStatus, WorkItemCreate, WorkItemUpdate


class TestJiraTypeMappings:
    """Tests for Jira type mappings."""

    def test_jira_type_map_epic(self):
        """Test Epic mapping."""
        assert JIRA_TYPE_MAP["Epic"] == WorkItemType.EPIC

    def test_jira_type_map_story(self):
        """Test Story mapping."""
        assert JIRA_TYPE_MAP["Story"] == WorkItemType.STORY

    def test_jira_type_map_task(self):
        """Test Task mapping."""
        assert JIRA_TYPE_MAP["Task"] == WorkItemType.TASK

    def test_jira_type_map_bug(self):
        """Test Bug mapping."""
        assert JIRA_TYPE_MAP["Bug"] == WorkItemType.BUG

    def test_work_item_to_jira_epic(self):
        """Test Epic reverse mapping."""
        assert WORK_ITEM_TO_JIRA[WorkItemType.EPIC] == "Epic"

    def test_work_item_to_jira_story(self):
        """Test Story reverse mapping."""
        assert WORK_ITEM_TO_JIRA[WorkItemType.STORY] == "Story"


class TestJiraStatusMappings:
    """Tests for Jira status mappings."""

    def test_status_to_do(self):
        """Test To Do status mapping."""
        assert JIRA_STATUS_MAP["To Do"] == WorkItemStatus.TODO

    def test_status_in_progress(self):
        """Test In Progress status mapping."""
        assert JIRA_STATUS_MAP["In Progress"] == WorkItemStatus.IN_PROGRESS

    def test_status_done(self):
        """Test Done status mapping."""
        assert JIRA_STATUS_MAP["Done"] == WorkItemStatus.DONE

    def test_status_blocked(self):
        """Test Blocked status mapping."""
        assert JIRA_STATUS_MAP["Blocked"] == WorkItemStatus.BLOCKED


class TestJiraClient:
    """Tests for JiraClient."""

    def test_init(self):
        """Test client initialization."""
        client = JiraClient(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        assert client.base_url == "https://test.atlassian.net"
        assert client.email == "test@example.com"
        assert client.api_token == "test-token"

    def test_api_url(self):
        """Test API URL construction."""
        client = JiraClient(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        assert client.api_url == "https://test.atlassian.net/rest/api/3"

    def test_api_url_strips_trailing_slash(self):
        """Test URL normalization."""
        client = JiraClient(
            base_url="https://test.atlassian.net/",
            email="test@example.com",
            api_token="test-token",
        )

        assert client.api_url == "https://test.atlassian.net/rest/api/3"


class TestJiraAdapter:
    """Tests for JiraAdapter."""

    def test_init(self):
        """Test adapter initialization."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
            project_key="TEST",
        )

        assert adapter.base_url == "https://test.atlassian.net"
        assert adapter.email == "test@example.com"
        assert adapter.project_key == "TEST"
        assert adapter.source_name == "jira"

    def test_client_property_creates_client(self):
        """Test client property creates JiraClient."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        client = adapter.client
        assert isinstance(client, JiraClient)

    def test_client_property_raises_without_credentials(self):
        """Test client raises error without credentials."""
        adapter = JiraAdapter()

        with pytest.raises(AdapterError):
            _ = adapter.client

    @pytest.mark.asyncio
    async def test_test_connection_success(self):
        """Test successful connection test."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        mock_client = AsyncMock()
        mock_client.get_myself = AsyncMock(return_value={"accountId": "123"})
        adapter._client = mock_client

        result = await adapter.test_connection()
        assert result is True

    @pytest.mark.asyncio
    async def test_test_connection_failure(self):
        """Test failed connection test."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        mock_client = AsyncMock()
        mock_client.get_myself = AsyncMock(side_effect=Exception("Connection failed"))
        adapter._client = mock_client

        result = await adapter.test_connection()
        assert result is False

    @pytest.mark.asyncio
    async def test_to_canonical(self):
        """Test converting Jira issue to WorkItem."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        jira_issue = {
            "key": "TEST-123",
            "fields": {
                "summary": "Test Issue",
                "description": "Test description",
                "issuetype": {"name": "Story"},
                "status": {"name": "In Progress"},
                "labels": ["bug", "urgent"],
                "assignee": {"displayName": "John Doe"},
                "created": "2024-01-15T10:00:00.000Z",
                "updated": "2024-01-16T10:00:00.000Z",
                "project": {"key": "TEST"},
            },
        }

        work_item = await adapter._to_canonical(jira_issue)

        assert work_item.id == "TEST-123"
        assert work_item.title == "Test Issue"
        assert work_item.item_type == WorkItemType.STORY
        assert work_item.status == WorkItemStatus.IN_PROGRESS
        assert work_item.assignee == "John Doe"
        assert "bug" in work_item.labels
        assert work_item.external_source == "jira"

    @pytest.mark.asyncio
    async def test_to_canonical_with_parent(self):
        """Test converting issue with parent."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        jira_issue = {
            "key": "TEST-124",
            "fields": {
                "summary": "Child Issue",
                "issuetype": {"name": "Task"},
                "status": {"name": "To Do"},
                "parent": {"key": "TEST-123"},
            },
        }

        work_item = await adapter._to_canonical(jira_issue)

        assert work_item.parent_id == "TEST-123"

    def test_from_canonical_create(self):
        """Test converting WorkItemCreate to Jira fields."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        create = WorkItemCreate(
            title="New Story",
            description="Story description",
            item_type=WorkItemType.STORY,
            labels=["feature"],
        )

        fields = adapter._from_canonical_create(create, "TEST")

        assert fields["project"]["key"] == "TEST"
        assert fields["summary"] == "New Story"
        assert fields["issuetype"]["name"] == "Story"
        assert fields["labels"] == ["feature"]

    def test_from_canonical_update(self):
        """Test converting WorkItemUpdate to Jira fields."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        update = WorkItemUpdate(
            title="Updated Title",
            labels=["updated", "labels"],
        )

        fields = adapter._from_canonical_update(update)

        assert fields["summary"] == "Updated Title"
        assert fields["labels"] == ["updated", "labels"]

    @pytest.mark.asyncio
    async def test_get_work_items_requires_project(self):
        """Test get_work_items requires project key."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        with pytest.raises(AdapterError) as exc_info:
            await adapter.get_work_items()

        assert "Project key required" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_work_items_success(self):
        """Test successful get_work_items."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
            project_key="TEST",
        )

        mock_client = AsyncMock()
        mock_client.search_issues = AsyncMock(return_value={
            "issues": [
                {
                    "key": "TEST-1",
                    "fields": {
                        "summary": "Issue 1",
                        "issuetype": {"name": "Story"},
                        "status": {"name": "To Do"},
                    },
                },
            ],
        })
        adapter._client = mock_client

        items = await adapter.get_work_items()

        assert len(items) == 1
        assert items[0].id == "TEST-1"
        assert items[0].title == "Issue 1"

    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing the adapter."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        mock_client = AsyncMock()
        mock_client.close = AsyncMock()
        adapter._client = mock_client

        await adapter.close()

        mock_client.close.assert_called_once()
        assert adapter._client is None

    @pytest.mark.asyncio
    async def test_from_canonical(self):
        """Test _from_canonical method."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
            project_key="TEST",
        )

        create = WorkItemCreate(
            title="New Task",
            item_type=WorkItemType.TASK,
        )

        result = await adapter._from_canonical(create)
        assert result["summary"] == "New Task"
        assert result["issuetype"]["name"] == "Task"

    @pytest.mark.asyncio
    async def test_initialize_client(self):
        """Test _initialize_client method."""
        adapter = JiraAdapter(
            base_url="https://test.atlassian.net",
            email="test@example.com",
            api_token="test-token",
        )

        await adapter._initialize_client()
        assert adapter._client is not None
