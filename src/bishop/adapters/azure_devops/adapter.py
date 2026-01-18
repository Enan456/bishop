"""
Azure DevOps Adapter

Integrates with Azure DevOps REST API for work item management.
"""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime
from typing import Any
from uuid import uuid4

import httpx

from bishop.adapters.base import BaseAdapter, AdapterError, ConnectionError, ItemNotFoundError
from bishop.adapters.registry import AdapterRegistry
from bishop.models.work_item import WorkItem, WorkItemType, WorkItemStatus, WorkItemCreate, WorkItemUpdate


# Azure DevOps work item type mapping
ADO_TYPE_MAP = {
    "Epic": WorkItemType.EPIC,
    "Feature": WorkItemType.FEATURE,
    "User Story": WorkItemType.STORY,
    "Product Backlog Item": WorkItemType.STORY,
    "Task": WorkItemType.TASK,
    "Bug": WorkItemType.BUG,
    "Issue": WorkItemType.BUG,
}

# Reverse mapping
WORK_ITEM_TO_ADO = {
    WorkItemType.EPIC: "Epic",
    WorkItemType.FEATURE: "Feature",
    WorkItemType.STORY: "User Story",
    WorkItemType.TASK: "Task",
    WorkItemType.BUG: "Bug",
}

# Status mapping
ADO_STATUS_MAP = {
    "New": WorkItemStatus.BACKLOG,
    "Active": WorkItemStatus.IN_PROGRESS,
    "Resolved": WorkItemStatus.IN_REVIEW,
    "Closed": WorkItemStatus.DONE,
    "Removed": WorkItemStatus.CANCELLED,
    "To Do": WorkItemStatus.TODO,
    "Doing": WorkItemStatus.IN_PROGRESS,
    "Done": WorkItemStatus.DONE,
}


