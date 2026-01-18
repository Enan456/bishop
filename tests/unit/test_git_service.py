"""
Tests for Git service.
"""

import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

from bishop.services.git_service import (
    CommitGroup,
    CommitInfo,
    GitService,
    GitServiceError,
)


class TestCommitInfo:
    """Tests for CommitInfo dataclass."""

    def test_create_commit_info(self):
        """Test creating a CommitInfo."""
        commit = CommitInfo(
            sha="abc123def456",
            short_sha="abc123de",
            message="feat(auth): add login form\n\nAdded new login form component.",
            subject="feat(auth): add login form",
            body="Added new login form component.",
            author_name="Test Author",
            author_email="test@example.com",
            authored_date=datetime(2024, 1, 15, 10, 0, 0),
            files_changed=3,
            insertions=100,
            deletions=20,
            files=["src/login.py", "tests/test_login.py"],
        )

        assert commit.sha == "abc123def456"
        assert commit.short_sha == "abc123de"
        assert commit.author_name == "Test Author"
        assert commit.files_changed == 3

    def test_is_merge_true(self):
        """Test is_merge for merge commits."""
        commit = CommitInfo(
            sha="abc123",
            short_sha="abc123",
            message="Merge branch 'feature' into main",
            subject="Merge branch 'feature' into main",
            body="",
            author_name="Test",
            author_email="test@example.com",
            authored_date=datetime.now(),
            files_changed=0,
            insertions=0,
            deletions=0,
        )

        assert commit.is_merge is True

    def test_is_merge_false(self):
        """Test is_merge for regular commits."""
        commit = CommitInfo(
            sha="abc123",
            short_sha="abc123",
            message="feat: add feature",
            subject="feat: add feature",
            body="",
            author_name="Test",
            author_email="test@example.com",
            authored_date=datetime.now(),
            files_changed=0,
            insertions=0,
            deletions=0,
        )

        assert commit.is_merge is False

    def test_is_conventional_true(self):
        """Test is_conventional for conventional commits."""
        for subject in [
            "feat: add feature",
            "fix(auth): fix login bug",
            "docs: update readme",
            "refactor!: breaking change",
            "chore(deps): update dependencies",
        ]:
            commit = CommitInfo(
                sha="abc123",
                short_sha="abc123",
                message=subject,
                subject=subject,
                body="",
                author_name="Test",
                author_email="test@example.com",
                authored_date=datetime.now(),
                files_changed=0,
                insertions=0,
                deletions=0,
            )
            assert commit.is_conventional is True, f"Failed for: {subject}"

    def test_is_conventional_false(self):
        """Test is_conventional for non-conventional commits."""
        commit = CommitInfo(
            sha="abc123",
            short_sha="abc123",
            message="Added new feature",
            subject="Added new feature",
            body="",
            author_name="Test",
            author_email="test@example.com",
            authored_date=datetime.now(),
            files_changed=0,
            insertions=0,
            deletions=0,
        )

        assert commit.is_conventional is False

    def test_commit_type(self):
        """Test extracting commit type."""
        commit = CommitInfo(
            sha="abc123",
            short_sha="abc123",
            message="feat(auth): add login",
            subject="feat(auth): add login",
            body="",
            author_name="Test",
            author_email="test@example.com",
            authored_date=datetime.now(),
            files_changed=0,
            insertions=0,
            deletions=0,
        )

        assert commit.commit_type == "feat"

    def test_commit_scope(self):
        """Test extracting commit scope."""
        commit = CommitInfo(
            sha="abc123",
            short_sha="abc123",
            message="feat(auth): add login",
            subject="feat(auth): add login",
            body="",
            author_name="Test",
            author_email="test@example.com",
            authored_date=datetime.now(),
            files_changed=0,
            insertions=0,
            deletions=0,
        )

        assert commit.commit_scope == "auth"

    def test_commit_scope_none(self):
        """Test commit without scope."""
        commit = CommitInfo(
            sha="abc123",
            short_sha="abc123",
            message="feat: add login",
            subject="feat: add login",
            body="",
            author_name="Test",
            author_email="test@example.com",
            authored_date=datetime.now(),
            files_changed=0,
            insertions=0,
            deletions=0,
        )

        assert commit.commit_scope is None


