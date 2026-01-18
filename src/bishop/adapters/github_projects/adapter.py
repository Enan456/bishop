"""
GitHub Projects Adapter

Adapter for GitHub Projects v2 and repository issues.
Provides import/export functionality with Beads integration.
"""

from __future__ import annotations

from typing import Any

from bishop.adapters.base import (
    AdapterError,
    BaseAdapter,
    ConnectionError,
    ItemNotFoundError,
)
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


@AdapterRegistry.register("github")
class GitHubProjectsAdapter(BaseAdapter):
    """
    Adapter for GitHub Projects v2 and repository issues.

    Provides:
    - Import issues from GitHub repositories
    - Export work items to GitHub issues
    - GitHub Projects v2 integration
    - Commit history access
    """

    def __init__(
        self,
        credentials: dict[str, Any] | None = None,
        owner: str | None = None,
        repo: str | None = None,
    ):
        """
        Initialize GitHub adapter.

        Args:
            credentials: Dict with 'token' key for GitHub auth
            owner: Repository owner (org or user)
            repo: Repository name
        """
        super().__init__(credentials)
        self.owner = owner
        self.repo = repo
        self._client: GitHubGraphQLClient | None = None
        self._repo_id: str | None = None
        self._viewer: dict[str, Any] | None = None

    @property
    def source_name(self) -> str:
        """Return adapter identifier."""
        return "github"

    @property
    def client(self) -> GitHubGraphQLClient:
        """Get GraphQL client instance."""
        if self._client is None:
            token = (
                self.credentials.get("token")
                if self.credentials
                else None
            )
            self._client = GitHubGraphQLClient(token=token)
        return self._client

    async def _initialize_client(self) -> None:
        """Initialize GitHub GraphQL client and validate connection."""
        try:
            # Test connection by getting viewer info
            result = await self.client.get_viewer()
            self._viewer = result.get("viewer", {})

            # Get repository ID if owner/repo specified
            if self.owner and self.repo:
                repo_result = await self.client.get_repository(
                    self.owner, self.repo
                )
                repo_data = repo_result.get("repository", {})
                self._repo_id = repo_data.get("id")

        except GitHubGraphQLError as e:
            raise ConnectionError(
                f"Failed to connect to GitHub: {e}",
                adapter_name=self.source_name,
            )

    async def test_connection(self) -> bool:
        """Test GitHub API connection."""
        try:
            result = await self.client.get_viewer()
            return "viewer" in result and bool(result["viewer"].get("login"))
        except Exception:
            return False

    async def _to_canonical(self, native_item: dict[str, Any]) -> WorkItem:
        """
        Convert GitHub issue to canonical WorkItem.

        Args:
            native_item: GitHub issue data from GraphQL

        Returns:
            Canonical WorkItem
        """
        # Map GitHub state to WorkItemStatus
        gh_state = native_item.get("state", "OPEN")
        status = WorkItemStatus.DONE if gh_state == "CLOSED" else WorkItemStatus.TODO

        # Extract labels
        labels_data = native_item.get("labels", {}).get("nodes", [])
        labels = [label["name"] for label in labels_data]

        # Determine item type from labels
        item_type = WorkItemType.TASK
        type_labels = {
            "epic": WorkItemType.EPIC,
            "feature": WorkItemType.FEATURE,
            "story": WorkItemType.STORY,
            "bug": WorkItemType.BUG,
            "chore": WorkItemType.CHORE,
        }
        for label in labels:
            label_lower = label.lower()
            if label_lower in type_labels:
                item_type = type_labels[label_lower]
                break

        # Extract priority from labels
        priority = WorkItemPriority.MEDIUM
        priority_labels = {
            "critical": WorkItemPriority.CRITICAL,
            "priority:critical": WorkItemPriority.CRITICAL,
            "high": WorkItemPriority.HIGH,
            "priority:high": WorkItemPriority.HIGH,
            "priority:medium": WorkItemPriority.MEDIUM,
            "low": WorkItemPriority.LOW,
            "priority:low": WorkItemPriority.LOW,
        }
        for label in labels:
            label_lower = label.lower()
            if label_lower in priority_labels:
                priority = priority_labels[label_lower]
                break

        # Extract assignee
        assignees_data = native_item.get("assignees", {}).get("nodes", [])
        assignee = assignees_data[0]["login"] if assignees_data else None

        # Build canonical work item
        return WorkItem(
            id=f"gh-{native_item.get('number', 0)}",
            external_id=native_item.get("id"),
            title=native_item.get("title", ""),
            description=native_item.get("body", ""),
            item_type=item_type,
            status=status,
            priority=priority,
            labels=labels,
            assignee=assignee,
            source="github",
            metadata={
                "github_number": native_item.get("number"),
                "github_id": native_item.get("id"),
                "github_url": native_item.get("url"),
                "created_at": native_item.get("createdAt"),
                "updated_at": native_item.get("updatedAt"),
                "milestone": native_item.get("milestone"),
                "author": native_item.get("author", {}).get("login"),
            },
        )

    async def _from_canonical(
        self, work_item: WorkItem | WorkItemCreate | WorkItemUpdate
    ) -> dict[str, Any]:
        """
        Convert canonical work item to GitHub issue format.

        Args:
            work_item: Canonical work item

        Returns:
            GitHub issue data for API
        """
        result: dict[str, Any] = {}

        if hasattr(work_item, "title") and work_item.title:
            result["title"] = work_item.title

        if hasattr(work_item, "description") and work_item.description:
            result["body"] = work_item.description

        if hasattr(work_item, "status") and work_item.status:
            # Map status to GitHub state
            if work_item.status == WorkItemStatus.DONE:
                result["state"] = "CLOSED"
            else:
                result["state"] = "OPEN"

        return result

    async def get_work_items(
        self,
        status: str | None = None,
        item_type: str | None = None,
        assignee: str | None = None,
        labels: list[str] | None = None,
        **kwargs,
    ) -> list[WorkItem]:
        """
        Get issues from GitHub repository.

        Args:
            status: Filter by status (todo, in_progress, done)
            item_type: Filter by type label
            assignee: Filter by assignee
            labels: Filter by labels

        Returns:
            List of WorkItems
        """
        if not self.owner or not self.repo:
            raise AdapterError(
                "Repository owner and name required",
                adapter_name=self.source_name,
            )

        # Map status to GitHub state
        gh_state = "OPEN"
        if status:
            status_lower = status.lower()
            if status_lower in ("done", "closed", "completed"):
                gh_state = "CLOSED"

        try:
            result = await self.client.get_repository_issues(
                owner=self.owner,
                repo=self.repo,
                state=gh_state,
            )
            issues = (
                result.get("repository", {})
                .get("issues", {})
                .get("nodes", [])
            )

            work_items = []
            for issue in issues:
                work_item = await self._to_canonical(issue)

                # Apply filters
                if item_type and work_item.item_type.value != item_type.lower():
                    continue
                if assignee and work_item.assignee != assignee:
                    continue
                if labels:
                    if not all(lbl in work_item.labels for lbl in labels):
                        continue

                work_items.append(work_item)

            return work_items

        except GitHubGraphQLError as e:
            raise AdapterError(
                f"Failed to fetch issues: {e}",
                adapter_name=self.source_name,
            )

    async def get_work_item(self, item_id: str) -> WorkItem:
        """
        Get a single issue by ID.

        Args:
            item_id: Issue ID (format: gh-123 or just 123)

        Returns:
            WorkItem
        """
        # Extract issue number from ID
        if item_id.startswith("gh-"):
            issue_number = int(item_id[3:])
        else:
            issue_number = int(item_id)

        # Fetch all issues and find matching one
        # (GitHub GraphQL doesn't have a direct issue by number query easily)
        items = await self.get_work_items()
        for item in items:
            if item.metadata.get("github_number") == issue_number:
                return item

        raise ItemNotFoundError(
            f"Issue {item_id} not found",
            adapter_name=self.source_name,
            details={"item_id": item_id},
        )

    async def create_work_item(self, work_item: WorkItemCreate) -> WorkItem:
        """
        Create a new GitHub issue.

        Args:
            work_item: Work item to create

        Returns:
            Created WorkItem
        """
        if not self._repo_id:
            raise AdapterError(
                "Repository not initialized",
                adapter_name=self.source_name,
            )

        try:
            result = await self.client.create_issue(
                repo_id=self._repo_id,
                title=work_item.title,
                body=work_item.description,
            )
            issue_data = result.get("createIssue", {}).get("issue", {})
            return await self._to_canonical(issue_data)

        except GitHubGraphQLError as e:
            raise AdapterError(
                f"Failed to create issue: {e}",
                adapter_name=self.source_name,
            )

    async def update_work_item(
        self, item_id: str, update: WorkItemUpdate
    ) -> WorkItem:
        """
        Update a GitHub issue.

        Args:
            item_id: Issue ID
            update: Updates to apply

        Returns:
            Updated WorkItem
        """
        # Get the issue's GitHub node ID
        work_item = await self.get_work_item(item_id)
        github_id = work_item.metadata.get("github_id")

        if not github_id:
            raise ItemNotFoundError(
                f"GitHub ID not found for {item_id}",
                adapter_name=self.source_name,
            )

        update_data = await self._from_canonical(update)

        try:
            result = await self.client.update_issue(
                issue_id=github_id,
                title=update_data.get("title"),
                body=update_data.get("body"),
                state=update_data.get("state"),
            )
            issue_data = result.get("updateIssue", {}).get("issue", {})
            return await self._to_canonical(issue_data)

        except GitHubGraphQLError as e:
            raise AdapterError(
                f"Failed to update issue: {e}",
                adapter_name=self.source_name,
            )

    async def delete_work_item(self, item_id: str) -> bool:
        """
        Delete is not supported for GitHub issues.
        Instead, close the issue.

        Args:
            item_id: Issue ID

        Returns:
            False (deletion not supported)
        """
        # GitHub doesn't support deleting issues via API
        # Close the issue instead
        await self.update_work_item(
            item_id,
            WorkItemUpdate(status=WorkItemStatus.DONE),
        )
        return True

    async def get_commits(
        self,
        branch: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """
        Get commits from the repository.

        Args:
            branch: Branch name (defaults to default branch)
            limit: Maximum commits to fetch

        Returns:
            List of commit data
        """
        if not self.owner or not self.repo:
            raise AdapterError(
                "Repository owner and name required",
                adapter_name=self.source_name,
            )

        try:
            result = await self.client.get_repository_commits(
                owner=self.owner,
                repo=self.repo,
                branch=branch,
                first=limit,
            )

            ref_data = result.get("repository", {}).get("ref")
            if not ref_data:
                # Use default branch
                default_branch = (
                    result.get("repository", {})
                    .get("defaultBranchRef", {})
                    .get("name", "main")
                )
                result = await self.client.get_repository_commits(
                    owner=self.owner,
                    repo=self.repo,
                    branch=default_branch,
                    first=limit,
                )
                ref_data = result.get("repository", {}).get("ref")

            if not ref_data:
                return []

            commits = (
                ref_data.get("target", {})
                .get("history", {})
                .get("nodes", [])
            )
            return commits

        except GitHubGraphQLError as e:
            raise AdapterError(
                f"Failed to fetch commits: {e}",
                adapter_name=self.source_name,
            )

    async def get_ready_items(self) -> list[WorkItem]:
        """
        Get open issues (ready to work on).

        Returns:
            List of open issues
        """
        return await self.get_work_items(status="todo")

    async def add_dependency(
        self,
        child_id: str,
        parent_id: str,
        dependency_type: str = "blocks",
    ) -> bool:
        """
        Dependencies not directly supported in GitHub.
        Could use issue references in body.

        Returns:
            False (not implemented)
        """
        # GitHub doesn't have native dependency support
        # Could be implemented via issue body references
        return False

    async def get_statistics(self) -> dict[str, Any]:
        """
        Get repository issue statistics.

        Returns:
            Statistics dictionary
        """
        open_items = await self.get_work_items(status="todo")
        closed_items = await self.get_work_items(status="done")

        return {
            "total": len(open_items) + len(closed_items),
            "open": len(open_items),
            "closed": len(closed_items),
            "in_progress": 0,  # GitHub doesn't have this state
            "source": "github",
            "owner": self.owner,
            "repo": self.repo,
        }

    async def disconnect(self) -> None:
        """Close GitHub client connection."""
        if self._client:
            await self._client.close()
            self._client = None
        self._connected = False
