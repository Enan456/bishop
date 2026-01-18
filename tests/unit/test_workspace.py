"""
Tests for workspace and multi-project management.
"""

import json
import tempfile
from pathlib import Path

import pytest

from bishop.models.workspace import (
    GitHubEpic,
    GitHubStory,
    Project,
    ProjectStatus,
    ProjectType,
    Workspace,
)
from bishop.models.work_item import EpicLevel, WorkItem, WorkItemType
from bishop.services.methodology_service import (
    ComplexityLevel,
    StoryRole,
    UserStory,
)
from bishop.services.workspace_service import WorkspaceService


class TestProjectType:
    """Tests for ProjectType enum."""

    def test_project_type_values(self):
        """Test all project type values exist."""
        assert ProjectType.PYTHON.value == "python"
        assert ProjectType.JAVASCRIPT.value == "javascript"
        assert ProjectType.TYPESCRIPT.value == "typescript"
        assert ProjectType.RUST.value == "rust"
        assert ProjectType.GO.value == "go"
        assert ProjectType.MIXED.value == "mixed"
        assert ProjectType.UNKNOWN.value == "unknown"

    def test_detect_python_project(self, tmp_path):
        """Test detecting Python projects."""
        (tmp_path / "pyproject.toml").write_text("[project]")

        result = ProjectType.detect_from_path(tmp_path)

        assert result == ProjectType.PYTHON

    def test_detect_javascript_project(self, tmp_path):
        """Test detecting JavaScript projects."""
        (tmp_path / "package.json").write_text("{}")

        result = ProjectType.detect_from_path(tmp_path)

        assert result == ProjectType.JAVASCRIPT

    def test_detect_typescript_project(self, tmp_path):
        """Test detecting TypeScript projects."""
        (tmp_path / "package.json").write_text("{}")
        (tmp_path / "tsconfig.json").write_text("{}")

        result = ProjectType.detect_from_path(tmp_path)

        assert result == ProjectType.TYPESCRIPT

    def test_detect_rust_project(self, tmp_path):
        """Test detecting Rust projects."""
        (tmp_path / "Cargo.toml").write_text("[package]")

        result = ProjectType.detect_from_path(tmp_path)

        assert result == ProjectType.RUST

    def test_detect_go_project(self, tmp_path):
        """Test detecting Go projects."""
        (tmp_path / "go.mod").write_text("module example.com/test")

        result = ProjectType.detect_from_path(tmp_path)

        assert result == ProjectType.GO

    def test_detect_unknown_project(self, tmp_path):
        """Test unknown project type."""
        result = ProjectType.detect_from_path(tmp_path)

        assert result == ProjectType.UNKNOWN


class TestProjectStatus:
    """Tests for ProjectStatus enum."""

    def test_status_values(self):
        """Test all status values exist."""
        assert ProjectStatus.ACTIVE.value == "active"
        assert ProjectStatus.ARCHIVED.value == "archived"
        assert ProjectStatus.TEMPLATE.value == "template"

    def test_display_name(self):
        """Test display names."""
        assert ProjectStatus.ACTIVE.display_name == "Active"
        assert ProjectStatus.ARCHIVED.display_name == "Archived"
        assert ProjectStatus.TEMPLATE.display_name == "Template"


