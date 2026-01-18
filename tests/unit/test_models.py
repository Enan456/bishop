"""
Tests for Bishop data models.
"""

import pytest
from datetime import datetime

from bishop.models.work_item import (
    DefinitionOfDone,
    WorkItem,
    WorkItemCreate,
    WorkItemPriority,
    WorkItemStatus,
    WorkItemType,
    WorkItemUpdate,
)


class TestWorkItemType:
    """Tests for WorkItemType enum."""

    def test_from_beads_type_mapping(self):
        """Test conversion from Beads type strings."""
        assert WorkItemType.from_beads_type("epic") == WorkItemType.EPIC
        assert WorkItemType.from_beads_type("feature") == WorkItemType.FEATURE
        assert WorkItemType.from_beads_type("task") == WorkItemType.TASK
        assert WorkItemType.from_beads_type("bug") == WorkItemType.BUG
        assert WorkItemType.from_beads_type("chore") == WorkItemType.CHORE
        # Unknown types default to TASK
        assert WorkItemType.from_beads_type("unknown") == WorkItemType.TASK

    def test_to_beads_type(self):
        """Test conversion to Beads type strings."""
        assert WorkItemType.EPIC.to_beads_type() == "epic"
        assert WorkItemType.FEATURE.to_beads_type() == "feature"
        assert WorkItemType.TASK.to_beads_type() == "task"
        # Stories are stored as tasks in Beads
        assert WorkItemType.STORY.to_beads_type() == "task"


class TestWorkItemStatus:
    """Tests for WorkItemStatus enum."""

    def test_from_beads_status_mapping(self):
        """Test conversion from Beads status strings."""
        assert WorkItemStatus.from_beads_status("open") == WorkItemStatus.TODO
        assert WorkItemStatus.from_beads_status("in-progress") == WorkItemStatus.IN_PROGRESS
        assert WorkItemStatus.from_beads_status("blocked") == WorkItemStatus.BLOCKED
        assert WorkItemStatus.from_beads_status("closed") == WorkItemStatus.DONE
        # Unknown statuses default to BACKLOG
        assert WorkItemStatus.from_beads_status("unknown") == WorkItemStatus.BACKLOG

    def test_to_beads_status(self):
        """Test conversion to Beads status strings."""
        assert WorkItemStatus.TODO.to_beads_status() == "open"
        assert WorkItemStatus.IN_PROGRESS.to_beads_status() == "in-progress"
        assert WorkItemStatus.BLOCKED.to_beads_status() == "blocked"
        assert WorkItemStatus.DONE.to_beads_status() == "closed"


class TestWorkItemPriority:
    """Tests for WorkItemPriority enum."""

    def test_from_beads_priority_mapping(self):
        """Test conversion from Beads numeric priority."""
        assert WorkItemPriority.from_beads_priority(0) == WorkItemPriority.CRITICAL
        assert WorkItemPriority.from_beads_priority(1) == WorkItemPriority.HIGH
        assert WorkItemPriority.from_beads_priority(2) == WorkItemPriority.MEDIUM
        assert WorkItemPriority.from_beads_priority(3) == WorkItemPriority.LOW
        # Out of range defaults to MEDIUM
        assert WorkItemPriority.from_beads_priority(99) == WorkItemPriority.MEDIUM

    def test_to_beads_priority(self):
        """Test conversion to Beads numeric priority."""
        assert WorkItemPriority.CRITICAL.to_beads_priority() == 0
        assert WorkItemPriority.HIGH.to_beads_priority() == 1
        assert WorkItemPriority.MEDIUM.to_beads_priority() == 2
        assert WorkItemPriority.LOW.to_beads_priority() == 3


class TestDefinitionOfDone:
    """Tests for DefinitionOfDone model."""

    def test_default_values(self):
        """Test default DoD values are all False."""
        dod = DefinitionOfDone()
        assert not dod.code_complete
        assert not dod.unit_tests
        assert not dod.integration_tests
        assert not dod.documentation
        assert not dod.code_reviewed
        assert not dod.merged

    def test_is_complete_all_false(self):
        """Test is_complete when nothing is done."""
        dod = DefinitionOfDone()
        assert not dod.is_complete

    def test_is_complete_all_true(self):
        """Test is_complete when everything is done."""
        dod = DefinitionOfDone(
            code_complete=True,
            unit_tests=True,
            integration_tests=True,
            documentation=True,
            code_reviewed=True,
            merged=True,
        )
        assert dod.is_complete

    def test_is_complete_partial(self):
        """Test is_complete with partial completion."""
        dod = DefinitionOfDone(code_complete=True, unit_tests=True)
        assert not dod.is_complete

    def test_completion_percentage_zero(self):
        """Test completion percentage at 0%."""
        dod = DefinitionOfDone()
        assert dod.completion_percentage == 0.0

    def test_completion_percentage_fifty(self):
        """Test completion percentage at 50%."""
        dod = DefinitionOfDone(
            code_complete=True,
            unit_tests=True,
            integration_tests=True,
        )
        assert dod.completion_percentage == 50.0

    def test_completion_percentage_hundred(self):
        """Test completion percentage at 100%."""
        dod = DefinitionOfDone(
            code_complete=True,
            unit_tests=True,
            integration_tests=True,
            documentation=True,
            code_reviewed=True,
            merged=True,
        )
        assert dod.completion_percentage == 100.0


