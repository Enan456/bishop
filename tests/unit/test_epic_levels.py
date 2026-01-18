"""
Tests for Epic hierarchy levels.
"""

import pytest

from bishop.models.work_item import (
    EpicLevel,
    WorkItem,
    WorkItemType,
    WorkItemStatus,
)
from bishop.services.methodology_service import MethodologyService


class TestEpicLevel:
    """Tests for EpicLevel enum."""

    def test_level_values(self):
        """Test all level values exist."""
        assert EpicLevel.SYSTEM.value == "system"
        assert EpicLevel.FEATURE.value == "feature"
        assert EpicLevel.COMPONENT.value == "component"

    def test_hierarchy_order(self):
        """Test levels are returned in hierarchy order."""
        levels = EpicLevel.hierarchy_order()
        assert len(levels) == 3
        assert levels[0] == EpicLevel.SYSTEM  # Highest
        assert levels[1] == EpicLevel.FEATURE
        assert levels[2] == EpicLevel.COMPONENT  # Lowest

    def test_display_name(self):
        """Test display names are capitalized."""
        assert EpicLevel.SYSTEM.display_name == "System"
        assert EpicLevel.FEATURE.display_name == "Feature"
        assert EpicLevel.COMPONENT.display_name == "Component"


class TestWorkItemWithEpicLevel:
    """Tests for WorkItem with epic_level field."""

    def test_work_item_no_epic_level(self):
        """Test work item without epic level."""
        item = WorkItem(
            id="test-1",
            title="Test Task",
            item_type=WorkItemType.TASK,
        )

        assert item.epic_level is None

    def test_epic_with_system_level(self):
        """Test epic with SYSTEM level."""
        epic = WorkItem(
            id="epic-1",
            title="Authentication System",
            description="Complete auth system overhaul",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.SYSTEM,
        )

        assert epic.item_type == WorkItemType.EPIC
        assert epic.epic_level == EpicLevel.SYSTEM

    def test_epic_with_feature_level(self):
        """Test epic with FEATURE level."""
        epic = WorkItem(
            id="epic-2",
            title="OAuth Integration",
            description="Add OAuth providers",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.FEATURE,
        )

        assert epic.epic_level == EpicLevel.FEATURE

    def test_epic_with_component_level(self):
        """Test epic with COMPONENT level."""
        epic = WorkItem(
            id="epic-3",
            title="Login Component",
            description="Login form component",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.COMPONENT,
        )

        assert epic.epic_level == EpicLevel.COMPONENT

    def test_non_epic_with_level_allowed(self):
        """Test non-epic items can have epic_level set (flexible design)."""
        # The model allows this for flexibility
        item = WorkItem(
            id="task-1",
            title="Some Task",
            item_type=WorkItemType.TASK,
            epic_level=EpicLevel.FEATURE,
        )

        assert item.epic_level == EpicLevel.FEATURE


class TestMethodologyServiceEpicLevels:
    """Tests for MethodologyService epic level support."""

    def test_create_epic_default_level(self):
        """Test create_epic uses FEATURE as default level."""
        service = MethodologyService()
        epic = service.create_epic(
            title="Test Epic",
            description="Description",
        )

        assert epic.item_type == WorkItemType.EPIC
        assert epic.epic_level == EpicLevel.FEATURE

    def test_create_epic_with_level(self):
        """Test create_epic with specific level."""
        service = MethodologyService()
        epic = service.create_epic(
            title="System Epic",
            description="System-wide changes",
            level=EpicLevel.SYSTEM,
        )

        assert epic.epic_level == EpicLevel.SYSTEM

    def test_create_system_epic(self):
        """Test create_system_epic helper."""
        service = MethodologyService()
        epic = service.create_system_epic(
            title="Auth System Setup",
            description="Complete authentication system overhaul",
        )

        assert epic.item_type == WorkItemType.EPIC
        assert epic.epic_level == EpicLevel.SYSTEM
        assert "bishop-generated" in epic.labels

    def test_create_feature_epic(self):
        """Test create_feature_epic helper."""
        service = MethodologyService()
        epic = service.create_feature_epic(
            title="User Authentication",
            description="OAuth and password auth",
        )

        assert epic.epic_level == EpicLevel.FEATURE

    def test_create_component_epic(self):
        """Test create_component_epic helper."""
        service = MethodologyService()
        epic = service.create_component_epic(
            title="Login Form",
            description="Login form component",
        )

        assert epic.epic_level == EpicLevel.COMPONENT

    def test_epic_hierarchy_relationship(self):
        """Test creating hierarchical epics."""
        service = MethodologyService()

        # System level epic
        system_epic = service.create_system_epic(
            title="Auth System",
            description="Complete auth system",
        )

        # Feature level epic (child of system)
        feature_epic = WorkItem(
            id="feat-1",
            title="OAuth Feature",
            description="OAuth providers",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.FEATURE,
            parent_id=system_epic.id,
        )

        # Component level epic (child of feature)
        component_epic = WorkItem(
            id="comp-1",
            title="Google OAuth Button",
            description="Google login button",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.COMPONENT,
            parent_id=feature_epic.id,
        )

        # Verify hierarchy
        assert system_epic.epic_level == EpicLevel.SYSTEM
        assert feature_epic.parent_id == system_epic.id
        assert feature_epic.epic_level == EpicLevel.FEATURE
        assert component_epic.parent_id == feature_epic.id
        assert component_epic.epic_level == EpicLevel.COMPONENT


class TestEpicLevelUseCases:
    """Tests for real-world epic level use cases."""

    def test_system_level_example(self):
        """Test SYSTEM level for massive system pushes."""
        epic = WorkItem(
            id="sys-1",
            title="Database Migration to PostgreSQL",
            description="Complete database migration from MySQL to PostgreSQL",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.SYSTEM,
        )

        # System level for major infrastructure changes
        assert epic.epic_level == EpicLevel.SYSTEM
        assert epic.title == "Database Migration to PostgreSQL"

    def test_feature_level_example(self):
        """Test FEATURE level for specific features."""
        epic = WorkItem(
            id="feat-1",
            title="User Profile Management",
            description="Add user profile editing and settings",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.FEATURE,
        )

        # Feature level for end-to-end features
        assert epic.epic_level == EpicLevel.FEATURE

    def test_component_level_example(self):
        """Test COMPONENT level for focused component work."""
        epic = WorkItem(
            id="comp-1",
            title="Profile Avatar Upload",
            description="Avatar upload component with cropping",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.COMPONENT,
        )

        # Component level for specific UI components
        assert epic.epic_level == EpicLevel.COMPONENT
