"""
Workspace and Project models for multi-project management.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class ProjectStatus(str, Enum):
    """Status of a project in the workspace."""

    ACTIVE = "active"
    ARCHIVED = "archived"
    TEMPLATE = "template"

    @property
    def display_name(self) -> str:
        """Get human-readable display name."""
        return self.value.replace("_", " ").title()


class ProjectType(str, Enum):
    """Type of project based on structure."""

    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    RUST = "rust"
    GO = "go"
    MIXED = "mixed"
    UNKNOWN = "unknown"

    @classmethod
    def detect_from_path(cls, path: Path) -> "ProjectType":
        """Detect project type from directory contents."""
        if not path.exists() or not path.is_dir():
            return cls.UNKNOWN

        # Check for common project indicators
        if (path / "pyproject.toml").exists() or (path / "setup.py").exists():
            return cls.PYTHON
        if (path / "package.json").exists():
            # Check for TypeScript
            if (path / "tsconfig.json").exists():
                return cls.TYPESCRIPT
            return cls.JAVASCRIPT
        if (path / "Cargo.toml").exists():
            return cls.RUST
        if (path / "go.mod").exists():
            return cls.GO

        # Check for mixed indicators
        indicators = []
        if list(path.glob("*.py")) or list(path.glob("**/*.py")):
            indicators.append("python")
        if list(path.glob("*.js")) or list(path.glob("**/*.js")):
            indicators.append("js")
        if list(path.glob("*.ts")) or list(path.glob("**/*.ts")):
            indicators.append("ts")

        if len(indicators) > 1:
            return cls.MIXED

        return cls.UNKNOWN


class Project(BaseModel):
    """A project/repository being managed by Bishop."""

    id: str = Field(default_factory=lambda: str(uuid4())[:8])
    name: str = Field(..., min_length=1, max_length=100)
    path: str = Field(..., description="Absolute path to project directory")
    description: str = ""
    project_type: ProjectType = ProjectType.UNKNOWN
    status: ProjectStatus = ProjectStatus.ACTIVE
    github_repo: str | None = Field(
        default=None, description="GitHub repo in owner/repo format"
    )
    default_branch: str = "main"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    labels: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate project name."""
        if not v.strip():
            raise ValueError("Project name cannot be empty")
        return v.strip()

    @field_validator("path")
    @classmethod
    def validate_path(cls, v: str) -> str:
        """Validate and normalize path."""
        path = Path(v).expanduser().resolve()
        return str(path)

    @property
    def path_obj(self) -> Path:
        """Get path as Path object."""
        return Path(self.path)

    @property
    def exists(self) -> bool:
        """Check if project path exists."""
        return self.path_obj.exists()

    @property
    def has_git(self) -> bool:
        """Check if project has git repository."""
        return (self.path_obj / ".git").exists()

    @property
    def has_beads(self) -> bool:
        """Check if project has Beads initialized."""
        return (self.path_obj / ".beads").exists()

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "description": self.description,
            "project_type": self.project_type.value,
            "status": self.status.value,
            "github_repo": self.github_repo,
            "default_branch": self.default_branch,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "labels": self.labels,
            "metadata": self.metadata,
        }

    @classmethod
    def from_path(cls, path: str | Path, name: str | None = None) -> "Project":
        """Create project from a directory path."""
        path_obj = Path(path).expanduser().resolve()

        if name is None:
            name = path_obj.name

        project_type = ProjectType.detect_from_path(path_obj)

        # Try to detect GitHub repo from git config
        github_repo = None
        git_config = path_obj / ".git" / "config"
        if git_config.exists():
            try:
                content = git_config.read_text()
                for line in content.split("\n"):
                    if "github.com" in line:
                        # Extract owner/repo from URL
                        if "github.com:" in line:
                            # SSH format
                            repo = line.split("github.com:")[-1].strip()
                        elif "github.com/" in line:
                            # HTTPS format
                            repo = line.split("github.com/")[-1].strip()
                        else:
                            continue
                        github_repo = repo.replace(".git", "").strip()
                        break
            except Exception:
                pass

        return cls(
            name=name,
            path=str(path_obj),
            project_type=project_type,
            github_repo=github_repo,
        )


