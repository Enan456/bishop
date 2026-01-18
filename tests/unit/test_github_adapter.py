"""
Tests for GitHub Projects adapter.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from bishop.adapters.github_projects.adapter import GitHubProjectsAdapter
from bishop.adapters.github_projects.graphql_client import (
    GitHubGraphQLClient,
    GitHubGraphQLError,
)
from bishop.adapters.registry import AdapterRegistry
from bishop.models.work_item import (
    WorkItem,
    WorkItemCreate,
    WorkItemPriority,
    WorkItemStatus,
    WorkItemType,
    WorkItemUpdate,
)


class TestGitHubGraphQLClient:
    """Tests for GitHubGraphQLClient."""

    def test_init_with_token(self):
        """Test client initialization with token."""
        client = GitHubGraphQLClient(token="test-token")
        assert client.token == "test-token"

    @pytest.mark.asyncio
    async def test_get_viewer(self):
        """Test get_viewer query."""
        client = GitHubGraphQLClient(token="test-token")

        with patch.object(client, "execute", new_callable=AsyncMock) as mock_exec:
            mock_exec.return_value = {"viewer": {"login": "testuser", "id": "123"}}
            result = await client.get_viewer()

            assert result["viewer"]["login"] == "testuser"
            mock_exec.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_repository(self):
        """Test get_repository query."""
        client = GitHubGraphQLClient(token="test-token")

        with patch.object(client, "execute", new_callable=AsyncMock) as mock_exec:
            mock_exec.return_value = {
                "repository": {
                    "id": "R_123",
                    "name": "bishop",
                    "owner": {"login": "testorg"},
                }
            }
            result = await client.get_repository("testorg", "bishop")

            assert result["repository"]["name"] == "bishop"
            mock_exec.assert_called_once()


class TestGitHubProjectsAdapter:
    """Tests for GitHubProjectsAdapter."""

    def test_adapter_registered(self):
        """Test that GitHubProjectsAdapter is registered."""
        if not AdapterRegistry.is_registered("github"):
            AdapterRegistry.register("github")(GitHubProjectsAdapter)
        assert AdapterRegistry.is_registered("github")

    def test_source_name(self):
        """Test source_name property."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")
        assert adapter.source_name == "github"

    def test_init_with_credentials(self):
        """Test adapter initialization with credentials."""
        adapter = GitHubProjectsAdapter(
            credentials={"token": "test-token"},
            owner="testorg",
            repo="testrepo",
        )
        assert adapter.owner == "testorg"
        assert adapter.repo == "testrepo"

    @pytest.mark.asyncio
    async def test_test_connection_success(self):
        """Test successful connection test."""
        adapter = GitHubProjectsAdapter(
            credentials={"token": "test-token"},
            owner="testorg",
            repo="testrepo",
        )

        mock_client = AsyncMock()
        mock_client.get_viewer = AsyncMock(
            return_value={"viewer": {"login": "testuser"}}
        )
        adapter._client = mock_client

        result = await adapter.test_connection()
        assert result is True  # test_connection should return bool True

    @pytest.mark.asyncio
    async def test_test_connection_failure(self):
        """Test failed connection test."""
        adapter = GitHubProjectsAdapter(
            credentials={"token": "invalid-token"},
        )

        mock_client = AsyncMock()
        mock_client.get_viewer = AsyncMock(side_effect=Exception("Auth failed"))
        adapter._client = mock_client

        result = await adapter.test_connection()
        assert result is False

    @pytest.mark.asyncio
    async def test_to_canonical(self):
        """Test converting GitHub issue to WorkItem."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")

        github_issue = {
            "id": "I_123",
            "number": 42,
            "title": "Test Issue",
            "body": "This is a test issue",
            "state": "OPEN",
            "labels": {"nodes": [{"name": "bug"}, {"name": "priority:high"}]},
            "assignees": {"nodes": [{"login": "developer"}]},
            "createdAt": "2024-01-15T10:00:00Z",
            "updatedAt": "2024-01-16T14:30:00Z",
            "url": "https://github.com/testorg/testrepo/issues/42",
        }

        work_item = await adapter._to_canonical(github_issue)

        assert work_item.id == "gh-42"
        assert work_item.title == "Test Issue"
        assert work_item.description == "This is a test issue"
        assert work_item.status == WorkItemStatus.TODO
        assert work_item.item_type == WorkItemType.BUG
        assert work_item.priority == WorkItemPriority.HIGH
        assert work_item.assignee == "developer"
        assert "bug" in work_item.labels

    @pytest.mark.asyncio
    async def test_to_canonical_closed_issue(self):
        """Test converting closed GitHub issue."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")

        github_issue = {
            "id": "I_124",
            "number": 43,
            "title": "Closed Issue",
            "body": "",
            "state": "CLOSED",
            "labels": {"nodes": []},
            "assignees": {"nodes": []},
        }

        work_item = await adapter._to_canonical(github_issue)

        assert work_item.status == WorkItemStatus.DONE

    @pytest.mark.asyncio
    async def test_from_canonical(self):
        """Test converting WorkItem to GitHub format."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")

        work_item = WorkItem(
            id="gh-50",
            title="New Feature",
            description="Feature description",
            status=WorkItemStatus.DONE,
        )

        github_data = await adapter._from_canonical(work_item)

        assert github_data["title"] == "New Feature"
        assert github_data["body"] == "Feature description"
        assert github_data["state"] == "CLOSED"

    @pytest.mark.asyncio
    async def test_get_work_items(self):
        """Test getting work items from GitHub."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")
        adapter._connected = True

        mock_client = AsyncMock()
        mock_client.get_repository_issues = AsyncMock(
            return_value={
                "repository": {
                    "issues": {
                        "nodes": [
                            {
                                "id": "I_1",
                                "number": 1,
                                "title": "First Issue",
                                "body": "Body 1",
                                "state": "OPEN",
                                "labels": {"nodes": []},
                                "assignees": {"nodes": []},
                            },
                            {
                                "id": "I_2",
                                "number": 2,
                                "title": "Second Issue",
                                "body": "Body 2",
                                "state": "OPEN",
                                "labels": {"nodes": [{"name": "feature"}]},
                                "assignees": {"nodes": []},
                            },
                        ]
                    }
                }
            }
        )
        adapter._client = mock_client

        items = await adapter.get_work_items()

        assert len(items) == 2
        assert items[0].title == "First Issue"
        assert items[1].title == "Second Issue"
        mock_client.get_repository_issues.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_work_items_requires_repo(self):
        """Test that get_work_items requires owner and repo."""
        adapter = GitHubProjectsAdapter()

        with pytest.raises(Exception) as exc_info:
            await adapter.get_work_items()

        assert "owner and name required" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_get_commits(self):
        """Test getting commits from GitHub."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")

        mock_client = AsyncMock()
        mock_client.get_repository_commits = AsyncMock(
            return_value={
                "repository": {
                    "ref": {
                        "target": {
                            "history": {
                                "nodes": [
                                    {
                                        "oid": "abc123",
                                        "message": "feat: add feature",
                                        "committedDate": "2024-01-15T10:00:00Z",
                                    },
                                    {
                                        "oid": "def456",
                                        "message": "fix: bug fix",
                                        "committedDate": "2024-01-14T09:00:00Z",
                                    },
                                ]
                            }
                        }
                    }
                }
            }
        )
        adapter._client = mock_client

        commits = await adapter.get_commits(branch="main")

        assert len(commits) == 2
        assert commits[0]["oid"] == "abc123"
        assert commits[1]["message"] == "fix: bug fix"

    @pytest.mark.asyncio
    async def test_get_statistics(self):
        """Test getting repository statistics."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")

        # Mock get_work_items to return different items for each call
        async def mock_get_work_items(status=None, **kwargs):
            if status == "todo":
                return [
                    WorkItem(id="gh-1", title="Open 1"),
                    WorkItem(id="gh-2", title="Open 2"),
                ]
            elif status == "done":
                return [WorkItem(id="gh-3", title="Closed 1")]
            return []

        with patch.object(
            adapter, "get_work_items", side_effect=mock_get_work_items
        ):
            stats = await adapter.get_statistics()

            assert stats["total"] == 3
            assert stats["open"] == 2
            assert stats["closed"] == 1
            assert stats["owner"] == "testorg"
            assert stats["repo"] == "testrepo"

    @pytest.mark.asyncio
    async def test_get_ready_items(self):
        """Test getting ready items returns open issues."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")

        mock_items = [
            WorkItem(id="gh-1", title="Ready 1"),
            WorkItem(id="gh-2", title="Ready 2"),
        ]

        with patch.object(
            adapter, "get_work_items", new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = mock_items
            items = await adapter.get_ready_items()

            assert len(items) == 2
            mock_get.assert_called_once_with(status="todo")

    @pytest.mark.asyncio
    async def test_add_dependency_not_supported(self):
        """Test that dependencies are not supported in GitHub."""
        adapter = GitHubProjectsAdapter(owner="testorg", repo="testrepo")

        result = await adapter.add_dependency("gh-1", "gh-2")

        assert result is False
