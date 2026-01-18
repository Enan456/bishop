"""
Jira Adapter

Integrates with Jira REST API for work item management.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any
from uuid import uuid4

import httpx

from bishop.adapters.base import BaseAdapter, AdapterError, ConnectionError, ItemNotFoundError
from bishop.adapters.registry import AdapterRegistry
from bishop.models.work_item import WorkItem, WorkItemType, WorkItemStatus, WorkItemCreate, WorkItemUpdate


# Jira issue type mapping
JIRA_TYPE_MAP = {
    "Epic": WorkItemType.EPIC,
    "Story": WorkItemType.STORY,
    "Task": WorkItemType.TASK,
    "Sub-task": WorkItemType.TASK,
    "Bug": WorkItemType.BUG,
    "Feature": WorkItemType.FEATURE,
}

# Reverse mapping
WORK_ITEM_TO_JIRA = {
    WorkItemType.EPIC: "Epic",
    WorkItemType.FEATURE: "Story",
    WorkItemType.STORY: "Story",
    WorkItemType.TASK: "Task",
    WorkItemType.BUG: "Bug",
}

# Status mapping
JIRA_STATUS_MAP = {
    "To Do": WorkItemStatus.TODO,
    "Backlog": WorkItemStatus.BACKLOG,
    "In Progress": WorkItemStatus.IN_PROGRESS,
    "In Review": WorkItemStatus.IN_REVIEW,
    "Done": WorkItemStatus.DONE,
    "Closed": WorkItemStatus.DONE,
    "Blocked": WorkItemStatus.BLOCKED,
}


class JiraClient:
    """
    Jira REST API client.

    Handles authentication and API communication with Jira Cloud or Server.
    """

    def __init__(
        self,
        base_url: str,
        email: str,
        api_token: str,
        timeout: float = 30.0,
    ):
        """
        Initialize Jira client.

        Args:
            base_url: Jira instance URL (e.g., https://company.atlassian.net)
            email: User email for authentication
            api_token: API token or password
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.email = email
        self.api_token = api_token
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None

    @property
    def api_url(self) -> str:
        """Get the REST API base URL."""
        return f"{self.base_url}/rest/api/3"

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.api_url,
                auth=(self.email, self.api_token),
                timeout=self.timeout,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def get_myself(self) -> dict[str, Any]:
        """Get current user info (for connection test)."""
        client = await self._get_client()
        response = await client.get("/myself")
        response.raise_for_status()
        return response.json()

    async def get_projects(self) -> list[dict[str, Any]]:
        """Get all accessible projects."""
        client = await self._get_client()
        response = await client.get("/project")
        response.raise_for_status()
        return response.json()

    async def get_issue(self, issue_key: str) -> dict[str, Any]:
        """Get a single issue by key."""
        client = await self._get_client()
        response = await client.get(
            f"/issue/{issue_key}",
            params={"expand": "renderedFields,names,changelog"},
        )
        response.raise_for_status()
        return response.json()

    async def search_issues(
        self,
        jql: str,
        start_at: int = 0,
        max_results: int = 50,
        fields: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Search issues using JQL.

        Args:
            jql: JQL query string
            start_at: Starting index
            max_results: Maximum results to return
            fields: Fields to include

        Returns:
            Search results with issues
        """
        client = await self._get_client()

        params = {
            "jql": jql,
            "startAt": start_at,
            "maxResults": max_results,
        }
        if fields:
            params["fields"] = ",".join(fields)

        response = await client.get("/search", params=params)
        response.raise_for_status()
        return response.json()

    async def create_issue(self, fields: dict[str, Any]) -> dict[str, Any]:
        """Create a new issue."""
        client = await self._get_client()
        response = await client.post("/issue", json={"fields": fields})
        response.raise_for_status()
        return response.json()

    async def update_issue(self, issue_key: str, fields: dict[str, Any]) -> None:
        """Update an issue."""
        client = await self._get_client()
        response = await client.put(f"/issue/{issue_key}", json={"fields": fields})
        response.raise_for_status()

    async def delete_issue(self, issue_key: str) -> None:
        """Delete an issue."""
        client = await self._get_client()
        response = await client.delete(f"/issue/{issue_key}")
        response.raise_for_status()

    async def transition_issue(self, issue_key: str, transition_id: str) -> None:
        """Transition an issue to a new status."""
        client = await self._get_client()
        response = await client.post(
            f"/issue/{issue_key}/transitions",
            json={"transition": {"id": transition_id}},
        )
        response.raise_for_status()

    async def get_transitions(self, issue_key: str) -> list[dict[str, Any]]:
        """Get available transitions for an issue."""
        client = await self._get_client()
        response = await client.get(f"/issue/{issue_key}/transitions")
        response.raise_for_status()
        return response.json().get("transitions", [])

    async def add_comment(self, issue_key: str, body: str) -> dict[str, Any]:
        """Add a comment to an issue."""
        client = await self._get_client()
        response = await client.post(
            f"/issue/{issue_key}/comment",
            json={
                "body": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": body}],
                        }
                    ],
                }
            },
        )
        response.raise_for_status()
        return response.json()


@AdapterRegistry.register("jira")
class JiraAdapter(BaseAdapter):
    """
    Jira PM tool adapter.

    Provides integration with Jira Cloud and Server for:
    - Importing issues as work items
    - Creating/updating issues from Bishop
    - Status synchronization
    - Epic/story hierarchy mapping
    """

    source_name = "jira"

    def __init__(
        self,
        base_url: str | None = None,
        email: str | None = None,
        api_token: str | None = None,
        project_key: str | None = None,
    ):
        """
        Initialize Jira adapter.

        Args:
            base_url: Jira instance URL
            email: User email
            api_token: API token
            project_key: Default project key
        """
        super().__init__()
        self.base_url = base_url
        self.email = email
        self.api_token = api_token
        self.project_key = project_key
        self._client: JiraClient | None = None

    @property
    def client(self) -> JiraClient:
        """Get the Jira client."""
        if self._client is None:
            if not all([self.base_url, self.email, self.api_token]):
                raise AdapterError("Jira credentials not configured", "jira")
            self._client = JiraClient(
                base_url=self.base_url,
                email=self.email,
                api_token=self.api_token,
            )
        return self._client

    async def _initialize_client(self) -> None:
        """Initialize the Jira client."""
        _ = self.client  # Triggers client creation

    async def test_connection(self) -> bool:
        """Test the Jira connection."""
        try:
            result = await self.client.get_myself()
            return bool(result.get("accountId") or result.get("key"))
        except Exception:
            return False

    async def get_work_items(
        self,
        project_id: str | None = None,
        item_type: WorkItemType | None = None,
        status: WorkItemStatus | None = None,
        parent_id: str | None = None,
        labels: list[str] | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[WorkItem]:
        """Get work items from Jira."""
        project = project_id or self.project_key
        if not project:
            raise AdapterError("Project key required", "jira")

        # Build JQL query
        jql_parts = [f"project = {project}"]

        if item_type:
            jira_type = WORK_ITEM_TO_JIRA.get(item_type)
            if jira_type:
                jql_parts.append(f'issuetype = "{jira_type}"')

        if status:
            jql_parts.append(f'status = "{status.value}"')

        if parent_id:
            jql_parts.append(f'"Epic Link" = {parent_id} OR parent = {parent_id}')

        if labels:
            label_query = " AND ".join(f'labels = "{label}"' for label in labels)
            jql_parts.append(f"({label_query})")

        jql = " AND ".join(jql_parts) + " ORDER BY created DESC"

        result = await self.client.search_issues(
            jql=jql,
            start_at=offset,
            max_results=limit,
            fields=["summary", "description", "issuetype", "status", "labels",
                    "priority", "assignee", "created", "updated", "parent",
                    "customfield_10014"],  # Story points field (common)
        )

        return [await self._to_canonical(issue) for issue in result.get("issues", [])]

    async def get_work_item(self, item_id: str) -> WorkItem:
        """Get a single work item by ID."""
        try:
            issue = await self.client.get_issue(item_id)
            return await self._to_canonical(issue)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ItemNotFoundError(f"Issue {item_id} not found", "jira")
            raise AdapterError(f"Failed to get issue: {e}", "jira")

    async def create_work_item(self, item: WorkItemCreate) -> WorkItem:
        """Create a work item in Jira."""
        project = self.project_key
        if not project:
            raise AdapterError("Project key required", "jira")

        fields = self._from_canonical_create(item, project)
        result = await self.client.create_issue(fields)

        # Fetch the created issue to get full details
        return await self.get_work_item(result["key"])

    async def update_work_item(self, item_id: str, item: WorkItemUpdate) -> WorkItem:
        """Update a work item in Jira."""
        fields = self._from_canonical_update(item)
        await self.client.update_issue(item_id, fields)
        return await self.get_work_item(item_id)

    async def delete_work_item(self, item_id: str) -> bool:
        """Delete a work item from Jira."""
        try:
            await self.client.delete_issue(item_id)
            return True
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return False
            raise AdapterError(f"Failed to delete issue: {e}", "jira")

    async def _from_canonical(self, work_item: WorkItem | WorkItemCreate) -> dict[str, Any]:
        """Convert canonical WorkItem to Jira format."""
        project = self.project_key or ""
        if isinstance(work_item, WorkItemCreate):
            return self._from_canonical_create(work_item, project)
        # For existing WorkItem, convert to update format
        return {
            "summary": work_item.title,
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": work_item.description or ""}],
                    }
                ],
            } if work_item.description else None,
            "labels": work_item.labels,
        }

    async def _to_canonical(self, issue: dict[str, Any]) -> WorkItem:
        """Convert Jira issue to canonical WorkItem."""
        fields = issue.get("fields", {})

        # Map issue type
        issue_type = fields.get("issuetype", {}).get("name", "Task")
        item_type = JIRA_TYPE_MAP.get(issue_type, WorkItemType.TASK)

        # Map status
        status_name = fields.get("status", {}).get("name", "To Do")
        status = JIRA_STATUS_MAP.get(status_name, WorkItemStatus.TODO)

        # Get parent ID
        parent_id = None
        if fields.get("parent"):
            parent_id = fields["parent"].get("key")
        elif fields.get("customfield_10014"):  # Epic link
            parent_id = fields["customfield_10014"]

        # Get assignee
        assignee = None
        if fields.get("assignee"):
            assignee = fields["assignee"].get("displayName")

        # Parse dates
        created_at = None
        if fields.get("created"):
            created_at = datetime.fromisoformat(fields["created"].replace("Z", "+00:00"))

        updated_at = None
        if fields.get("updated"):
            updated_at = datetime.fromisoformat(fields["updated"].replace("Z", "+00:00"))

        return WorkItem(
            id=issue["key"],
            title=fields.get("summary", ""),
            description=fields.get("description") or "",
            item_type=item_type,
            status=status,
            parent_id=parent_id,
            assignee=assignee,
            labels=fields.get("labels", []),
            story_points=fields.get("customfield_10014"),  # Story points
            created_at=created_at or datetime.now(),
            updated_at=updated_at or datetime.now(),
            external_source="jira",
            external_id=issue["key"],
            external_url=f"{self.base_url}/browse/{issue['key']}",
            raw_data={
                "priority": fields.get("priority", {}).get("name"),
                "project_key": fields.get("project", {}).get("key"),
            },
        )

    def _from_canonical_create(self, item: WorkItemCreate, project_key: str) -> dict[str, Any]:
        """Convert WorkItemCreate to Jira fields."""
        jira_type = WORK_ITEM_TO_JIRA.get(item.item_type, "Task")

        fields: dict[str, Any] = {
            "project": {"key": project_key},
            "summary": item.title,
            "issuetype": {"name": jira_type},
        }

        if item.description:
            # Convert to Jira Document format
            fields["description"] = {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": item.description}],
                    }
                ],
            }

        if item.labels:
            fields["labels"] = item.labels

        if item.parent_id:
            if item.item_type in (WorkItemType.STORY, WorkItemType.BUG):
                fields["customfield_10014"] = item.parent_id  # Epic link
            else:
                fields["parent"] = {"key": item.parent_id}

        return fields

    def _from_canonical_update(self, item: WorkItemUpdate) -> dict[str, Any]:
        """Convert WorkItemUpdate to Jira fields."""
        fields: dict[str, Any] = {}

        if item.title is not None:
            fields["summary"] = item.title

        if item.description is not None:
            fields["description"] = {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": item.description}],
                    }
                ],
            }

        if item.labels is not None:
            fields["labels"] = item.labels

        return fields

    async def close(self) -> None:
        """Close the adapter connection."""
        if self._client:
            await self._client.close()
            self._client = None
