"""
Workflow Card Component

Displays GitHub Actions workflow status and controls.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Callable

from nicegui import ui


class WorkflowStatus(str, Enum):
    """GitHub Actions workflow status."""

    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    IDLE = "idle"


@dataclass
class WorkflowRun:
    """Represents a workflow run."""

    id: str
    name: str
    status: WorkflowStatus
    conclusion: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    url: str | None = None

    @property
    def display_status(self) -> str:
        """Get display-friendly status."""
        if self.status == WorkflowStatus.COMPLETED:
            return self.conclusion or "completed"
        return self.status.value.replace("_", " ").title()

    @property
    def is_success(self) -> bool:
        """Check if workflow succeeded."""
        return self.status == WorkflowStatus.COMPLETED and self.conclusion == "success"

    @property
    def is_running(self) -> bool:
        """Check if workflow is running."""
        return self.status in (WorkflowStatus.QUEUED, WorkflowStatus.IN_PROGRESS)

    @property
    def last_run_ago(self) -> str:
        """Get human-readable last run time."""
        if not self.started_at:
            return "Never"

        delta = datetime.now() - self.started_at
        if delta.days > 0:
            return f"{delta.days}d ago"
        hours = delta.seconds // 3600
        if hours > 0:
            return f"{hours}h ago"
        minutes = delta.seconds // 60
        if minutes > 0:
            return f"{minutes}m ago"
        return "just now"


class WorkflowCard:
    """
    Card component for GitHub Actions workflow.

    Features:
    - Status indicator
    - Last run time
    - Trigger/View actions
    - Real-time updates
    """

    # Status color mapping
    STATUS_COLORS = {
        WorkflowStatus.COMPLETED: "positive",
        WorkflowStatus.IN_PROGRESS: "info",
        WorkflowStatus.QUEUED: "info",
        WorkflowStatus.FAILED: "negative",
        WorkflowStatus.CANCELLED: "warning",
        WorkflowStatus.IDLE: "grey",
    }

    # Status icon mapping
    STATUS_ICONS = {
        WorkflowStatus.COMPLETED: "check_circle",
        WorkflowStatus.IN_PROGRESS: "sync",
        WorkflowStatus.QUEUED: "schedule",
        WorkflowStatus.FAILED: "error",
        WorkflowStatus.CANCELLED: "cancel",
        WorkflowStatus.IDLE: "schedule",
    }

    def __init__(
        self,
        workflow: WorkflowRun,
        on_trigger: Callable[[str], None] | None = None,
        on_view: Callable[[str], None] | None = None,
    ):
        """
        Initialize workflow card.

        Args:
            workflow: Workflow run data
            on_trigger: Callback to trigger workflow
            on_view: Callback to view workflow details
        """
        self.workflow = workflow
        self.on_trigger = on_trigger
        self.on_view = on_view
        self._card: ui.card | None = None

    def update(self, workflow: WorkflowRun) -> None:
        """Update workflow data and refresh display."""
        self.workflow = workflow
        # Would need to refresh the card here

    def _get_status_color(self) -> str:
        """Get color for current status."""
        if self.workflow.is_success:
            return "positive"
        return self.STATUS_COLORS.get(self.workflow.status, "grey")

    def _get_status_icon(self) -> str:
        """Get icon for current status."""
        if self.workflow.is_success:
            return "check_circle"
        if self.workflow.conclusion == "failure":
            return "error"
        return self.STATUS_ICONS.get(self.workflow.status, "schedule")

    def build(self) -> "WorkflowCard":
        """Build and render the workflow card."""
        status_color = self._get_status_color()
        status_icon = self._get_status_icon()

        with ui.card().classes("p-3") as card:
            self._card = card

            # Header with name
            with ui.row().classes("items-center gap-2"):
                ui.icon("play_circle", color="primary")
                ui.label(self.workflow.name).classes("font-medium")

            # Status row
            with ui.row().classes("items-center gap-1 mt-2"):
                ui.icon(status_icon, color=status_color).classes("text-sm")
                ui.label(f"Status: {self.workflow.display_status}").classes("text-sm")

            # Last run time
            ui.label(f"Last: {self.workflow.last_run_ago}").classes(
                "text-xs text-gray-500 mt-1"
            )

            # Action buttons
            with ui.row().classes("gap-1 mt-2"):
                ui.button(
                    "Trigger",
                    on_click=lambda: self._handle_trigger(),
                ).props("dense outline size=sm")
                ui.button(
                    "View",
                    on_click=lambda: self._handle_view(),
                ).props("dense outline size=sm")

        return self

    def _handle_trigger(self) -> None:
        """Handle trigger button click."""
        if self.on_trigger:
            self.on_trigger(self.workflow.id)

    def _handle_view(self) -> None:
        """Handle view button click."""
        if self.on_view:
            self.on_view(self.workflow.id)


class WorkflowList:
    """
    List of workflow cards.

    Features:
    - Multiple workflows
    - Status filtering
    - Refresh all
    """

    def __init__(
        self,
        on_trigger: Callable[[str], None] | None = None,
        on_view: Callable[[str], None] | None = None,
        on_create: Callable[[], None] | None = None,
    ):
        """
        Initialize workflow list.

        Args:
            on_trigger: Callback to trigger workflow
            on_view: Callback to view workflow
            on_create: Callback to create new workflow
        """
        self.on_trigger = on_trigger
        self.on_view = on_view
        self.on_create = on_create
        self._workflows: list[WorkflowRun] = []
        self._container: ui.row | None = None

    def set_workflows(self, workflows: list[WorkflowRun]) -> None:
        """Set workflows to display."""
        self._workflows = workflows
        self._refresh()

    def _refresh(self) -> None:
        """Refresh the display."""
        if self._container:
            self._container.clear()
            with self._container:
                for workflow in self._workflows:
                    WorkflowCard(
                        workflow,
                        on_trigger=self.on_trigger,
                        on_view=self.on_view,
                    ).build()

    def build(self) -> "WorkflowList":
        """Build and render the workflow list."""
        with ui.row().classes("gap-4") as container:
            self._container = container
            for workflow in self._workflows:
                WorkflowCard(
                    workflow,
                    on_trigger=self.on_trigger,
                    on_view=self.on_view,
                ).build()

        if self.on_create:
            ui.button(
                "+ Create Workflow",
                icon="add",
                on_click=self.on_create,
            ).classes("mt-4")

        return self


def create_workflow_card(
    name: str,
    status: str = "idle",
    last_run: str | None = None,
    on_trigger: Callable[[str], None] | None = None,
    on_view: Callable[[str], None] | None = None,
) -> WorkflowCard:
    """
    Create a workflow card component.

    Args:
        name: Workflow name
        status: Status string
        last_run: Last run description
        on_trigger: Trigger callback
        on_view: View callback

    Returns:
        WorkflowCard instance
    """
    workflow = WorkflowRun(
        id=name.lower().replace(" ", "-"),
        name=name,
        status=WorkflowStatus(status.lower()) if status else WorkflowStatus.IDLE,
        started_at=datetime.now() if last_run else None,
    )
    return WorkflowCard(workflow, on_trigger=on_trigger, on_view=on_view).build()
