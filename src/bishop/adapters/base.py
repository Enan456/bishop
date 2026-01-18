"""
Base Adapter Interface

Abstract interfaces and base classes for PM tool adapters.
Implements the Adapter pattern from refactoring.guru for pluggable integrations.
"""

from abc import ABC, abstractmethod
from typing import Any, Protocol, runtime_checkable

from bishop.models.work_item import WorkItem, WorkItemCreate, WorkItemUpdate


@runtime_checkable
class PMToolAdapter(Protocol):
    """
    Protocol defining the interface for PM tool adapters.

    All PM tool adapters (Beads, GitHub, Jira, Azure DevOps) must implement
    this interface to ensure consistent behavior across integrations.

    This follows the Adapter pattern from refactoring.guru:
    https://refactoring.guru/design-patterns/adapter
    """

    @property
    def source_name(self) -> str:
        """
        Return the unique identifier for this PM tool.

        Returns:
            str: Tool identifier (e.g., "beads", "github", "jira")
        """
        ...

    @property
    def is_connected(self) -> bool:
        """
        Check if adapter is currently connected.

        Returns:
            bool: True if connected and ready for operations
        """
        ...

    async def connect(self) -> bool:
        """
        Establish connection to the PM tool.

        Returns:
            bool: True if connection successful
        """
        ...

    async def disconnect(self) -> None:
        """
        Close connection to the PM tool.
        """
        ...

    async def test_connection(self) -> bool:
        """
        Test connectivity to the PM tool.

        Returns:
            bool: True if connection is valid
        """
        ...

    async def get_projects(self) -> list[dict[str, Any]]:
        """
        Retrieve all accessible projects from the PM tool.

        Returns:
            list: List of project dictionaries
        """
        ...

    async def get_work_item(self, item_id: str) -> WorkItem:
        """
        Retrieve a single work item by ID.

        Args:
            item_id: Work item identifier

        Returns:
            WorkItem: Canonical work item
        """
        ...

    async def get_work_items(
        self,
        project_id: str | None = None,
        item_type: str | None = None,
        status: str | None = None,
        parent_id: str | None = None,
    ) -> list[WorkItem]:
        """
        Retrieve work items with optional filtering.

        Args:
            project_id: Filter by project
            item_type: Filter by type (epic, story, task, etc)
            status: Filter by status
            parent_id: Filter by parent work item

        Returns:
            list: List of canonical work items
        """
        ...

    async def create_work_item(self, work_item: WorkItemCreate) -> WorkItem:
        """
        Create a new work item in the PM tool.

        Args:
            work_item: Work item creation data

        Returns:
            WorkItem: Created work item with assigned ID
        """
        ...

    async def update_work_item(self, item_id: str, updates: WorkItemUpdate) -> WorkItem:
        """
        Update an existing work item.

        Args:
            item_id: Work item identifier
            updates: Fields to update

        Returns:
            WorkItem: Updated work item
        """
        ...

    async def delete_work_item(self, item_id: str) -> bool:
        """
        Delete a work item from the PM tool.

        Args:
            item_id: Work item identifier

        Returns:
            bool: True if deletion successful
        """
        ...

    async def get_ready_items(self) -> list[WorkItem]:
        """
        Get work items that are ready to work on (no blockers).

        This is particularly useful with Beads' `bd ready` functionality.

        Returns:
            list: List of unblocked work items
        """
        ...

    async def add_dependency(
        self,
        child_id: str,
        parent_id: str,
        dependency_type: str = "blocks",
    ) -> bool:
        """
        Add a dependency relationship between work items.

        Args:
            child_id: Child/blocked work item
            parent_id: Parent/blocking work item
            dependency_type: Type of dependency (blocks, related, parent-child)

        Returns:
            bool: True if dependency added
        """
        ...


class BaseAdapter(ABC):
    """
    Abstract base class providing common functionality for PM tool adapters.

    Implements the Template Method pattern for common operations while
    allowing subclasses to define specific implementations.

    Subclasses must implement:
    - source_name property
    - _initialize_client()
    - _to_canonical()
    - _from_canonical()
    """

    def __init__(self, credentials: dict[str, Any] | None = None):
        """
        Initialize adapter with optional credentials.

        Args:
            credentials: Authentication credentials for the PM tool
        """
        self._credentials = credentials or {}
        self._client: Any = None
        self._connected = False

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the unique identifier for this PM tool."""
        pass

    @property
    def is_connected(self) -> bool:
        """Check if adapter is currently connected."""
        return self._connected

    @abstractmethod
    async def _initialize_client(self) -> None:
        """
        Initialize the API client for the PM tool.

        Subclasses implement this to set up their specific client.
        """
        pass

    @abstractmethod
    async def _to_canonical(self, native_item: dict[str, Any]) -> WorkItem:
        """
        Convert a native PM tool item to canonical WorkItem format.

        Args:
            native_item: Item in PM tool's native format

        Returns:
            WorkItem: Canonical work item
        """
        pass

    @abstractmethod
    async def _from_canonical(self, work_item: WorkItem | WorkItemCreate) -> dict[str, Any]:
        """
        Convert a canonical WorkItem to native PM tool format.

        Args:
            work_item: Canonical work item

        Returns:
            dict: Item in PM tool's native format
        """
        pass

    async def connect(self) -> bool:
        """
        Establish connection to the PM tool.

        Returns:
            bool: True if connection successful
        """
        try:
            await self._initialize_client()
            self._connected = await self.test_connection()
            return self._connected
        except Exception:
            self._connected = False
            raise

    async def disconnect(self) -> None:
        """Close connection to the PM tool."""
        self._client = None
        self._connected = False

    async def ensure_connected(self) -> None:
        """
        Ensure the adapter is connected before operations.

        Raises:
            RuntimeError: If not connected
        """
        if not self._connected:
            connected = await self.connect()
            if not connected:
                raise RuntimeError(f"Failed to connect to {self.source_name}")


class AdapterError(Exception):
    """Base exception for adapter errors."""

    def __init__(self, message: str, adapter_name: str, details: dict[str, Any] | None = None):
        self.message = message
        self.adapter_name = adapter_name
        self.details = details or {}
        super().__init__(f"[{adapter_name}] {message}")


class ConnectionError(AdapterError):
    """Raised when connection to PM tool fails."""

    pass


class ItemNotFoundError(AdapterError):
    """Raised when a work item is not found."""

    pass


class ValidationError(AdapterError):
    """Raised when validation fails."""

    pass


class AuthenticationError(AdapterError):
    """Raised when authentication fails."""

    pass
