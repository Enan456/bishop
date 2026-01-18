"""
Tests for Task phases system.
"""

import pytest
from datetime import datetime

from bishop.models.work_item import (
    TaskPhase,
    Task,
    WorkItemStatus,
)


class TestTaskPhase:
    """Tests for TaskPhase enum."""

    def test_phase_values(self):
        """Test all phase values exist."""
        assert TaskPhase.RESEARCH.value == "research"
        assert TaskPhase.SCAFFOLD.value == "scaffold"
        assert TaskPhase.BUILD.value == "build"
        assert TaskPhase.TEST.value == "test"
        assert TaskPhase.INTEGRATE.value == "integrate"

    def test_ordered_phases(self):
        """Test phases are returned in correct order."""
        phases = TaskPhase.ordered_phases()
        assert len(phases) == 5
        assert phases[0] == TaskPhase.RESEARCH
        assert phases[1] == TaskPhase.SCAFFOLD
        assert phases[2] == TaskPhase.BUILD
        assert phases[3] == TaskPhase.TEST
        assert phases[4] == TaskPhase.INTEGRATE

    def test_display_name(self):
        """Test display names are capitalized."""
        assert TaskPhase.RESEARCH.display_name == "Research"
        assert TaskPhase.SCAFFOLD.display_name == "Scaffold"
        assert TaskPhase.BUILD.display_name == "Build"
        assert TaskPhase.TEST.display_name == "Test"
        assert TaskPhase.INTEGRATE.display_name == "Integrate"


class TestTask:
    """Tests for Task model."""

    def test_task_creation_defaults(self):
        """Test task creation with defaults."""
        task = Task(name="Test task")

        assert task.name == "Test task"
        assert task.description == ""
        assert task.phase == TaskPhase.BUILD
        assert task.status == WorkItemStatus.TODO
        assert task.assignee is None
        assert task.estimated_hours is None
        assert task.labels == []
        assert task.completed_at is None
        assert task.id is not None

    def test_task_creation_with_phase(self):
        """Test task creation with specific phase."""
        task = Task(
            name="Research task",
            phase=TaskPhase.RESEARCH,
            description="Investigate options",
        )

        assert task.name == "Research task"
        assert task.phase == TaskPhase.RESEARCH
        assert task.description == "Investigate options"

    def test_task_creation_all_fields(self):
        """Test task creation with all fields."""
        task = Task(
            name="Complex task",
            description="Full description",
            phase=TaskPhase.BUILD,
            status=WorkItemStatus.IN_PROGRESS,
            assignee="developer@example.com",
            estimated_hours=8.0,
            labels=["feature", "priority"],
        )

        assert task.name == "Complex task"
        assert task.description == "Full description"
        assert task.phase == TaskPhase.BUILD
        assert task.status == WorkItemStatus.IN_PROGRESS
        assert task.assignee == "developer@example.com"
        assert task.estimated_hours == 8.0
        assert "feature" in task.labels
        assert "priority" in task.labels

    def test_is_complete_false(self):
        """Test is_complete returns False for non-done tasks."""
        task = Task(name="Incomplete task", status=WorkItemStatus.IN_PROGRESS)
        assert task.is_complete is False

    def test_is_complete_true(self):
        """Test is_complete returns True for done tasks."""
        task = Task(name="Complete task", status=WorkItemStatus.DONE)
        assert task.is_complete is True

    def test_phase_prefix(self):
        """Test phase_prefix property."""
        task = Task(name="My task", phase=TaskPhase.RESEARCH)
        assert task.phase_prefix == "[Research] My task"

        task2 = Task(name="Build feature", phase=TaskPhase.BUILD)
        assert task2.phase_prefix == "[Build] Build feature"

    def test_to_dict(self):
        """Test to_dict method."""
        task = Task(
            name="Test task",
            description="Description",
            phase=TaskPhase.TEST,
            status=WorkItemStatus.TODO,
            estimated_hours=4.0,
            labels=["testing"],
        )

        result = task.to_dict()

        assert result["name"] == "Test task"
        assert result["description"] == "Description"
        assert result["phase"] == "test"
        assert result["status"] == "todo"
        assert result["estimated_hours"] == 4.0
        assert result["labels"] == ["testing"]
        assert result["completed_at"] is None

    def test_to_dict_with_completed_at(self):
        """Test to_dict with completed_at timestamp."""
        completed_time = datetime(2024, 1, 15, 10, 0, 0)
        task = Task(
            name="Done task",
            status=WorkItemStatus.DONE,
            completed_at=completed_time,
        )

        result = task.to_dict()
        assert result["completed_at"] == "2024-01-15T10:00:00"

    def test_task_id_generation(self):
        """Test unique ID generation."""
        task1 = Task(name="Task 1")
        task2 = Task(name="Task 2")

        assert task1.id != task2.id
        assert len(task1.id) == 8
        assert len(task2.id) == 8

    def test_estimated_hours_validation(self):
        """Test estimated hours validation."""
        # Valid values
        task = Task(name="Task", estimated_hours=0)
        assert task.estimated_hours == 0

        task = Task(name="Task", estimated_hours=1000)
        assert task.estimated_hours == 1000

        # Invalid values should raise
        with pytest.raises(ValueError):
            Task(name="Task", estimated_hours=-1)

        with pytest.raises(ValueError):
            Task(name="Task", estimated_hours=1001)

    def test_name_validation(self):
        """Test name validation."""
        # Valid name
        task = Task(name="A")
        assert task.name == "A"

        # Empty name should raise
        with pytest.raises(ValueError):
            Task(name="")

    def test_all_phases_in_workflow(self):
        """Test creating tasks for all phases."""
        phases = TaskPhase.ordered_phases()
        tasks = []

        for phase in phases:
            task = Task(
                name=f"{phase.display_name} task",
                phase=phase,
            )
            tasks.append(task)

        assert len(tasks) == 5
        assert tasks[0].phase == TaskPhase.RESEARCH
        assert tasks[4].phase == TaskPhase.INTEGRATE