class TestProject:
    """Tests for Project model."""

    def test_project_creation(self, tmp_path):
        """Test basic project creation."""
        project = Project(
            name="Test Project",
            path=str(tmp_path),
        )

        assert project.name == "Test Project"
        assert project.path == str(tmp_path)
        assert project.status == ProjectStatus.ACTIVE
        assert project.project_type == ProjectType.UNKNOWN

    def test_project_from_path(self, tmp_path):
        """Test creating project from path."""
        (tmp_path / "pyproject.toml").write_text("[project]")

        project = Project.from_path(tmp_path)

        assert project.name == tmp_path.name
        assert project.project_type == ProjectType.PYTHON

    def test_project_from_path_with_name(self, tmp_path):
        """Test creating project with custom name."""
        project = Project.from_path(tmp_path, name="Custom Name")

        assert project.name == "Custom Name"

    def test_project_exists(self, tmp_path):
        """Test exists property."""
        project = Project(name="Test", path=str(tmp_path))
        assert project.exists is True

        project2 = Project(name="Test", path="/nonexistent/path")
        assert project2.exists is False

    def test_project_has_git(self, tmp_path):
        """Test has_git property."""
        project = Project(name="Test", path=str(tmp_path))
        assert project.has_git is False

        (tmp_path / ".git").mkdir()
        assert project.has_git is True

    def test_project_has_beads(self, tmp_path):
        """Test has_beads property."""
        project = Project(name="Test", path=str(tmp_path))
        assert project.has_beads is False

        (tmp_path / ".beads").mkdir()
        assert project.has_beads is True

    def test_project_to_dict(self, tmp_path):
        """Test converting project to dictionary."""
        project = Project(
            name="Test",
            path=str(tmp_path),
            description="A test project",
            github_repo="owner/repo",
        )

        result = project.to_dict()

        assert result["name"] == "Test"
        assert result["description"] == "A test project"
        assert result["github_repo"] == "owner/repo"
        assert "created_at" in result

    def test_project_name_validation(self, tmp_path):
        """Test project name validation."""
        with pytest.raises(ValueError):
            Project(name="", path=str(tmp_path))

        with pytest.raises(ValueError):
            Project(name="   ", path=str(tmp_path))


class TestWorkspace:
    """Tests for Workspace model."""

    def test_workspace_creation(self):
        """Test basic workspace creation."""
        workspace = Workspace()

        assert workspace.name == "Default Workspace"
        assert len(workspace.projects) == 0
        assert workspace.active_project is None

    def test_workspace_add_project(self, tmp_path):
        """Test adding projects to workspace."""
        workspace = Workspace()
        project = Project(name="Test", path=str(tmp_path))

        result = workspace.add_project(project)

        assert result is True
        assert len(workspace.projects) == 1
        assert workspace.active_project == project

    def test_workspace_prevents_duplicates(self, tmp_path):
        """Test that duplicate paths are prevented."""
        workspace = Workspace()
        project1 = Project(name="Test1", path=str(tmp_path))
        project2 = Project(name="Test2", path=str(tmp_path))

        workspace.add_project(project1)
        result = workspace.add_project(project2)

        assert result is False
        assert len(workspace.projects) == 1

    def test_workspace_remove_project(self, tmp_path):
        """Test removing projects from workspace."""
        workspace = Workspace()
        project = Project(name="Test", path=str(tmp_path))
        workspace.add_project(project)

        result = workspace.remove_project(project.id)

        assert result is True
        assert len(workspace.projects) == 0

    def test_workspace_get_project(self, tmp_path):
        """Test getting project by ID."""
        workspace = Workspace()
        project = Project(name="Test", path=str(tmp_path))
        workspace.add_project(project)

        result = workspace.get_project(project.id)

        assert result == project

    def test_workspace_get_project_by_name(self, tmp_path):
        """Test getting project by name."""
        workspace = Workspace()
        project = Project(name="My Project", path=str(tmp_path))
        workspace.add_project(project)

        result = workspace.get_project_by_name("my project")

        assert result == project

    def test_workspace_set_active_project(self, tmp_path):
        """Test setting active project."""
        workspace = Workspace()
        project1 = Project(name="Test1", path=str(tmp_path / "p1"))
        project2 = Project(name="Test2", path=str(tmp_path / "p2"))

        (tmp_path / "p1").mkdir()
        (tmp_path / "p2").mkdir()

        workspace.add_project(project1)
        workspace.add_project(project2)

        workspace.set_active_project(project2.id)

        assert workspace.active_project == project2

    def test_workspace_project_count(self, tmp_path):
        """Test project count property."""
        workspace = Workspace()

        assert workspace.project_count == 0

        project = Project(name="Test", path=str(tmp_path))
        workspace.add_project(project)

        assert workspace.project_count == 1

    def test_workspace_to_dict(self, tmp_path):
        """Test workspace to dictionary."""
        workspace = Workspace(name="My Workspace")
        project = Project(name="Test", path=str(tmp_path))
        workspace.add_project(project)

        result = workspace.to_dict()

        assert result["name"] == "My Workspace"
        assert len(result["projects"]) == 1


