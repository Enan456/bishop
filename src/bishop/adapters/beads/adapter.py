"""
Beads Adapter

Primary storage adapter using Beads as the persistence layer.
All work items are stored in Beads' git-backed JSONL format.
"""

from pathlib import Path
from typing import Any

from bishop.adapters.base import (
    AdapterError,
    BaseAdapter,
    ItemNotFoundError,
)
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


@AdapterRegistry.register("beads")
class BeadsAdapter(BaseAdapter):
    """
    Adapter for Beads - the primary storage layer.

    Beads is Steve Yegge's git-backed graph issue tracker designed
    for AI coding agents. It provides:
    - Git-backed persistence in .beads/issues.jsonl
    - Hash-based IDs preventing merge conflicts
    - Dependency graph for blocking relationships
    - Semantic summarization for context efficiency

    This adapter wraps the bd CLI to provide a Python interface.
    """

    def __init__(
        self,
        credentials: dict[str, Any] | None = None,
        working_dir: Path | None = None,
    ):
        """
        Initialize Beads adapter.

        Args:
            credentials: Not used for Beads (local storage)
            working_dir: Working directory containing .beads
        """
        super().__init__(credentials)
        self.working_dir = working_dir or Path.cwd()
        self._cli: BeadsCLI | None = None

    @property
    def source_name(self) -> str:
        """Return adapter identifier."""
        return "beads"

    @property
    def cli(self) -> BeadsCLI:
        """Get CLI wrapper instance."""
        if self._cli is None:
            self._cli = BeadsCLI(self.working_dir)
        return self._cli

    async def _initialize_client(self) -> None:
        """Initialize Beads CLI wrapper."""
        self._cli = BeadsCLI(self.working_dir)

        # Check if Beads is initialized
        if not await self._cli.is_initialized():
            # Auto-initialize if not present
            await self._cli.init()

    async def _to_canonical(self, native_item: dict[str, Any]) -> WorkItem:
        """Convert Beads issue to canonical WorkItem."""
        return WorkItem.from_beads_dict(native_item)

    async def _from_canonical(self, work_item: WorkItem | WorkItemCreate) -> dict[str, Any]:
        """Convert canonical WorkItem to Beads format."""
        if isinstance(work_item, WorkItem):
            return work_item.to_beads_dict()

        # Handle WorkItemCreate
        return {
            "title": work_item.title,
            "description": work_item.description,
            "type": work_item.item_type.to_beads_type(),
            "priority": work_item.priority.to_beads_priority(),
            "parent": work_item.parent_id,
            "labels": work_item.labels,
            "assignee": work_item.assignee,
        }

    async def test_connection(self) -> bool:
        """Test Beads CLI availability."""
        try:
            await self.cli.version()
            return await self.cli.is_initialized()
        except (BeadsCLIError, FileNotFoundError):
            return False

    async def get_projects(self) -> list[dict[str, Any]]:
        """
        Get project information.

        For Beads, this returns the current project stats.
        Beads doesn't have multiple projects - it's per-directory.
        """
        await self.ensure_connected()
        try:
            stats = await self.cli.stats()
            return [
                {
                    "id": str(self.working_dir),
                    "name": self.working_dir.name,
                    "path": str(self.working_dir),
                    "stats": stats,
                }
            ]
        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)

    async def get_work_item(self, item_id: str) -> WorkItem:
        """Get a single work item by ID."""
        await self.ensure_connected()
        try:
            data = await self.cli.show(item_id)
            return await self._to_canonical(data)
        except BeadsCLIError as e:
            if "not found" in str(e).lower():
                raise ItemNotFoundError(
                    f"Work item not found: {item_id}",
                    self.source_name,
                    {"item_id": item_id},
                )
            raise AdapterError(str(e), self.source_name)

    async def get_work_items(
        self,
        project_id: str | None = None,
        item_type: str | None = None,
        status: str | None = None,
        parent_id: str | None = None,
    ) -> list[WorkItem]:
        """Get work items with optional filtering."""
        await self.ensure_connected()
        try:
            # Map status to Beads format
            beads_status = None
            if status:
                status_enum = WorkItemStatus(status)
                beads_status = status_enum.to_beads_status()

            # Get items from Beads
            items = await self.cli.list(
                status=beads_status,
                issue_type=item_type,
            )

            # Convert to canonical format
            work_items = [await self._to_canonical(item) for item in items]

            # Filter by parent if specified
            if parent_id:
                work_items = [w for w in work_items if w.parent_id == parent_id]

            return work_items

        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)

    async def create_work_item(self, work_item: WorkItemCreate) -> WorkItem:
        """Create a new work item in Beads."""
        await self.ensure_connected()
        try:
            # Convert item type for Beads
            beads_type = work_item.item_type.to_beads_type()

            # Build labels including story marker if needed
            labels = list(work_item.labels)
            if work_item.item_type == WorkItemType.STORY:
                labels.append("story")
            if work_item.user_role:
                labels.append(f"role:{work_item.user_role}")

            # Create in Beads
            result = await self.cli.create(
                title=work_item.title,
                priority=work_item.priority.to_beads_priority(),
                issue_type=beads_type,
                description=work_item.description,
                parent=work_item.parent_id,
                labels=labels if labels else None,
                assignee=work_item.assignee,
            )

            # Get the created item
            item_id = result.get("id")
            if item_id:
                return await self.get_work_item(item_id)

            # If no ID returned, try to find by title
            items = await self.cli.list()
            for item in items:
                if item.get("title") == work_item.title:
                    return await self._to_canonical(item)

            raise AdapterError("Failed to retrieve created item", self.source_name)

        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)

    async def update_work_item(self, item_id: str, updates: WorkItemUpdate) -> WorkItem:
        """Update an existing work item."""
        await self.ensure_connected()
        try:
            # Build update args
            kwargs: dict[str, Any] = {}

            if updates.title:
                kwargs["title"] = updates.title
            if updates.description:
                kwargs["description"] = updates.description
            if updates.status:
                kwargs["status"] = updates.status.to_beads_status()
            if updates.priority:
                kwargs["priority"] = updates.priority.to_beads_priority()
            if updates.assignee:
                kwargs["assignee"] = updates.assignee
            if updates.research_notes:
                kwargs["notes"] = updates.research_notes

            await self.cli.update(item_id, **kwargs)
            return await self.get_work_item(item_id)

        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)

    async def delete_work_item(self, item_id: str) -> bool:
        """Delete a work item."""
        await self.ensure_connected()
        try:
            return await self.cli.delete(item_id)
        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)

    async def get_ready_items(self) -> list[WorkItem]:
        """Get work items ready to work on (no blockers)."""
        await self.ensure_connected()
        try:
            items = await self.cli.ready()
            return [await self._to_canonical(item) for item in items]
        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)

    async def add_dependency(
        self,
        child_id: str,
        parent_id: str,
        dependency_type: str = "blocks",
    ) -> bool:
        """Add a dependency between work items."""
        await self.ensure_connected()
        try:
            await self.cli.dep_add(child_id, parent_id, dependency_type)
            return True
        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)

    async def remove_dependency(self, child_id: str, parent_id: str) -> bool:
        """Remove a dependency between work items."""
        await self.ensure_connected()
        try:
            await self.cli.dep_remove(child_id, parent_id)
            return True
        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)

    # =========================================================================
    # Bishop Methodology Helpers
    # =========================================================================

    async def create_epic_with_stories(
        self,
        epic_title: str,
        epic_description: str | None,
        stories: list[dict[str, Any]],
    ) -> tuple[WorkItem, list[WorkItem]]:
        """
        Create an epic with its child stories.

        Follows Bishop methodology for structured work items.

        Args:
            epic_title: Epic title
            epic_description: Epic description
            stories: List of story definitions with title, description, user_role

        Returns:
            Tuple of (epic, list of stories)
        """
        # Create the epic
        epic = await self.create_work_item(
            WorkItemCreate(
                title=epic_title,
                description=epic_description,
                item_type=WorkItemType.EPIC,
                priority=WorkItemPriority.HIGH,
            )
        )

        # Create stories under the epic
        created_stories = []
        for story_data in stories:
            story = await self.create_work_item(
                WorkItemCreate(
                    title=story_data["title"],
                    description=story_data.get("description"),
                    item_type=WorkItemType.STORY,
                    priority=WorkItemPriority.MEDIUM,
                    parent_id=epic.id,
                    user_role=story_data.get("user_role", "developer"),
                    acceptance_criteria=story_data.get("acceptance_criteria"),
                )
            )
            created_stories.append(story)

        return epic, created_stories

    async def get_statistics(self) -> dict[str, Any]:
        """Get project statistics from Beads."""
        await self.ensure_connected()
        try:
            return await self.cli.stats()
        except BeadsCLIError as e:
            raise AdapterError(str(e), self.source_name)