class TestCommitGroup:
    """Tests for CommitGroup dataclass."""

    def test_create_commit_group(self):
        """Test creating a CommitGroup."""
        commits = [
            CommitInfo(
                sha="abc123",
                short_sha="abc123",
                message="feat: feature 1",
                subject="feat: feature 1",
                body="",
                author_name="Author 1",
                author_email="author1@example.com",
                authored_date=datetime(2024, 1, 15, 10, 0, 0),
                files_changed=5,
                insertions=100,
                deletions=20,
            ),
            CommitInfo(
                sha="def456",
                short_sha="def456",
                message="fix: bug fix",
                subject="fix: bug fix",
                body="",
                author_name="Author 2",
                author_email="author2@example.com",
                authored_date=datetime(2024, 1, 16, 11, 0, 0),
                files_changed=2,
                insertions=30,
                deletions=10,
            ),
        ]

        group = CommitGroup(
            start_index=0,
            end_index=1,
            commits=commits,
        )

        assert group.total_files_changed == 7
        assert group.total_insertions == 130
        assert group.total_deletions == 30
        assert len(group.authors) == 2
        assert "Author 1" in group.authors
        assert "Author 2" in group.authors

    def test_date_range(self):
        """Test getting date range of commit group."""
        commits = [
            CommitInfo(
                sha="abc123",
                short_sha="abc123",
                message="first",
                subject="first",
                body="",
                author_name="Author",
                author_email="author@example.com",
                authored_date=datetime(2024, 1, 10),
                files_changed=0,
                insertions=0,
                deletions=0,
            ),
            CommitInfo(
                sha="def456",
                short_sha="def456",
                message="last",
                subject="last",
                body="",
                author_name="Author",
                author_email="author@example.com",
                authored_date=datetime(2024, 1, 20),
                files_changed=0,
                insertions=0,
                deletions=0,
            ),
        ]

        group = CommitGroup(start_index=0, end_index=1, commits=commits)
        start, end = group.date_range

        assert start == datetime(2024, 1, 10)
        assert end == datetime(2024, 1, 20)


class TestGitService:
    """Tests for GitService."""

    def test_get_commit_interval_many_commits(self):
        """Test interval for 15+ commits."""
        assert GitService.get_commit_interval(15) == 5
        assert GitService.get_commit_interval(20) == 5
        assert GitService.get_commit_interval(100) == 5

    def test_get_commit_interval_moderate_commits(self):
        """Test interval for 6-14 commits."""
        assert GitService.get_commit_interval(6) == 3
        assert GitService.get_commit_interval(10) == 3
        assert GitService.get_commit_interval(14) == 3

    def test_get_commit_interval_few_commits(self):
        """Test interval for 1-5 commits."""
        assert GitService.get_commit_interval(1) == 1
        assert GitService.get_commit_interval(3) == 1
        assert GitService.get_commit_interval(5) == 1

    def test_group_commits(self):
        """Test grouping commits."""
        service = GitService()

        commits = [
            CommitInfo(
                sha=f"sha{i}",
                short_sha=f"sha{i}",
                message=f"commit {i}",
                subject=f"commit {i}",
                body="",
                author_name="Author",
                author_email="author@example.com",
                authored_date=datetime.now(),
                files_changed=1,
                insertions=10,
                deletions=5,
            )
            for i in range(10)
        ]

        groups = service.group_commits(commits=commits)

        # 10 commits should use interval of 3
        assert len(groups) == 4  # 3 + 3 + 3 + 1
        assert len(groups[0].commits) == 3
        assert len(groups[1].commits) == 3
        assert len(groups[2].commits) == 3
        assert len(groups[3].commits) == 1

    def test_group_commits_with_custom_interval(self):
        """Test grouping commits with custom interval."""
        service = GitService()

        commits = [
            CommitInfo(
                sha=f"sha{i}",
                short_sha=f"sha{i}",
                message=f"commit {i}",
                subject=f"commit {i}",
                body="",
                author_name="Author",
                author_email="author@example.com",
                authored_date=datetime.now(),
                files_changed=1,
                insertions=10,
                deletions=5,
            )
            for i in range(10)
        ]

        groups = service.group_commits(commits=commits, interval=5)

        assert len(groups) == 2
        assert len(groups[0].commits) == 5
        assert len(groups[1].commits) == 5

    def test_generate_group_summary(self):
        """Test generating summary for a commit group."""
        service = GitService()

        commits = [
            CommitInfo(
                sha="abc123",
                short_sha="abc123",
                message="feat(auth): add login",
                subject="feat(auth): add login",
                body="",
                author_name="Developer",
                author_email="dev@example.com",
                authored_date=datetime(2024, 1, 15, 10, 0, 0),
                files_changed=3,
                insertions=100,
                deletions=20,
            ),
            CommitInfo(
                sha="def456",
                short_sha="def456",
                message="fix: bug fix",
                subject="fix: bug fix",
                body="",
                author_name="Developer",
                author_email="dev@example.com",
                authored_date=datetime(2024, 1, 15, 11, 0, 0),
                files_changed=1,
                insertions=5,
                deletions=2,
            ),
        ]

        group = CommitGroup(start_index=0, end_index=1, commits=commits)
        summary = service.generate_group_summary(group)

        assert "## Commits 1-2" in summary
        assert "+105/-22 lines" in summary
        assert "4 files" in summary
        assert "Features" in summary
        assert "Bug Fixes" in summary
        assert "add login" in summary
        assert "abc123" in summary

    def test_link_commits_to_work_items(self):
        """Test linking commits to work items."""
        service = GitService()

        commits = [
            CommitInfo(
                sha="abc123",
                short_sha="abc123",
                message="fix: resolve issue #42",
                subject="fix: resolve issue #42",
                body="",
                author_name="Dev",
                author_email="dev@example.com",
                authored_date=datetime.now(),
                files_changed=1,
                insertions=10,
                deletions=5,
            ),
            CommitInfo(
                sha="def456",
                short_sha="def456",
                message="feat: implement bd-abc123 feature",
                subject="feat: implement bd-abc123 feature",
                body="",
                author_name="Dev",
                author_email="dev@example.com",
                authored_date=datetime.now(),
                files_changed=2,
                insertions=50,
                deletions=10,
            ),
            CommitInfo(
                sha="ghi789",
                short_sha="ghi789",
                message="fix: PROJ-123 jira ticket",
                subject="fix: PROJ-123 jira ticket",
                body="",
                author_name="Dev",
                author_email="dev@example.com",
                authored_date=datetime.now(),
                files_changed=1,
                insertions=5,
                deletions=2,
            ),
        ]

        links = service.link_commits_to_work_items(commits=commits)

        assert "42" in links  # GitHub issue
        assert "bd-abc123" in links  # Beads ID
        assert "PROJ-123" in links  # Jira-style


