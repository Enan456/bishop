"""
Workspace service for multi-project management.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from bishop.models.workspace import (
    GitHubEpic,
    GitHubStory,
    Project,
    ProjectStatus,
    ProjectType,
    Workspace,
)
from bishop.models.work_item import EpicLevel, WorkItem, WorkItemType
from bishop.services.methodology_service import MethodologyService, UserStory


class WorkspaceService:
    """Service for managing workspaces and projects."""

    def __init__(
        self,
        workspace_file: str | Path | None = None,
        methodology_service: MethodologyService | None = None,
    ):
        """Initialize workspace service.

        Args:
            workspace_file: Path to workspace configuration file.
                           Defaults to ~/.bishop/workspace.json
            methodology_service: Optional methodology service instance.
        """
        if workspace_file is None:
            workspace_file = Path.home() / ".bishop" / "workspace.json"
        self._workspace_file = Path(workspace_file)
        self._workspace: Workspace | None = None
        self._methodology = methodology_service or MethodologyService()

    @property
    def workspace(self) -> Workspace:
        """Get the current workspace, loading or creating as needed."""
        if self._workspace is None:
            self._workspace = self._load_workspace()
        return self._workspace

    def _load_workspace(self) -> Workspace:
        """Load workspace from file or create new one."""
        if self._workspace_file.exists():
            try:
                data = json.loads(self._workspace_file.read_text())
                projects = [Project(**p) for p in data.get("projects", [])]
                return Workspace(
                    id=data.get("id", str(id(self))[:8]),
                    name=data.get("name", "Default Workspace"),
                    projects=projects,
                    active_project_id=data.get("active_project_id"),
                )
            except Exception:
                pass
        return Workspace()

    def save_workspace(self) -> None:
        """Save workspace to file."""
        self._workspace_file.parent.mkdir(parents=True, exist_ok=True)
        self._workspace_file.write_text(
            json.dumps(self.workspace.to_dict(), indent=2)
        )

    # Project Management
    def add_project(
        self,
        path: str | Path,
        name: str | None = None,
        description: str = "",
        github_repo: str | None = None,
    ) -> Project:
        """Add a project to the workspace.

        Args:
            path: Path to project directory.
            name: Optional project name (defaults to directory name).
            description: Optional project description.
            github_repo: Optional GitHub repo in owner/repo format.

        Returns:
            The created Project.

        Raises:
            ValueError: If project already exists or path is invalid.
        """
        path_obj = Path(path).expanduser().resolve()

        if not path_obj.exists():
            raise ValueError(f"Path does not exist: {path_obj}")

        if not path_obj.is_dir():
            raise ValueError(f"Path is not a directory: {path_obj}")

        # Check for duplicate
        if self.workspace.get_project_by_path(str(path_obj)):
            raise ValueError(f"Project already exists at: {path_obj}")

        # Create project
        project = Project.from_path(path_obj, name)
        if description:
            project.description = description
        if github_repo:
            project.github_repo = github_repo

        self.workspace.add_project(project)
        self.save_workspace()

        return project

    def remove_project(self, project_id: str) -> bool:
        """Remove a project from the workspace."""
        result = self.workspace.remove_project(project_id)
        if result:
            self.save_workspace()
        return result

    def get_project(self, identifier: str) -> Project | None:
        """Get project by ID, name, or path."""
        # Try by ID
        project = self.workspace.get_project(identifier)
        if project:
            return project

        # Try by name
        project = self.workspace.get_project_by_name(identifier)
        if project:
            return project

        # Try by path
        return self.workspace.get_project_by_path(identifier)

    def list_projects(
        self, status: ProjectStatus | None = None
    ) -> list[Project]:
        """List all projects, optionally filtered by status."""
        projects = self.workspace.projects
        if status:
            projects = [p for p in projects if p.status == status]
        return projects

    def set_active_project(self, identifier: str) -> bool:
        """Set the active project by ID, name, or path."""
        project = self.get_project(identifier)
        if project:
            result = self.workspace.set_active_project(project.id)
            if result:
                self.save_workspace()
            return result
        return False

    def get_active_project(self) -> Project | None:
        """Get the currently active project."""
        return self.workspace.active_project

    # Directory Scanning
    def scan_directory(
        self,
        base_path: str | Path,
        max_depth: int = 2,
        auto_add: bool = False,
    ) -> list[Project]:
        """Scan a directory for potential projects.

        Args:
            base_path: Base directory to scan.
            max_depth: Maximum depth to search.
            auto_add: If True, automatically add found projects.

        Returns:
            List of found/added projects.
        """
        base = Path(base_path).expanduser().resolve()
        found_projects: list[Project] = []

        def scan_dir(path: Path, depth: int) -> None:
            if depth > max_depth:
                return

            # Check if this is a project
            project_type = ProjectType.detect_from_path(path)
            if project_type != ProjectType.UNKNOWN:
                # Don't add if already in workspace
                if not self.workspace.get_project_by_path(str(path)):
                    project = Project.from_path(path)
                    found_projects.append(project)
                    if auto_add:
                        self.workspace.add_project(project)
                return  # Don't scan inside projects

            # Check for .git directory (indicates a project)
            if (path / ".git").exists():
                if not self.workspace.get_project_by_path(str(path)):
                    project = Project.from_path(path)
                    found_projects.append(project)
                    if auto_add:
                        self.workspace.add_project(project)
                return

            # Scan subdirectories
            try:
                for child in path.iterdir():
                    if child.is_dir() and not child.name.startswith("."):
                        scan_dir(child, depth + 1)
            except PermissionError:
                pass

        scan_dir(base, 0)

        if auto_add and found_projects:
            self.save_workspace()

        return found_projects

    # GitHub Story Generation
    def generate_github_stories(
        self,
        project_id: str | None = None,
        epics: list[WorkItem] | None = None,
        stories: list[UserStory] | None = None,
    ) -> list[GitHubStory | GitHubEpic]:
        """Generate GitHub-formatted issues from epics and stories.

        Args:
            project_id: Optional project ID (uses active if not specified).
            epics: Optional list of epics to convert.
            stories: Optional list of stories to convert.

        Returns:
            List of GitHub-formatted issues.
        """
        results: list[GitHubStory | GitHubEpic] = []

        if epics:
            for epic in epics:
                # Find stories for this epic
                epic_stories = [
                    s for s in (stories or [])
                    if hasattr(s, "epic_id") and s.epic_id == epic.id
                ]
                github_epic = GitHubEpic.from_work_item(epic, epic_stories)
                results.append(github_epic)
                results.extend(github_epic.stories)

        if stories:
            # Add standalone stories (not part of an epic)
            standalone = [
                s for s in stories
                if not hasattr(s, "epic_id") or not s.epic_id
            ]
            for story in standalone:
                results.append(GitHubStory.from_user_story(story))

        return results

    def generate_epic_with_stories(
        self,
        title: str,
        description: str = "",
        level: EpicLevel = EpicLevel.FEATURE,
        story_capabilities: list[str] | None = None,
    ) -> GitHubEpic:
        """Generate a complete epic with stories for GitHub.

        Args:
            title: Epic title.
            description: Epic description.
            level: Epic level (SYSTEM, FEATURE, COMPONENT).
            story_capabilities: List of capabilities to create stories for.

        Returns:
            GitHub-formatted epic with stories.
        """
        # Create epic using methodology service
        epic = self._methodology.create_epic(
            title=title,
            description=description,
            level=level,
        )

        # Generate stories if capabilities provided
        stories: list[UserStory] = []
        if story_capabilities:
            for capability in story_capabilities:
                story = self._methodology.create_story(
                    role="developer",
                    capability=capability,
                    value="project functionality",
                )
                # Generate tasks for the story
                tasks = self._methodology.generate_tasks_for_story(story)
                story.tasks = tasks
                stories.append(story)

        return GitHubEpic.from_work_item(epic, stories)

    def prepare_phase_stories(
        self,
        phase_name: str,
        phase_stories: list[dict[str, Any]],
    ) -> list[GitHubStory]:
        """Prepare stories for a specific implementation phase.

        Args:
            phase_name: Name of the phase (e.g., "Phase 9").
            phase_stories: List of story definitions with 'title' and 'description'.

        Returns:
            List of GitHub-formatted stories.
        """
        results: list[GitHubStory] = []

        for story_def in phase_stories:
            title = story_def.get("title", "")
            description = story_def.get("description", "")

            # Create user story
            story = self._methodology.create_story(
                role="developer",
                capability=title,
                value="project completion",
            )
            # Add description to metadata since UserStory doesn't have description field
            story.metadata["description"] = description

            # Generate phased tasks
            tasks = self._methodology.generate_tasks_for_story(story)
            story.tasks = tasks

            github_story = GitHubStory.from_user_story(story)
            github_story.labels.append(phase_name.lower().replace(" ", "-"))
            results.append(github_story)

        return results

    # Bulk Operations
    def export_workspace_summary(self) -> dict[str, Any]:
        """Export a summary of the workspace for documentation."""
        return {
            "workspace": {
                "name": self.workspace.name,
                "project_count": self.workspace.project_count,
                "active_project": (
                    self.workspace.active_project.name
                    if self.workspace.active_project
                    else None
                ),
            },
            "projects": [
                {
                    "name": p.name,
                    "path": p.path,
                    "type": p.project_type.value,
                    "status": p.status.value,
                    "github_repo": p.github_repo,
                    "has_git": p.has_git,
                    "has_beads": p.has_beads,
                }
                for p in self.workspace.projects
            ],
        }


def create_workspace_service(
    workspace_file: str | Path | None = None,
) -> WorkspaceService:
    """Factory function for creating workspace service."""
    return WorkspaceService(workspace_file=workspace_file)
