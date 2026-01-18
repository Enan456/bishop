"""Bishop data models."""

from bishop.models.work_item import (
    WorkItem,
    WorkItemCreate,
    WorkItemUpdate,
    WorkItemPriority,
    WorkItemStatus,
    WorkItemType,
    TaskPhase,
    Task,
    EpicLevel,
    DefinitionOfDone,
)

from bishop.models.tags import (
    TagCategory,
    DomainTag,
    EffortTag,
    Tag,
    TagSet,
)

from bishop.models.workspace import (
    ProjectStatus,
    ProjectType,
    Project,
    Workspace,
    GitHubStory,
    GitHubEpic,
)

__all__ = [
    # Work Item Core
    "WorkItem",
    "WorkItemCreate",
    "WorkItemUpdate",
    "WorkItemType",
    "WorkItemStatus",
    "WorkItemPriority",
    # Task System
    "TaskPhase",
    "Task",
    # Epic Hierarchy
    "EpicLevel",
    # Definition of Done
    "DefinitionOfDone",
    # Tags System
    "TagCategory",
    "DomainTag",
    "EffortTag",
    "Tag",
    "TagSet",
    # Workspace System
    "ProjectStatus",
    "ProjectType",
    "Project",
    "Workspace",
    "GitHubStory",
    "GitHubEpic",
]