class TestGitServiceIntegration:
    """Integration tests for GitService (requires real Git repo)."""

    @pytest.fixture
    def mock_repo(self, tmp_path):
        """Create a mock Git repository."""
        # Create a mock Repo object
        mock_repo = MagicMock()
        mock_repo.active_branch.name = "main"

        # Mock iter_commits to return some commits
        mock_commit = MagicMock()
        mock_commit.hexsha = "abc123def456789"
        mock_commit.message = "feat: test commit\n\nTest body"
        mock_commit.author.name = "Test Author"
        mock_commit.author.email = "test@example.com"
        mock_commit.authored_date = 1705320000  # Unix timestamp
        mock_commit.stats.total = {"files": 2, "insertions": 50, "deletions": 10}
        mock_commit.stats.files = {"file1.py": {}, "file2.py": {}}

        mock_repo.iter_commits.return_value = [mock_commit]

        return mock_repo

    def test_is_git_repo_true(self, mock_repo, tmp_path):
        """Test is_git_repo returns True for valid repo."""
        with patch("bishop.services.git_service.Repo", return_value=mock_repo):
            service = GitService(tmp_path)
            assert service.is_git_repo() is True

    def test_is_git_repo_false(self, tmp_path):
        """Test is_git_repo returns False for invalid repo."""
        from git.exc import InvalidGitRepositoryError

        with patch(
            "bishop.services.git_service.Repo",
            side_effect=InvalidGitRepositoryError("Not a repo"),
        ):
            service = GitService(tmp_path)
            assert service.is_git_repo() is False

    def test_get_current_branch(self, mock_repo, tmp_path):
        """Test getting current branch name."""
        with patch("bishop.services.git_service.Repo", return_value=mock_repo):
            service = GitService(tmp_path)
            assert service.get_current_branch() == "main"

    def test_get_commits(self, mock_repo, tmp_path):
        """Test getting commits from repository."""
        with patch("bishop.services.git_service.Repo", return_value=mock_repo):
            service = GitService(tmp_path)
            commits = service.get_commits()

            assert len(commits) == 1
            assert commits[0].sha == "abc123def456789"
            assert commits[0].subject == "feat: test commit"
            assert commits[0].author_name == "Test Author"
            assert commits[0].files_changed == 2
