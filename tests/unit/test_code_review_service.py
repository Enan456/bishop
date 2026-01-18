"""
Tests for CodeRabbit integration service.
"""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from bishop.services.code_review_service import (
    CodeReviewStatus,
    ReviewSeverity,
    ReviewIssue,
    CodeReviewInfo,
    CodeRabbitService,
    create_coderabbit_service,
)


class TestCodeReviewStatus:
    """Tests for CodeReviewStatus enum."""

    def test_status_values(self):
        """Test all status values exist."""
        assert CodeReviewStatus.PENDING.value == "pending"
        assert CodeReviewStatus.IN_PROGRESS.value == "in_progress"
        assert CodeReviewStatus.COMPLETED.value == "completed"
        assert CodeReviewStatus.FAILED.value == "failed"

    def test_display_name(self):
        """Test display names."""
        assert CodeReviewStatus.PENDING.display_name == "Pending"
        assert CodeReviewStatus.IN_PROGRESS.display_name == "In Progress"
        assert CodeReviewStatus.COMPLETED.display_name == "Completed"
        assert CodeReviewStatus.FAILED.display_name == "Failed"

    def test_is_terminal(self):
        """Test is_terminal property."""
        assert CodeReviewStatus.PENDING.is_terminal is False
        assert CodeReviewStatus.IN_PROGRESS.is_terminal is False
        assert CodeReviewStatus.COMPLETED.is_terminal is True
        assert CodeReviewStatus.FAILED.is_terminal is True


class TestReviewSeverity:
    """Tests for ReviewSeverity enum."""

    def test_severity_values(self):
        """Test all severity values exist."""
        assert ReviewSeverity.CRITICAL.value == "critical"
        assert ReviewSeverity.HIGH.value == "high"
        assert ReviewSeverity.MEDIUM.value == "medium"
        assert ReviewSeverity.LOW.value == "low"
        assert ReviewSeverity.INFO.value == "info"


class TestReviewIssue:
    """Tests for ReviewIssue model."""

    def test_issue_creation(self):
        """Test issue creation with required fields."""
        issue = ReviewIssue(
            file_path="src/main.py",
            message="Unused import",
        )

        assert issue.file_path == "src/main.py"
        assert issue.message == "Unused import"
        assert issue.line_number is None
        assert issue.severity == ReviewSeverity.MEDIUM
        assert issue.category == "general"
        assert issue.suggestion is None

    def test_issue_with_all_fields(self):
        """Test issue with all fields."""
        issue = ReviewIssue(
            file_path="src/auth.py",
            line_number=42,
            severity=ReviewSeverity.CRITICAL,
            category="security",
            message="SQL injection vulnerability",
            suggestion="Use parameterized queries",
        )

        assert issue.file_path == "src/auth.py"
        assert issue.line_number == 42
        assert issue.severity == ReviewSeverity.CRITICAL
        assert issue.category == "security"
        assert issue.message == "SQL injection vulnerability"
        assert issue.suggestion == "Use parameterized queries"


class TestCodeReviewInfo:
    """Tests for CodeReviewInfo model."""

    def test_info_creation_defaults(self):
        """Test info creation with defaults."""
        info = CodeReviewInfo(
            pr_number=123,
            pr_url="https://github.com/owner/repo/pull/123",
            repo="owner/repo",
        )

        assert info.pr_number == 123
        assert info.pr_url == "https://github.com/owner/repo/pull/123"
        assert info.repo == "owner/repo"
        assert info.review_id is None
        assert info.status == CodeReviewStatus.PENDING
        assert info.summary is None
        assert info.issues_found == 0
        assert info.issues == []
        assert info.suggestions == []
        assert info.files_reviewed == 0
        assert info.lines_reviewed == 0

    def test_info_with_completed_review(self):
        """Test info with completed review."""
        info = CodeReviewInfo(
            pr_number=123,
            pr_url="https://github.com/owner/repo/pull/123",
            repo="owner/repo",
            review_id="rev-123",
            status=CodeReviewStatus.COMPLETED,
            summary="Good PR with minor issues",
            issues_found=2,
            files_reviewed=5,
            lines_reviewed=150,
        )

        assert info.status == CodeReviewStatus.COMPLETED
        assert info.is_complete is True
        assert info.issues_found == 2

    def test_is_complete_property(self):
        """Test is_complete property."""
        pending = CodeReviewInfo(
            pr_number=1,
            pr_url="url",
            repo="repo",
            status=CodeReviewStatus.PENDING,
        )
        assert pending.is_complete is False

        completed = CodeReviewInfo(
            pr_number=1,
            pr_url="url",
            repo="repo",
            status=CodeReviewStatus.COMPLETED,
        )
        assert completed.is_complete is True

    def test_has_critical_issues(self):
        """Test has_critical_issues property."""
        info_no_issues = CodeReviewInfo(
            pr_number=1,
            pr_url="url",
            repo="repo",
        )
        assert info_no_issues.has_critical_issues is False

        info_with_critical = CodeReviewInfo(
            pr_number=1,
            pr_url="url",
            repo="repo",
            issues=[
                ReviewIssue(file_path="a.py", message="x", severity=ReviewSeverity.CRITICAL),
            ],
        )
        assert info_with_critical.has_critical_issues is True

        info_with_high = CodeReviewInfo(
            pr_number=1,
            pr_url="url",
            repo="repo",
            issues=[
                ReviewIssue(file_path="a.py", message="x", severity=ReviewSeverity.HIGH),
            ],
        )
        assert info_with_high.has_critical_issues is True

        info_with_medium = CodeReviewInfo(
            pr_number=1,
            pr_url="url",
            repo="repo",
            issues=[
                ReviewIssue(file_path="a.py", message="x", severity=ReviewSeverity.MEDIUM),
            ],
        )
        assert info_with_medium.has_critical_issues is False

    def test_issues_by_severity(self):
        """Test issues_by_severity property."""
        info = CodeReviewInfo(
            pr_number=1,
            pr_url="url",
            repo="repo",
            issues=[
                ReviewIssue(file_path="a.py", message="1", severity=ReviewSeverity.CRITICAL),
                ReviewIssue(file_path="b.py", message="2", severity=ReviewSeverity.MEDIUM),
                ReviewIssue(file_path="c.py", message="3", severity=ReviewSeverity.MEDIUM),
            ],
        )

        by_severity = info.issues_by_severity

        assert len(by_severity[ReviewSeverity.CRITICAL]) == 1
        assert len(by_severity[ReviewSeverity.MEDIUM]) == 2
        assert ReviewSeverity.LOW not in by_severity

    def test_to_markdown_summary(self):
        """Test markdown summary generation."""
        info = CodeReviewInfo(
            pr_number=123,
            pr_url="https://github.com/owner/repo/pull/123",
            repo="owner/repo",
            status=CodeReviewStatus.COMPLETED,
            summary="Overall good code quality",
            issues_found=1,
            files_reviewed=3,
            issues=[
                ReviewIssue(
                    file_path="src/main.py",
                    line_number=10,
                    message="Unused import",
                    severity=ReviewSeverity.LOW,
                ),
            ],
            suggestions=["Consider adding more tests"],
        )

        markdown = info.to_markdown_summary()

        assert "## Code Review Summary" in markdown
        assert "Completed" in markdown
        assert "#123" in markdown
        assert "Files Reviewed:** 3" in markdown
        assert "Overall good code quality" in markdown
        assert "src/main.py:10" in markdown
        assert "Consider adding more tests" in markdown


