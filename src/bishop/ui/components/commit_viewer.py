"""
Commit Viewer Component

Displays Git commit history with grouping support.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from nicegui import ui


@dataclass
class CommitDisplay:
    """Commit data for display."""

    sha: str
    message: str
    author: str
    timestamp: datetime
    files_changed: int = 0

    @property
    def short_sha(self) -> str:
        """Get short SHA (7 characters)."""
        return self.sha[:7]

    @property
    def time_ago(self) -> str:
        """Get human-readable time ago string."""
        delta = datetime.now() - self.timestamp
        if delta.days > 0:
            return f"{delta.days}d ago"
        hours = delta.seconds // 3600
        if hours > 0:
            return f"{hours}h ago"
        minutes = delta.seconds // 60
        if minutes > 0:
            return f"{minutes}m ago"
        return "just now"

    @property
    def first_line(self) -> str:
        """Get first line of commit message."""
        return self.message.split("\n")[0][:60]


class CommitViewer:
    """
    Component for viewing Git commit history.

    Features:
    - Commit list display
    - Grouping by interval (Bishop methodology)
    - Click to view details
    - Link to work items
    """

    def __init__(
        self,
        on_select: Callable[[str], None] | None = None,
        on_link: Callable[[str], None] | None = None,
    ):
        """
        Initialize commit viewer.

        Args:
            on_select: Callback when commit is selected
            on_link: Callback to link commit to work item
        """
        self.on_select = on_select
        self.on_link = on_link
        self._commits: list[CommitDisplay] = []
        self._container: ui.column | None = None

    def set_commits(self, commits: list[CommitDisplay]) -> None:
        """
        Set commits to display.

        Args:
            commits: List of commits
        """
        self._commits = commits
        self._refresh()

    def add_commit(self, commit: CommitDisplay) -> None:
        """Add a single commit to the display."""
        self._commits.insert(0, commit)
        self._refresh()

    def _refresh(self) -> None:
        """Refresh the display."""
        if self._container:
            self._container.clear()
            with self._container:
                for commit in self._commits:
                    self._render_commit(commit)

    def _render_commit(self, commit: CommitDisplay) -> None:
        """Render a single commit row."""
        with ui.row().classes(
            "items-center gap-4 p-2 hover:bg-gray-50 rounded cursor-pointer w-full"
        ).on("click", lambda c=commit: self._handle_click(c)):
            # SHA
            ui.label(commit.short_sha).classes(
                "font-mono text-sm text-gray-500 w-20"
            )

            # Message
            ui.label(commit.first_line).classes("flex-grow truncate")

            # Files changed badge
            if commit.files_changed > 0:
                ui.badge(f"{commit.files_changed} files").props("outline")

            # Time ago
            ui.label(commit.time_ago).classes("text-sm text-gray-400 w-16")

            # Link button
            ui.button(icon="link", on_click=lambda c=commit: self._handle_link(c)).props(
                "flat dense size=sm"
            ).tooltip("Link to work item")

    def _handle_click(self, commit: CommitDisplay) -> None:
        """Handle commit click."""
        if self.on_select:
            self.on_select(commit.sha)

    def _handle_link(self, commit: CommitDisplay) -> None:
        """Handle link button click."""
        if self.on_link:
            self.on_link(commit.sha)

    def build(self) -> "CommitViewer":
        """Build and render the component."""
        with ui.column().classes("gap-1 w-full") as container:
            self._container = container
            for commit in self._commits:
                self._render_commit(commit)
        return self


@dataclass
class CommitGroup:
    """Group of commits for documentation."""

    group_id: int
    commits: list[CommitDisplay]
    summary: str = ""

    @property
    def commit_range(self) -> str:
        """Get commit range string."""
        if not self.commits:
            return ""
        if len(self.commits) == 1:
            return self.commits[0].short_sha
        return f"{self.commits[-1].short_sha}..{self.commits[0].short_sha}"


class GroupedCommitViewer:
    """
    Commit viewer with Bishop methodology grouping.

    Groups commits by interval:
    - 15+ commits: every 5
    - 6-14 commits: every 3
    - 1-5 commits: every 1
    """

    def __init__(
        self,
        on_group_select: Callable[[CommitGroup], None] | None = None,
    ):
        """
        Initialize grouped commit viewer.

        Args:
            on_group_select: Callback when a group is selected
        """
        self.on_group_select = on_group_select
        self._groups: list[CommitGroup] = []
        self._container: ui.column | None = None

    def set_commits(self, commits: list[CommitDisplay]) -> None:
        """
        Set commits and automatically group them.

        Args:
            commits: List of commits (newest first)
        """
        self._groups = self._group_commits(commits)
        self._refresh()

    def _group_commits(self, commits: list[CommitDisplay]) -> list[CommitGroup]:
        """Group commits using Bishop methodology."""
        if not commits:
            return []

        interval = self._get_interval(len(commits))
        groups: list[CommitGroup] = []

        for i in range(0, len(commits), interval):
            group_commits = commits[i : i + interval]
            groups.append(
                CommitGroup(
                    group_id=len(groups) + 1,
                    commits=group_commits,
                )
            )

        return groups

    @staticmethod
    def _get_interval(total: int) -> int:
        """Get grouping interval based on total commits."""
        if total >= 15:
            return 5
        elif total >= 6:
            return 3
        return 1

    def _refresh(self) -> None:
        """Refresh the display."""
        if self._container:
            self._container.clear()
            with self._container:
                for group in self._groups:
                    self._render_group(group)

    def _render_group(self, group: CommitGroup) -> None:
        """Render a commit group."""
        with ui.expansion(
            f"Group {group.group_id}: {group.commit_range}",
            icon="folder",
        ).classes("w-full"):
            with ui.column().classes("gap-1"):
                for commit in group.commits:
                    with ui.row().classes("items-center gap-2 p-1"):
                        ui.label(commit.short_sha).classes(
                            "font-mono text-xs text-gray-500"
                        )
                        ui.label(commit.first_line).classes("text-sm truncate")

            if self.on_group_select:
                ui.button(
                    "Generate Docs",
                    icon="description",
                    on_click=lambda g=group: self.on_group_select(g),
                ).props("outline size=sm")

    def build(self) -> "GroupedCommitViewer":
        """Build and render the component."""
        with ui.column().classes("gap-2 w-full") as container:
            self._container = container
            for group in self._groups:
                self._render_group(group)
        return self


def create_commit_viewer(
    commits: list[CommitDisplay] | None = None,
    on_select: Callable[[str], None] | None = None,
) -> CommitViewer:
    """
    Create a commit viewer component.

    Args:
        commits: Initial commits
        on_select: Selection callback

    Returns:
        CommitViewer instance
    """
    viewer = CommitViewer(on_select=on_select)
    if commits:
        viewer._commits = commits
    return viewer.build()
