"""
Git Service

Provides commit history analysis and documentation generation.
Implements the Bishop methodology for commit-based documentation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from git import Repo
from git.exc import InvalidGitRepositoryError, NoSuchPathError


class GitServiceError(Exception):
    """Raised when Git operations fail."""
    pass


@dataclass
class CommitInfo:
    """Represents a Git commit with parsed metadata."""

    sha: str
    short_sha: str
    message: str
    subject: str
    body: str
    author_name: str
    author_email: str
    authored_date: datetime
    files_changed: int
    insertions: int
    deletions: int
    files: list[str] = field(default_factory=list)

    @property
    def is_merge(self) -> bool:
        """Check if this is a merge commit."""
        return self.subject.startswith("Merge ")

    @property
    def is_conventional(self) -> bool:
        """Check if commit follows conventional commits format."""
        pattern = r"^(feat|fix|docs|style|refactor|perf|test|chore|ci|build|revert)(\(.+\))?!?:"
        return bool(re.match(pattern, self.subject))

    @property
    def commit_type(self) -> str | None:
        """Extract conventional commit type if applicable."""
        if not self.is_conventional:
            return None
        match = re.match(r"^(\w+)", self.subject)
        return match.group(1) if match else None

    @property
    def commit_scope(self) -> str | None:
        """Extract conventional commit scope if applicable."""
        match = re.match(r"^\w+\((.+?)\)", self.subject)
        return match.group(1) if match else None


@dataclass
class CommitGroup:
    """A group of related commits for documentation."""

    start_index: int
    end_index: int
    commits: list[CommitInfo]
    summary: str | None = None

    @property
    def total_files_changed(self) -> int:
        """Total files changed in this group."""
        return sum(c.files_changed for c in self.commits)

    @property
    def total_insertions(self) -> int:
        """Total insertions in this group."""
        return sum(c.insertions for c in self.commits)

    @property
    def total_deletions(self) -> int:
        """Total deletions in this group."""
        return sum(c.deletions for c in self.commits)

    @property
    def date_range(self) -> tuple[datetime, datetime]:
        """Date range of commits in this group."""
        dates = [c.authored_date for c in self.commits]
        return min(dates), max(dates)

    @property
    def authors(self) -> set[str]:
        """Unique authors in this group."""
        return {c.author_name for c in self.commits}


class GitService:
    """
    Service for Git repository analysis and documentation generation.

    Implements the Bishop methodology for commit grouping:
    - 15+ commits: Document every 5 commits
    - 6-14 commits: Document every 3 commits
    - 1-5 commits: Document each commit
    """

    def __init__(self, repo_path: Path | str | None = None):
        """
        Initialize Git service.

        Args:
            repo_path: Path to Git repository. Defaults to current directory.
        """
        self.repo_path = Path(repo_path) if repo_path else Path.cwd()
        self._repo: Repo | None = None

    @property
    def repo(self) -> Repo:
        """Get or initialize GitPython Repo object."""
        if self._repo is None:
            try:
                self._repo = Repo(self.repo_path)
            except InvalidGitRepositoryError:
                raise GitServiceError(
                    f"Not a Git repository: {self.repo_path}"
                )
            except NoSuchPathError:
                raise GitServiceError(
                    f"Path does not exist: {self.repo_path}"
                )
        return self._repo

    def is_git_repo(self) -> bool:
        """Check if the path is a valid Git repository."""
        try:
            _ = self.repo
            return True
        except GitServiceError:
            return False

    def get_current_branch(self) -> str:
        """Get the name of the current branch."""
        try:
            return self.repo.active_branch.name
        except TypeError:
            # Detached HEAD
            return self.repo.head.commit.hexsha[:8]

    def get_commit_count(self, branch: str | None = None) -> int:
        """
        Get total number of commits on a branch.

        Args:
            branch: Branch name. Defaults to current branch.

        Returns:
            Number of commits
        """
        ref = branch or self.get_current_branch()
        return sum(1 for _ in self.repo.iter_commits(ref))

    def get_commits(
        self,
        branch: str | None = None,
        max_count: int | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        path: str | None = None,
    ) -> list[CommitInfo]:
        """
        Get commits from the repository.

        Args:
            branch: Branch name. Defaults to current branch.
            max_count: Maximum number of commits to return.
            since: Only commits after this date.
            until: Only commits before this date.
            path: Only commits affecting this path.

        Returns:
            List of CommitInfo objects
        """
        ref = branch or self.get_current_branch()

        kwargs: dict[str, Any] = {}
        if max_count:
            kwargs["max_count"] = max_count
        if since:
            kwargs["since"] = since
        if until:
            kwargs["until"] = until
        if path:
            kwargs["paths"] = path

        commits = []
        for commit in self.repo.iter_commits(ref, **kwargs):
            # Parse commit message
            message_lines = commit.message.strip().split("\n")
            subject = message_lines[0] if message_lines else ""
            body = "\n".join(message_lines[1:]).strip() if len(message_lines) > 1 else ""

            # Get stats
            stats = commit.stats.total

            commits.append(
                CommitInfo(
                    sha=commit.hexsha,
                    short_sha=commit.hexsha[:8],
                    message=commit.message.strip(),
                    subject=subject,
                    body=body,
                    author_name=commit.author.name,
                    author_email=commit.author.email,
                    authored_date=datetime.fromtimestamp(commit.authored_date),
                    files_changed=stats.get("files", 0),
                    insertions=stats.get("insertions", 0),
                    deletions=stats.get("deletions", 0),
                    files=list(commit.stats.files.keys()),
                )
            )

        return commits

    @staticmethod
    def get_commit_interval(total_commits: int) -> int:
        """
        Determine commit grouping interval based on total count.

        Bishop Methodology:
        - 15+ commits: Group every 5 commits
        - 6-14 commits: Group every 3 commits
        - 1-5 commits: Document each commit (interval of 1)

        Args:
            total_commits: Total number of commits

        Returns:
            Grouping interval
        """
        if total_commits >= 15:
            return 5
        elif total_commits >= 6:
            return 3
        else:
            return 1

    def group_commits(
        self,
        commits: list[CommitInfo] | None = None,
        branch: str | None = None,
        interval: int | None = None,
    ) -> list[CommitGroup]:
        """
        Group commits for documentation generation.

        Args:
            commits: Pre-fetched commits. Fetched if not provided.
            branch: Branch name for fetching commits.
            interval: Override automatic interval calculation.

        Returns:
            List of CommitGroup objects
        """
        if commits is None:
            commits = self.get_commits(branch=branch)

        if not commits:
            return []

        # Determine interval
        if interval is None:
            interval = self.get_commit_interval(len(commits))

        # Group commits
        groups = []
        for i in range(0, len(commits), interval):
            group_commits = commits[i:i + interval]
            groups.append(
                CommitGroup(
                    start_index=i,
                    end_index=min(i + interval, len(commits)) - 1,
                    commits=group_commits,
                )
            )

        return groups

    def generate_group_summary(self, group: CommitGroup) -> str:
        """
        Generate a summary for a commit group.

        Args:
            group: CommitGroup to summarize

        Returns:
            Markdown summary string
        """
        start_date, end_date = group.date_range
        date_range = (
            f"{start_date.strftime('%Y-%m-%d')}"
            if start_date.date() == end_date.date()
            else f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        )

        lines = [
            f"## Commits {group.start_index + 1}-{group.end_index + 1}",
            f"*{date_range}* | {len(group.commits)} commits | "
            f"+{group.total_insertions}/-{group.total_deletions} lines | "
            f"{group.total_files_changed} files",
            "",
            "### Changes",
        ]

        # Group by conventional commit type if applicable
        by_type: dict[str, list[CommitInfo]] = {}
        other: list[CommitInfo] = []

        for commit in group.commits:
            if commit.is_conventional:
                commit_type = commit.commit_type or "other"
                by_type.setdefault(commit_type, []).append(commit)
            else:
                other.append(commit)

        # Add typed commits
        type_labels = {
            "feat": "Features",
            "fix": "Bug Fixes",
            "docs": "Documentation",
            "style": "Style",
            "refactor": "Refactoring",
            "perf": "Performance",
            "test": "Testing",
            "chore": "Chores",
            "ci": "CI/CD",
            "build": "Build",
        }

        for commit_type, type_commits in by_type.items():
            label = type_labels.get(commit_type, commit_type.capitalize())
            lines.append(f"\n**{label}**")
            for commit in type_commits:
                scope = f"({commit.commit_scope}) " if commit.commit_scope else ""
                # Remove the type prefix from subject
                subject = re.sub(r"^\w+(\(.+?\))?!?:\s*", "", commit.subject)
                lines.append(f"- {scope}{subject} ({commit.short_sha})")

        # Add other commits
        if other:
            if by_type:
                lines.append("\n**Other**")
            for commit in other:
                lines.append(f"- {commit.subject} ({commit.short_sha})")

        # Add authors
        if len(group.authors) > 1:
            lines.append(f"\n*Contributors: {', '.join(sorted(group.authors))}*")

        return "\n".join(lines)

    def generate_documentation(
        self,
        branch: str | None = None,
        max_commits: int | None = None,
        title: str = "Development History",
    ) -> str:
        """
        Generate full documentation from commit history.

        Args:
            branch: Branch name. Defaults to current branch.
            max_commits: Maximum commits to include.
            title: Document title.

        Returns:
            Markdown documentation string
        """
        commits = self.get_commits(branch=branch, max_count=max_commits)

        if not commits:
            return f"# {title}\n\nNo commits found."

        groups = self.group_commits(commits)
        interval = self.get_commit_interval(len(commits))

        lines = [
            f"# {title}",
            "",
            f"*Generated from {len(commits)} commits, grouped every {interval} commit(s)*",
            "",
        ]

        # Add summary statistics
        total_files = sum(c.files_changed for c in commits)
        total_insertions = sum(c.insertions for c in commits)
        total_deletions = sum(c.deletions for c in commits)
        authors = {c.author_name for c in commits}

        lines.extend([
            "## Summary",
            "",
            f"- **Total Commits**: {len(commits)}",
            f"- **Contributors**: {len(authors)}",
            f"- **Files Changed**: {total_files}",
            f"- **Lines Added**: +{total_insertions}",
            f"- **Lines Removed**: -{total_deletions}",
            "",
            "---",
            "",
        ])

        # Add each group
        for group in groups:
            lines.append(self.generate_group_summary(group))
            lines.append("")
            lines.append("---")
            lines.append("")

        return "\n".join(lines)

    def link_commits_to_work_items(
        self,
        commits: list[CommitInfo] | None = None,
        patterns: list[str] | None = None,
    ) -> dict[str, list[CommitInfo]]:
        """
        Link commits to work items based on patterns in commit messages.

        Looks for patterns like:
        - #123 (GitHub issue)
        - bd-abc123 (Beads ID)
        - PROJ-123 (Jira-style)

        Args:
            commits: Commits to analyze. Fetched if not provided.
            patterns: Additional regex patterns to match.

        Returns:
            Dict mapping work item IDs to related commits
        """
        if commits is None:
            commits = self.get_commits()

        default_patterns = [
            r"#(\d+)",  # GitHub issue
            r"(bd-[a-z0-9]+)",  # Beads ID
            r"([A-Z]+-\d+)",  # Jira-style
        ]

        all_patterns = default_patterns + (patterns or [])

        links: dict[str, list[CommitInfo]] = {}

        for commit in commits:
            for pattern in all_patterns:
                matches = re.findall(pattern, commit.message, re.IGNORECASE)
                for match in matches:
                    work_item_id = match if isinstance(match, str) else match[0]
                    links.setdefault(work_item_id, []).append(commit)

        return links

    def get_files_changed_since(
        self,
        ref: str,
        branch: str | None = None,
    ) -> list[str]:
        """
        Get list of files changed since a reference point.

        Args:
            ref: Git reference (commit SHA, tag, branch)
            branch: Compare against this branch

        Returns:
            List of file paths
        """
        target = branch or self.get_current_branch()

        try:
            diff = self.repo.git.diff(
                ref, target, name_only=True
            )
            return diff.strip().split("\n") if diff.strip() else []
        except Exception as e:
            raise GitServiceError(f"Failed to get diff: {e}")