class TestWorkItem:
    """Tests for WorkItem model."""

    def test_create_minimal(self):
        """Test creating a work item with minimal data."""
        item = WorkItem(id="bd-test", title="Test Item")
        assert item.id == "bd-test"
        assert item.title == "Test Item"
        assert item.item_type == WorkItemType.TASK
        assert item.status == WorkItemStatus.BACKLOG
        assert item.priority == WorkItemPriority.MEDIUM

    def test_create_full(self, sample_work_item_data):
        """Test creating a work item with full data."""
        item = WorkItem.from_beads_dict(sample_work_item_data)
        assert item.id == "bd-a1b2"
        assert item.title == "Implement user authentication"
        assert item.item_type == WorkItemType.EPIC
        assert item.status == WorkItemStatus.TODO
        assert item.priority == WorkItemPriority.HIGH
        assert "auth" in item.labels

    def test_parent_id_extraction(self, sample_story_data):
        """Test that parent ID is extracted from hierarchical Beads ID."""
        item = WorkItem.from_beads_dict(sample_story_data)
        assert item.id == "bd-a1b2.1"
        assert item.parent_id == "bd-a1b2"

    def test_to_story_format(self):
        """Test story format generation."""
        item = WorkItem(
            id="bd-test",
            title="create a login form",
            description="allow users to authenticate",
            user_role="developer",
        )
        story = item.to_story_format()
        assert "As a developer" in story
        assert "I want create a login form" in story
        assert "So that allow users to authenticate" in story

    def test_to_beads_dict(self, sample_work_item_data):
        """Test conversion to Beads dictionary format."""
        item = WorkItem.from_beads_dict(sample_work_item_data)
        beads_dict = item.to_beads_dict()

        assert beads_dict["id"] == "bd-a1b2"
        assert beads_dict["title"] == "Implement user authentication"
        assert beads_dict["type"] == "epic"
        assert beads_dict["status"] == "open"
        assert beads_dict["priority"] == 1


class TestWorkItemCreate:
    """Tests for WorkItemCreate schema."""

    def test_create_minimal(self):
        """Test creating with minimal fields."""
        create = WorkItemCreate(title="New Task")
        assert create.title == "New Task"
        assert create.item_type == WorkItemType.TASK
        assert create.priority == WorkItemPriority.MEDIUM

    def test_create_story(self):
        """Test creating a story with Bishop methodology fields."""
        create = WorkItemCreate(
            title="Implement OAuth",
            description="Add OAuth2 support",
            item_type=WorkItemType.STORY,
            user_role="developer",
            acceptance_criteria="Can login with Google",
        )
        assert create.item_type == WorkItemType.STORY
        assert create.user_role == "developer"
        assert create.acceptance_criteria == "Can login with Google"

    def test_title_validation(self):
        """Test title length validation."""
        # Empty title should fail
        with pytest.raises(ValueError):
            WorkItemCreate(title="")

        # Long title is OK (up to 500 chars)
        long_title = "A" * 500
        create = WorkItemCreate(title=long_title)
        assert len(create.title) == 500


class TestWorkItemUpdate:
    """Tests for WorkItemUpdate schema."""

    def test_update_partial(self):
        """Test partial update with only some fields."""
        update = WorkItemUpdate(status=WorkItemStatus.IN_PROGRESS)
        assert update.status == WorkItemStatus.IN_PROGRESS
        assert update.title is None
        assert update.description is None

    def test_update_priority(self):
        """Test updating priority."""
        update = WorkItemUpdate(priority=WorkItemPriority.CRITICAL)
        assert update.priority == WorkItemPriority.CRITICAL

    def test_update_story_points(self):
        """Test story points validation."""
        update = WorkItemUpdate(story_points=5)
        assert update.story_points == 5

        # Out of range should fail
        with pytest.raises(ValueError):
            WorkItemUpdate(story_points=-1)

        with pytest.raises(ValueError):
            WorkItemUpdate(story_points=101)