class AzureDevOpsClient:
    """
    Azure DevOps REST API client.

    Handles authentication and API communication with Azure DevOps Services or Server.
    """

    API_VERSION = "7.1"

    def __init__(
        self,
        organization_url: str,
        personal_access_token: str,
        project: str | None = None,
        timeout: float = 30.0,
    ):
        """
        Initialize Azure DevOps client.

        Args:
            organization_url: Organization URL (e.g., https://dev.azure.com/myorg)
            personal_access_token: Personal Access Token
            project: Default project name
            timeout: Request timeout in seconds
        """
        self.organization_url = organization_url.rstrip("/")
        self.pat = personal_access_token
        self.project = project
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None

    def _get_auth_header(self) -> str:
        """Get Basic auth header value."""
        token = base64.b64encode(f":{self.pat}".encode()).decode()
        return f"Basic {token}"

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.organization_url,
                timeout=self.timeout,
                headers={
                    "Authorization": self._get_auth_header(),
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

    async def get_projects(self) -> list[dict[str, Any]]:
        """Get all accessible projects."""
        client = await self._get_client()
        response = await client.get(
            "/_apis/projects",
            params={"api-version": self.API_VERSION},
        )
        response.raise_for_status()
        return response.json().get("value", [])

    async def get_current_user(self) -> dict[str, Any]:
        """Get current user info (for connection test)."""
        client = await self._get_client()
        response = await client.get(
            "/_apis/connectionData",
            params={"api-version": self.API_VERSION},
        )
        response.raise_for_status()
        return response.json()

    async def get_work_item(self, project: str, work_item_id: int) -> dict[str, Any]:
        """Get a single work item by ID."""
        client = await self._get_client()
        response = await client.get(
            f"/{project}/_apis/wit/workitems/{work_item_id}",
            params={
                "api-version": self.API_VERSION,
                "$expand": "relations",
            },
        )
        response.raise_for_status()
        return response.json()

    async def query_work_items(
        self,
        project: str,
        wiql: str,
    ) -> list[dict[str, Any]]:
        """
        Query work items using WIQL.

        Args:
            project: Project name
            wiql: WIQL query string

        Returns:
            List of work items
        """
        client = await self._get_client()

        # Execute query to get IDs
        response = await client.post(
            f"/{project}/_apis/wit/wiql",
            params={"api-version": self.API_VERSION},
            json={"query": wiql},
        )
        response.raise_for_status()

        work_items = response.json().get("workItems", [])
        if not work_items:
            return []

        # Get work item details in batches
        ids = [wi["id"] for wi in work_items[:200]]  # API limit

        response = await client.get(
            f"/{project}/_apis/wit/workitems",
            params={
                "api-version": self.API_VERSION,
                "ids": ",".join(map(str, ids)),
                "$expand": "relations",
            },
        )
        response.raise_for_status()
        return response.json().get("value", [])

    async def create_work_item(
        self,
        project: str,
        work_item_type: str,
        fields: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Create a new work item.

        Args:
            project: Project name
            work_item_type: Work item type (e.g., "Task")
            fields: List of field operations

        Returns:
            Created work item
        """
        client = await self._get_client()
        response = await client.post(
            f"/{project}/_apis/wit/workitems/${work_item_type}",
            params={"api-version": self.API_VERSION},
            json=fields,
            headers={"Content-Type": "application/json-patch+json"},
        )
        response.raise_for_status()
        return response.json()

    async def update_work_item(
        self,
        project: str,
        work_item_id: int,
        fields: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Update a work item.

        Args:
            project: Project name
            work_item_id: Work item ID
            fields: List of field operations

        Returns:
            Updated work item
        """
        client = await self._get_client()
        response = await client.patch(
            f"/{project}/_apis/wit/workitems/{work_item_id}",
            params={"api-version": self.API_VERSION},
            json=fields,
            headers={"Content-Type": "application/json-patch+json"},
        )
        response.raise_for_status()
        return response.json()

    async def delete_work_item(
        self,
        project: str,
        work_item_id: int,
        destroy: bool = False,
    ) -> bool:
        """
        Delete a work item.

        Args:
            project: Project name
            work_item_id: Work item ID
            destroy: Permanently destroy (vs recycle bin)

        Returns:
            True if deleted
        """
        client = await self._get_client()
        response = await client.delete(
            f"/{project}/_apis/wit/workitems/{work_item_id}",
            params={
                "api-version": self.API_VERSION,
                "destroy": str(destroy).lower(),
            },
        )
        return response.status_code == 200

    async def add_comment(
        self,
        project: str,
        work_item_id: int,
        text: str,
    ) -> dict[str, Any]:
        """Add a comment to a work item."""
        client = await self._get_client()
        response = await client.post(
            f"/{project}/_apis/wit/workitems/{work_item_id}/comments",
            params={"api-version": f"{self.API_VERSION}-preview.3"},
            json={"text": text},
        )
        response.raise_for_status()
        return response.json()


@AdapterRegistry.register("azure_devops")
class AzureDevOpsAdapter(BaseAdapter):
    """
    Azure DevOps PM tool adapter.

    Provides integration with Azure DevOps Services and Server for:
    - Importing work items
    - Creating/updating work items from Bishop
    - Status synchronization
    - Hierarchy mapping (Epic -> Feature -> Story -> Task)
    """

    source_name = "azure_devops"

    def __init__(
        self,
        organization_url: str | None = None,
        personal_access_token: str | None = None,
        project: str | None = None,
    ):
        """
        Initialize Azure DevOps adapter.

        Args:
            organization_url: Organization URL
            personal_access_token: PAT for authentication
            project: Default project name
        """
        super().__init__()
        self.organization_url = organization_url
        self.pat = personal_access_token
        self.project = project
        self._client: AzureDevOpsClient | None = None

    @property
    def client(self) -> AzureDevOpsClient:
        """Get the Azure DevOps client."""
        if self._client is None:
            if not all([self.organization_url, self.pat]):
                raise AdapterError("Azure DevOps credentials not configured", "azure_devops")
            self._client = AzureDevOpsClient(
                organization_url=self.organization_url,
                personal_access_token=self.pat,
                project=self.project,
            )
        return self._client

    async def _initialize_client(self) -> None:
        """Initialize the Azure DevOps client."""
        _ = self.client  # Triggers client creation

    async def test_connection(self) -> bool:
        """Test the Azure DevOps connection."""
        try:
            result = await self.client.get_current_user()
            return bool(result.get("authenticatedUser"))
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
        """Get work items from Azure DevOps."""
        project = project_id or self.project
        if not project:
            raise AdapterError("Project name required", "azure_devops")

        # Build WIQL query
        conditions = [f"[System.TeamProject] = '{project}'"]

        if item_type:
            ado_type = WORK_ITEM_TO_ADO.get(item_type)
            if ado_type:
                conditions.append(f"[System.WorkItemType] = '{ado_type}'")

        if status:
            conditions.append(f"[System.State] = '{status.value}'")

        if parent_id:
            conditions.append(f"[System.Parent] = {parent_id}")

        if labels:
            for label in labels:
                conditions.append(f"[System.Tags] CONTAINS '{label}'")

        wiql = f"""
            SELECT [System.Id]
            FROM WorkItems
            WHERE {' AND '.join(conditions)}
            ORDER BY [System.CreatedDate] DESC
        """

        items = await self.client.query_work_items(project, wiql)
        return [await self._to_canonical(item) for item in items[offset : offset + limit]]

    async def get_work_item(self, item_id: str) -> WorkItem:
        """Get a single work item by ID."""
        project = self.project
        if not project:
            raise AdapterError("Project name required", "azure_devops")

        try:
            item = await self.client.get_work_item(project, int(item_id))
            return await self._to_canonical(item)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ItemNotFoundError(f"Work item {item_id} not found", "azure_devops")
            raise AdapterError(f"Failed to get work item: {e}", "azure_devops")

    async def create_work_item(self, item: WorkItemCreate) -> WorkItem:
        """Create a work item in Azure DevOps."""
        project = self.project
        if not project:
            raise AdapterError("Project name required", "azure_devops")

        ado_type = WORK_ITEM_TO_ADO.get(item.item_type, "Task")
        fields = self._from_canonical_create(item)

        result = await self.client.create_work_item(project, ado_type, fields)
        return await self._to_canonical(result)

    async def update_work_item(self, item_id: str, item: WorkItemUpdate) -> WorkItem:
        """Update a work item in Azure DevOps."""
        project = self.project
        if not project:
            raise AdapterError("Project name required", "azure_devops")

        fields = self._from_canonical_update(item)
        result = await self.client.update_work_item(project, int(item_id), fields)
        return await self._to_canonical(result)

    async def delete_work_item(self, item_id: str) -> bool:
        """Delete a work item from Azure DevOps."""
        project = self.project
        if not project:
            raise AdapterError("Project name required", "azure_devops")

        try:
            return await self.client.delete_work_item(project, int(item_id))
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return False
            raise AdapterError(f"Failed to delete work item: {e}", "azure_devops")

    async def _from_canonical(self, work_item: WorkItem | WorkItemCreate) -> dict[str, Any]:
        """Convert canonical WorkItem to Azure DevOps format."""
        if isinstance(work_item, WorkItemCreate):
            return self._from_canonical_create(work_item)
        # For existing WorkItem, return patch operations
        return [
            {"op": "replace", "path": "/fields/System.Title", "value": work_item.title},
            {"op": "replace", "path": "/fields/System.Description", "value": work_item.description or ""},
            {"op": "replace", "path": "/fields/System.Tags", "value": "; ".join(work_item.labels)},
        ]

    async def _to_canonical(self, item: dict[str, Any]) -> WorkItem:
        """Convert Azure DevOps work item to canonical WorkItem."""
        fields = item.get("fields", {})

        # Map work item type
        ado_type = fields.get("System.WorkItemType", "Task")
        item_type = ADO_TYPE_MAP.get(ado_type, WorkItemType.TASK)

        # Map status
        state = fields.get("System.State", "New")
        status = ADO_STATUS_MAP.get(state, WorkItemStatus.BACKLOG)

        # Get parent ID from relations
        parent_id = None
        relations = item.get("relations", [])
        for relation in relations:
            if relation.get("rel") == "System.LinkTypes.Hierarchy-Reverse":
                # Extract ID from URL
                url = relation.get("url", "")
                if "/" in url:
                    parent_id = url.split("/")[-1]
                break

        # Parse dates
        created_at = None
        if fields.get("System.CreatedDate"):
            created_at = datetime.fromisoformat(
                fields["System.CreatedDate"].replace("Z", "+00:00")
            )

        updated_at = None
        if fields.get("System.ChangedDate"):
            updated_at = datetime.fromisoformat(
                fields["System.ChangedDate"].replace("Z", "+00:00")
            )

        # Get tags as labels
        tags = fields.get("System.Tags", "")
        labels = [t.strip() for t in tags.split(";") if t.strip()] if tags else []

        return WorkItem(
            id=str(item["id"]),
            title=fields.get("System.Title", ""),
            description=fields.get("System.Description") or "",
            item_type=item_type,
            status=status,
            parent_id=parent_id,
            assignee=fields.get("System.AssignedTo", {}).get("displayName"),
            labels=labels,
            story_points=fields.get("Microsoft.VSTS.Scheduling.StoryPoints"),
            created_at=created_at or datetime.now(),
            updated_at=updated_at or datetime.now(),
            external_source="azure_devops",
            external_id=str(item["id"]),
            external_url=item.get("_links", {}).get("html", {}).get("href"),
            raw_data={
                "area_path": fields.get("System.AreaPath"),
                "iteration_path": fields.get("System.IterationPath"),
                "priority": fields.get("Microsoft.VSTS.Common.Priority"),
            },
        )

    def _from_canonical_create(self, item: WorkItemCreate) -> list[dict[str, Any]]:
        """Convert WorkItemCreate to Azure DevOps patch operations."""
        operations = [
            {
                "op": "add",
                "path": "/fields/System.Title",
                "value": item.title,
            }
        ]

        if item.description:
            operations.append({
                "op": "add",
                "path": "/fields/System.Description",
                "value": item.description,
            })

        if item.labels:
            operations.append({
                "op": "add",
                "path": "/fields/System.Tags",
                "value": "; ".join(item.labels),
            })

        if item.parent_id:
            operations.append({
                "op": "add",
                "path": "/relations/-",
                "value": {
                    "rel": "System.LinkTypes.Hierarchy-Reverse",
                    "url": f"{self.organization_url}/{self.project}/_apis/wit/workitems/{item.parent_id}",
                },
            })

        return operations

    def _from_canonical_update(self, item: WorkItemUpdate) -> list[dict[str, Any]]:
        """Convert WorkItemUpdate to Azure DevOps patch operations."""
        operations = []

        if item.title is not None:
            operations.append({
                "op": "replace",
                "path": "/fields/System.Title",
                "value": item.title,
            })

        if item.description is not None:
            operations.append({
                "op": "replace",
                "path": "/fields/System.Description",
                "value": item.description,
            })

        if item.status is not None:
            operations.append({
                "op": "replace",
                "path": "/fields/System.State",
                "value": item.status.value,
            })

        if item.labels is not None:
            operations.append({
                "op": "replace",
                "path": "/fields/System.Tags",
                "value": "; ".join(item.labels),
            })

        return operations

    async def close(self) -> None:
        """Close the adapter connection."""
        if self._client:
            await self._client.close()
            self._client = None
