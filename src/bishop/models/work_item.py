"""
Work Item Models

Canonical data models for work items (epics, features, stories, tasks).
These models serve as the translation layer between different PM systems.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, TYPE_CHECKING
from uuid import uuid4

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from bishop.services.code_review_service import CodeReviewInfo


class TaskPhase(str, Enum):
    """Phase of a task in the development lifecycle."""

    RESEARCH = "research"      # Investigation and analysis
    SCAFFOLD = "scaffold"      # Project structure setup
    BUILD = "build"            # Core implementation
    TEST = "test"              # Testing and validation
    INTEGRATE = "integrate"    # Integration and deployment

    @classmethod
    def ordered_phases(cls) -> list["TaskPhase"]:
        """Get phases in execution order."""
        return [cls.RESEARCH, cls.SCAFFOLD, cls.BUILD, cls.TEST, cls.INTEGRATE]

    @property
    def display_name(self) -> str:
        """Get human-readable display name."""
        return self.value.capitalize()


class EpicLevel(str, Enum):
    """Hierarchy level for epics."""

    SYSTEM = "system"        # System-wide changes (e.g., "Auth System Setup")
    FEATURE = "feature"      # Feature-level work (e.g., "User Authentication")
    COMPONENT = "component"  # Component-level work (e.g., "Login Form")

    @classmethod
    def hierarchy_order(cls) -> list["EpicLevel"]:
        """Get levels in hierarchy order (highest to lowest)."""
        return [cls.SYSTEM, cls.FEATURE, cls.COMPONENT]

    @property
    def display_name(self) -> str:
        """Get human-readable display name."""
        return self.value.capitalize()


class WorkItemType(str, Enum):
    """Types of work items in the Bishop system."""

    EPIC = "epic"
    FEATURE = "feature"
    STORY = "story"
    TASK = "task"
    BUG = "bug"
    CHORE = "chore"

    @classmethod
    def from_beads_type(cls, beads_type: str) -> "WorkItemType":
        """Convert Beads issue type to WorkItemType."""
        mapping = {
            "epic": cls.EPIC,
            "feature": cls.FEATURE,
            "task": cls.TASK,
            "bug": cls.BUG,
            "chore": cls.CHORE,
        }
        return mapping.get(beads_type.lower(), cls.TASK)

    def to_beads_type(self) -> str:
        """Convert WorkItemType to Beads issue type."""
        # Stories are stored as tasks in Beads with a label
        if self == WorkItemType.STORY:
            return "task"
        return self.value


class WorkItemStatus(str, Enum):
    """Status of a work item."""

    BACKLOG = "backlog"
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    BLOCKED = "blocked"
    DONE = "done"
    CANCELLED = "cancelled"

    @classmethod
    def from_beads_status(cls, beads_status: str) -> "WorkItemStatus":
        """Convert Beads status to WorkItemStatus."""
        mapping = {
            "open": cls.TODO,
            "in-progress": cls.IN_PROGRESS,
            "blocked": cls.BLOCKED,
            "closed": cls.DONE,
        }
        return mapping.get(beads_status.lower(), cls.BACKLOG)

    def to_beads_status(self) -> str:
        """Convert WorkItemStatus to Beads status."""
        mapping = {
            self.BACKLOG: "open",
            self.TODO: "open",
            self.IN_PROGRESS: "in-progress",
            self.IN_REVIEW: "in-progress",
            self.BLOCKED: "blocked",
            self.DONE: "closed",
            self.CANCELLED: "closed",
        }
        return mapping.get(self, "open")


class WorkItemPriority(str, Enum):
    """Priority levels for work items."""

    CRITICAL = "critical"  # P0 - Drop everything
    HIGH = "high"  # P1 - Next up
    MEDIUM = "medium"  # P2 - Normal priority
    LOW = "low"  # P3 - Nice to have

    @classmethod
    def from_beads_priority(cls, priority: int) -> "WorkItemPriority":
        """Convert Beads numeric priority (0-3) to WorkItemPriority."""
        mapping = {
            0: cls.CRITICAL,
            1: cls.HIGH,
            2: cls.MEDIUM,
            3: cls.LOW,
        }
        return mapping.get(priority, cls.MEDIUM)

    def to_beads_priority(self) -> int:
        """Convert WorkItemPriority to Beads numeric priority."""
        mapping = {
            self.CRITICAL: 0,
            self.HIGH: 1,
            self.MEDIUM: 2,
            self.LOW: 3,
        }
        return mapping.get(self, 2)


class Task(BaseModel):
    """
    A task with phase information.

    Tasks follow the Bishop methodology phases:
    Research → Scaffold → Build → Test → Integrate
    """

    id: str = Field(default_factory=lambda: str(uuid4())[:8], description="Unique task ID")
    name: str = Field(min_length=1, max_length=500, description="Task name")
    description: str = Field(default="", description="Task description")
    phase: TaskPhase = Field(default=TaskPhase.BUILD, description="Development phase")
    status: "WorkItemStatus" = Field(default=None, description="Task status")
    assignee: str | None = Field(default=None, description="Assigned user")
    estimated_hours: float | None = Field(
        default=None, ge=0, le=1000, description="Estimated hours to complete"
    )
    labels: list[str] = Field(default_factory=list, description="Task labels")
    completed_at: datetime | None = Field(default=None, description="Completion timestamp")

    def __init__(self, **data):
        # Set default status if not provided
        if data.get("status") is None:
            data["status"] = WorkItemStatus.TODO
        super().__init__(**data)

    @property
    def is_complete(self) -> bool:
        """Check if task is complete."""
        return self.status == WorkItemStatus.DONE

    @property
    def phase_prefix(self) -> str:
        """Get task name with phase prefix."""
        return f"[{self.phase.display_name}] {self.name}"

    def to_dict(self) -> dict[str, Any]:
        """Convert task to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "phase": self.phase.value,
            "status": self.status.value,
            "assignee": self.assignee,
            "estimated_hours": self.estimated_hours,
            "labels": self.labels,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class DefinitionOfDone(BaseModel):
    """
    Definition of Done checklist for a story.

    Following the Bishop methodology, every story has a DoD.
    """

    code_complete: bool = Field(default=False, description="Code complete and follows conventions")
    unit_tests: bool = Field(default=False, description="Unit tests written and passing (>80%)")
    integration_tests: bool = Field(default=False, description="Integration tests passing")
    documentation: bool = Field(default=False, description="Documentation updated")
    code_reviewed: bool = Field(default=False, description="Code reviewed and approved")
    merged: bool = Field(default=False, description="Merged to main branch")

    # CodeRabbit integration - track code review details
    # Using Any type to avoid circular import issues, actual type is CodeReviewInfo
    code_review_info: Any | None = Field(
        default=None,
        description="Code review details from CodeRabbit (CodeReviewInfo)"
    )

    @property
    def is_complete(self) -> bool:
        """Check if all DoD items are complete."""
        return all(
            [
                self.code_complete,
                self.unit_tests,
                self.integration_tests,
                self.documentation,
                self.code_reviewed,
                self.merged,
            ]
        )

    @property
    def completion_percentage(self) -> float:
        """Calculate completion percentage."""
        items = [
            self.code_complete,
            self.unit_tests,
            self.integration_tests,
            self.documentation,
            self.code_reviewed,
            self.merged,
        ]
        return sum(items) / len(items) * 100

    @property
    def has_coderabbit_review(self) -> bool:
        """Check if CodeRabbit review is attached."""
        return self.code_review_info is not None