class TestCodeRabbitService:
    """Tests for CodeRabbitService."""

    def test_service_creation_no_key(self):
        """Test service creation without API key."""
        service = CodeRabbitService()

        assert service.api_key is None
        assert service._client is None

    def test_service_creation_with_key(self):
        """Test service creation with API key."""
        service = CodeRabbitService(api_key="test-key")

        assert service.api_key == "test-key"

    @pytest.mark.asyncio
    async def test_trigger_review(self):
        """Test trigger_review method."""
        service = CodeRabbitService()

        info = await service.trigger_review("owner/repo", 123)

        assert info.pr_number == 123
        assert info.pr_url == "https://github.com/owner/repo/pull/123"
        assert info.repo == "owner/repo"
        assert info.status == CodeReviewStatus.PENDING

    @pytest.mark.asyncio
    async def test_get_review_status_fallback(self):
        """Test get_review_status returns pending on errors."""
        service = CodeRabbitService()

        # Without mocking the HTTP call, it will fail and return pending
        info = await service.get_review_status("owner/repo", 123)

        assert info.status == CodeReviewStatus.PENDING

    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing the service."""
        service = CodeRabbitService()

        # Should not raise even if client is None
        await service.close()
        assert service._client is None

    def test_parse_review_response(self):
        """Test parsing API response."""
        service = CodeRabbitService()

        data = {
            "id": "rev-123",
            "status": "completed",
            "summary": "Good PR",
            "issues": [
                {
                    "file": "src/main.py",
                    "line": 10,
                    "severity": "medium",
                    "category": "quality",
                    "message": "Unused variable",
                    "suggestion": "Remove it",
                },
            ],
            "suggestions": ["Add tests"],
            "files_reviewed": 3,
            "lines_reviewed": 100,
            "created_at": "2024-01-15T10:00:00Z",
            "completed_at": "2024-01-15T10:05:00Z",
        }

        info = service._parse_review_response(
            data, 123, "https://github.com/owner/repo/pull/123", "owner/repo"
        )

        assert info.review_id == "rev-123"
        assert info.status == CodeReviewStatus.COMPLETED
        assert info.summary == "Good PR"
        assert len(info.issues) == 1
        assert info.issues[0].file_path == "src/main.py"
        assert info.issues[0].severity == ReviewSeverity.MEDIUM
        assert info.files_reviewed == 3
        assert len(info.suggestions) == 1

    def test_parse_review_response_invalid_status(self):
        """Test parsing with invalid status falls back to pending."""
        service = CodeRabbitService()

        data = {"status": "invalid_status"}

        info = service._parse_review_response(data, 1, "url", "repo")

        assert info.status == CodeReviewStatus.PENDING


class TestCreateCoderabbitService:
    """Tests for factory function."""

    def test_create_without_key(self):
        """Test factory without key."""
        service = create_coderabbit_service()

        assert isinstance(service, CodeRabbitService)
        assert service.api_key is None

    def test_create_with_key(self):
        """Test factory with key."""
        service = create_coderabbit_service(api_key="my-key")

        assert service.api_key == "my-key"