class TestGitHubStory:
    """Tests for GitHubStory model."""

    def test_github_story_creation(self):
        """Test basic story creation."""
        story = GitHubStory(
            title="Test Story",
            body="Story body content",
            labels=["story", "feature"],
        )

        assert story.title == "Test Story"
        assert story.body == "Story body content"
        assert "story" in story.labels

    def test_github_story_from_user_story(self):
        """Test creating from UserStory."""
        from bishop.services.methodology_service import MethodologyService

        service = MethodologyService()
        user_story = service.create_story(
            role=StoryRole.DEVELOPER,
            capability="implement feature",
            value="better UX",
            complexity=ComplexityLevel.MODERATE,
        )

        github_story = GitHubStory.from_user_story(user_story)

        assert "[Story]" in github_story.title
        assert "implement feature" in github_story.title
        assert "As a** developer" in github_story.body
        assert "story" in github_story.labels


class TestGitHubEpic:
    """Tests for GitHubEpic model."""

    def test_github_epic_creation(self):
        """Test basic epic creation."""
        epic = GitHubEpic(
            title="Test Epic",
            body="Epic description",
            labels=["epic"],
        )

        assert epic.title == "Test Epic"
        assert "epic" in epic.labels
        assert len(epic.stories) == 0

    def test_github_epic_from_work_item(self):
        """Test creating from WorkItem."""
        work_item = WorkItem(
            id="epic-1",
            title="User Authentication",
            description="Complete auth system",
            item_type=WorkItemType.EPIC,
            epic_level=EpicLevel.FEATURE,
        )

        github_epic = GitHubEpic.from_work_item(work_item)

        assert "[Epic]" in github_epic.title
        assert "User Authentication" in github_epic.title
        assert "epic" in github_epic.labels
        assert "level:feature" in github_epic.labels