class WorkItem(BaseModel):
    """
    Canonical work item model.

    This is the central data structure used for translation between
    different PM systems (Beads, GitHub, Jira, Azure DevOps).
    """

    # Core identification
    id: str = Field(description="Unique identifier (Beads hash-based ID)")
    title: str = Field(min_length=1, max_length=500, description="Work item title")
    description: str | None = Field(default=None, description="Detailed description")

    # Classification
    item_type: WorkItemType = Field(default=WorkItemType.TASK, description="Type of work item")
    status: WorkItemStatus = Field(default=WorkItemStatus.BACKLOG, description="Current status")
    priority: WorkItemPriority = Field(
        default=WorkItemPriority.MEDIUM, description="Priority level"
    )

    # Epic hierarchy level (only for EPIC type items)
    epic_level: EpicLevel | None = Field(
        default=None,
        description="Epic hierarchy level (SYSTEM > FEATURE > COMPONENT)"
    )

    # Estimation
    story_points: int | None = Field(
        default=None, ge=0, le=100, description="Story point estimate"
    )

    # Hierarchy (Composite pattern)
    parent_id: str | None = Field(default=None, description="Parent work item ID")
    children_ids: list[str] = Field(default_factory=list, description="Child work item IDs")

    # Story-specific fields (Bishop methodology)
    user_role: str | None = Field(
        default=None,
        description="User role for story format (developer, data scientist, user)",
    )
    acceptance_criteria: str | None = Field(
        default=None, description="Acceptance criteria for the story"
    )
    definition_of_done: DefinitionOfDone | None = Field(
        default=None, description="DoD checklist for stories"
    )

    # External system tracking
    external_id: str | None = Field(
        default=None, description="ID in external system (GitHub, Jira, etc)"
    )
    external_source: str | None = Field(
        default=None, description="Source system name (github, jira, azure_devops)"
    )
    external_url: str | None = Field(default=None, description="URL in external system")

    # Metadata
    labels: list[str] = Field(default_factory=list, description="Labels/tags")
    assignee: str | None = Field(default=None, description="Assigned user")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update")
    created_by: str | None = Field(default=None, description="Creator")

    # Design pattern reference (Bishop methodology)
    design_pattern: str | None = Field(
        default=None, description="refactoring.guru pattern reference"
    )

    # Research notes (Bishop methodology)
    research_notes: str | None = Field(
        default=None, description="Research findings before implementation"
    )

    # Linked commits
    commit_shas: list[str] = Field(default_factory=list, description="Linked commit SHAs")

    # Raw data from source system
    raw_data: dict[str, Any] | None = Field(
        default=None, description="Original data from source system"
    )

    def to_story_format(self) -> str:
        """
        Format work item as a user story.

        Returns:
            Formatted story string following Bishop methodology
        """
        role = self.user_role or "user"
        return f"As a {role},\nI want {self.title},\nSo that {self.description or '[benefit not specified]'}."

    def to_beads_dict(self) -> dict[str, Any]:
        """
        Convert to Beads-compatible dictionary.

        Returns:
            Dictionary suitable for Beads CLI/MCP
        """
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "type": self.item_type.to_beads_type(),
            "status": self.status.to_beads_status(),
            "priority": self.priority.to_beads_priority(),
            "parent": self.parent_id,
            "labels": self.labels,
            "assignee": self.assignee,
            "notes": self.research_notes,
        }

    @classmethod
    def from_beads_dict(cls, data: dict[str, Any]) -> "WorkItem":
        """
        Create WorkItem from Beads data.

        Args:
            data: Dictionary from Beads CLI/MCP

        Returns:
            WorkItem instance
        """
        # Handle Beads hierarchical IDs (bd-xxx.1.1)
        beads_id = data.get("id", "")
        parent_id = None
        if "." in beads_id:
            # Extract parent ID from hierarchical ID
            parts = beads_id.rsplit(".", 1)
            parent_id = parts[0]

        return cls(
            id=beads_id,
            title=data.get("title", ""),
            description=data.get("description"),
            item_type=WorkItemType.from_beads_type(data.get("type", "task")),
            status=WorkItemStatus.from_beads_status(data.get("status", "open")),
            priority=WorkItemPriority.from_beads_priority(data.get("priority", 2)),
            parent_id=parent_id,
            labels=data.get("labels", []),
            assignee=data.get("assignee"),
            research_notes=data.get("notes"),
            raw_data=data,
        )


class WorkItemCreate(BaseModel):
    """Schema for creating a new work item."""

    title: str = Field(min_length=1, max_length=500)
    description: str | None = None
    item_type: WorkItemType = WorkItemType.TASK
    priority: WorkItemPriority = WorkItemPriority.MEDIUM
    parent_id: str | None = None
    user_role: str | None = None
    acceptance_criteria: str | None = None
    labels: list[str] = Field(default_factory=list)
    assignee: str | None = None
    design_pattern: str | None = None


class WorkItemUpdate(BaseModel):
    """Schema for updating an existing work item."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = None
    status: WorkItemStatus | None = None
    priority: WorkItemPriority | None = None
    story_points: int | None = Field(default=None, ge=0, le=100)
    parent_id: str | None = None
    acceptance_criteria: str | None = None
    labels: list[str] | None = None
    assignee: str | None = None
    design_pattern: str | None = None
    research_notes: str | None = None