class Workspace(BaseModel):
    """A workspace containing multiple projects."""

    id: str = Field(default_factory=lambda: str(uuid4())[:8])
    name: str = Field(default="Default Workspace", min_length=1, max_length=100)
    projects: list[Project] = Field(default_factory=list)
    active_project_id: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @property
    def active_project(self) -> Project | None:
        """Get the currently active project."""
        if not self.active_project_id:
            return self.projects[0] if self.projects else None
        return self.get_project(self.active_project_id)

    def get_project(self, project_id: str) -> Project | None:
        """Get project by ID."""
        for project in self.projects:
            if project.id == project_id:
                return project
        return None

    def get_project_by_name(self, name: str) -> Project | None:
        """Get project by name."""
        for project in self.projects:
            if project.name.lower() == name.lower():
                return project
        return None

    def get_project_by_path(self, path: str) -> Project | None:
        """Get project by path."""
        normalized = str(Path(path).expanduser().resolve())
        for project in self.projects:
            if project.path == normalized:
                return project
        return None

    def add_project(self, project: Project) -> bool:
        """Add a project to the workspace."""
        # Check for duplicate path
        if self.get_project_by_path(project.path):
            return False

        self.projects.append(project)
        self.updated_at = datetime.utcnow()

        # Set as active if first project
        if len(self.projects) == 1:
            self.active_project_id = project.id

        return True

    def remove_project(self, project_id: str) -> bool:
        """Remove a project from the workspace."""
        for i, project in enumerate(self.projects):
            if project.id == project_id:
                self.projects.pop(i)
                self.updated_at = datetime.utcnow()

                # Update active project if needed
                if self.active_project_id == project_id:
                    self.active_project_id = (
                        self.projects[0].id if self.projects else None
                    )
                return True
        return False

    def set_active_project(self, project_id: str) -> bool:
        """Set the active project."""
        if self.get_project(project_id):
            self.active_project_id = project_id
            self.updated_at = datetime.utcnow()
            return True
        return False

    @property
    def project_count(self) -> int:
        """Get number of projects."""
        return len(self.projects)

    @property
    def active_projects(self) -> list[Project]:
        """Get all active (non-archived) projects."""
        return [p for p in self.projects if p.status == ProjectStatus.ACTIVE]

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "projects": [p.to_dict() for p in self.projects],
            "active_project_id": self.active_project_id,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class GitHubStory(BaseModel):
    """A story formatted for GitHub Issues."""

    title: str
    body: str
    labels: list[str] = Field(default_factory=list)
    assignees: list[str] = Field(default_factory=list)
    milestone: str | None = None
    project_id: str | None = Field(
        default=None, description="GitHub Projects board ID"
    )

    @classmethod
    def from_user_story(
        cls,
        story: Any,  # UserStory from methodology_service
        include_dod: bool = True,
        include_tasks: bool = True,
    ) -> "GitHubStory":
        """Create GitHub story from UserStory."""
        # Build body
        body_parts = [
            f"## User Story",
            f"",
            f"**As a** {story.role.value if hasattr(story.role, 'value') else story.role},",
            f"**I want** {story.capability},",
            f"**So that** {story.value}.",
            f"",
        ]

        # Check for description in metadata or as attribute
        description = getattr(story, "description", None) or (
            story.metadata.get("description") if hasattr(story, "metadata") else None
        )
        if description:
            body_parts.extend([f"## Description", f"", description, f""])

        if story.acceptance_criteria:
            body_parts.extend([f"## Acceptance Criteria", f""])
            for criterion in story.acceptance_criteria:
                body_parts.append(f"- [ ] {criterion}")
            body_parts.append(f"")

        if include_tasks and story.tasks:
            body_parts.extend([f"## Tasks", f""])
            for task in story.tasks:
                if hasattr(task, "name"):
                    # Task object
                    phase = task.phase.display_name if hasattr(task.phase, 'display_name') else task.phase
                    body_parts.append(f"- [ ] [{phase}] {task.name}")
                else:
                    # String task
                    body_parts.append(f"- [ ] {task}")
            body_parts.append(f"")

        if include_dod and hasattr(story, "definition_of_done") and story.definition_of_done:
            dod = story.definition_of_done
            body_parts.extend([f"## Definition of Done", f""])
            # Handle both dataclass (with items list) and Pydantic model versions
            if hasattr(dod, "items") and dod.items:
                for item in dod.items:
                    body_parts.append(f"- [ ] {item}")
            elif hasattr(dod, "to_markdown"):
                body_parts.append(dod.to_markdown())
            body_parts.append(f"")

        # Build labels
        labels = ["story"]
        if hasattr(story, "complexity") and story.complexity:
            labels.append(f"complexity:{story.complexity.value}")

        return cls(
            title=f"[Story] {story.capability[:50]}{'...' if len(story.capability) > 50 else ''}",
            body="\n".join(body_parts),
            labels=labels,
        )


class GitHubEpic(BaseModel):
    """An epic formatted for GitHub Issues."""

    title: str
    body: str
    labels: list[str] = Field(default_factory=list)
    stories: list[GitHubStory] = Field(default_factory=list)

    @classmethod
    def from_work_item(
        cls,
        epic: Any,  # WorkItem with type EPIC
        stories: list[Any] | None = None,
    ) -> "GitHubEpic":
        """Create GitHub epic from WorkItem."""
        body_parts = [
            f"## Epic: {epic.title}",
            f"",
        ]

        if epic.description:
            body_parts.extend([epic.description, f""])

        # Add epic level if available
        if hasattr(epic, "epic_level") and epic.epic_level:
            body_parts.extend([
                f"**Level:** {epic.epic_level.display_name}",
                f"",
            ])

        if stories:
            body_parts.extend([f"## Stories", f""])
            for i, story in enumerate(stories, 1):
                title = story.capability if hasattr(story, "capability") else story.title
                body_parts.append(f"{i}. [ ] {title}")
            body_parts.append(f"")

        labels = ["epic"]
        if hasattr(epic, "epic_level") and epic.epic_level:
            labels.append(f"level:{epic.epic_level.value}")

        github_stories = []
        if stories:
            github_stories = [GitHubStory.from_user_story(s) for s in stories]

        return cls(
            title=f"[Epic] {epic.title}",
            body="\n".join(body_parts),
            labels=labels,
            stories=github_stories,
        )