class TestWorkspaceService:
    """Tests for WorkspaceService."""

    def test_service_creation(self, tmp_path):
        """Test service creation."""
        workspace_file = tmp_path / "workspace.json"
        service = WorkspaceService(workspace_file=workspace_file)

        assert service.workspace is not None
        assert service.workspace.name == "Default Workspace"

    def test_add_project(self, tmp_path):
        """Test adding a project."""
        workspace_file = tmp_path / "workspace.json"
        project_dir = tmp_path / "my_project"
        project_dir.mkdir()

        service = WorkspaceService(workspace_file=workspace_file)
        project = service.add_project(project_dir)

        assert project.name == "my_project"
        assert len(service.list_projects()) == 1

    def test_add_project_invalid_path(self, tmp_path):
        """Test adding project with invalid path."""
        workspace_file = tmp_path / "workspace.json"
        service = WorkspaceService(workspace_file=workspace_file)

        with pytest.raises(ValueError):
            service.add_project("/nonexistent/path")

    def test_add_duplicate_project(self, tmp_path):
        """Test adding duplicate project."""
        workspace_file = tmp_path / "workspace.json"
        project_dir = tmp_path / "my_project"
        project_dir.mkdir()

        service = WorkspaceService(workspace_file=workspace_file)
        service.add_project(project_dir)

        with pytest.raises(ValueError):
            service.add_project(project_dir)

    def test_remove_project(self, tmp_path):
        """Test removing a project."""
        workspace_file = tmp_path / "workspace.json"
        project_dir = tmp_path / "my_project"
        project_dir.mkdir()

        service = WorkspaceService(workspace_file=workspace_file)
        project = service.add_project(project_dir)

        result = service.remove_project(project.id)

        assert result is True
        assert len(service.list_projects()) == 0

    def test_get_project_by_identifier(self, tmp_path):
        """Test getting project by various identifiers."""
        workspace_file = tmp_path / "workspace.json"
        project_dir = tmp_path / "my_project"
        project_dir.mkdir()

        service = WorkspaceService(workspace_file=workspace_file)
        project = service.add_project(project_dir, name="My Project")

        # By ID
        assert service.get_project(project.id) == project

        # By name
        assert service.get_project("My Project") == project

        # By path
        assert service.get_project(str(project_dir)) == project

    def test_set_active_project(self, tmp_path):
        """Test setting active project."""
        workspace_file = tmp_path / "workspace.json"
        project_dir1 = tmp_path / "project1"
        project_dir2 = tmp_path / "project2"
        project_dir1.mkdir()
        project_dir2.mkdir()

        service = WorkspaceService(workspace_file=workspace_file)
        project1 = service.add_project(project_dir1)
        project2 = service.add_project(project_dir2)

        service.set_active_project(project2.id)

        assert service.get_active_project() == project2

    def test_save_and_load_workspace(self, tmp_path):
        """Test persisting workspace."""
        workspace_file = tmp_path / "workspace.json"
        project_dir = tmp_path / "my_project"
        project_dir.mkdir()

        # Create and save
        service1 = WorkspaceService(workspace_file=workspace_file)
        service1.add_project(project_dir, name="Saved Project")
        service1.save_workspace()

        # Load in new service
        service2 = WorkspaceService(workspace_file=workspace_file)

        assert len(service2.list_projects()) == 1
        assert service2.list_projects()[0].name == "Saved Project"

    def test_scan_directory(self, tmp_path):
        """Test scanning directory for projects."""
        workspace_file = tmp_path / "workspace.json"

        # Create nested project structure
        project1 = tmp_path / "projects" / "project1"
        project2 = tmp_path / "projects" / "project2"
        project1.mkdir(parents=True)
        project2.mkdir(parents=True)

        # Make them look like projects
        (project1 / "pyproject.toml").write_text("[project]")
        (project2 / "package.json").write_text("{}")

        service = WorkspaceService(workspace_file=workspace_file)
        found = service.scan_directory(tmp_path / "projects")

        assert len(found) == 2

    def test_scan_directory_auto_add(self, tmp_path):
        """Test scanning with auto-add."""
        workspace_file = tmp_path / "workspace.json"

        project_dir = tmp_path / "my_project"
        project_dir.mkdir()
        (project_dir / "pyproject.toml").write_text("[project]")

        service = WorkspaceService(workspace_file=workspace_file)
        found = service.scan_directory(tmp_path, auto_add=True)

        assert len(found) == 1
        assert len(service.list_projects()) == 1

    def test_generate_github_stories(self, tmp_path):
        """Test generating GitHub stories."""
        workspace_file = tmp_path / "workspace.json"
        service = WorkspaceService(workspace_file=workspace_file)

        # Create story using methodology service
        story = service._methodology.create_story(
            role=StoryRole.DEVELOPER,
            capability="add feature",
            value="better UX",
        )

        github_issues = service.generate_github_stories(stories=[story])

        assert len(github_issues) == 1
        assert isinstance(github_issues[0], GitHubStory)

    def test_generate_epic_with_stories(self, tmp_path):
        """Test generating epic with stories."""
        workspace_file = tmp_path / "workspace.json"
        service = WorkspaceService(workspace_file=workspace_file)

        epic = service.generate_epic_with_stories(
            title="Auth System",
            description="Authentication system",
            level=EpicLevel.FEATURE,
            story_capabilities=["login flow", "logout flow"],
        )

        assert "[Epic]" in epic.title
        assert len(epic.stories) == 2

    def test_export_workspace_summary(self, tmp_path):
        """Test exporting workspace summary."""
        workspace_file = tmp_path / "workspace.json"
        project_dir = tmp_path / "my_project"
        project_dir.mkdir()
        (project_dir / "pyproject.toml").write_text("[project]")

        service = WorkspaceService(workspace_file=workspace_file)
        service.add_project(project_dir, name="Test Project")

        summary = service.export_workspace_summary()

        assert summary["workspace"]["project_count"] == 1
        assert len(summary["projects"]) == 1
        assert summary["projects"][0]["name"] == "Test Project"
        assert summary["projects"][0]["type"] == "python"
