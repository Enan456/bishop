"""
CodeRabbit Integration Service

Provides automatic code review integration with CodeRabbit for PR reviews.
CodeRabbit reviews are triggered automatically when PRs are opened.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

import httpx
from pydantic import BaseModel, Field


class CodeReviewStatus(str, Enum):
    """Status of a code review."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"

    @property
    def display_name(self) -> str:
        """Get human-readable display name."""
        return self.value.replace("_", " ").title()

    @property
    def is_terminal(self) -> bool:
        """Check if this is a terminal state."""
        return self in (CodeReviewStatus.COMPLETED, CodeReviewStatus.FAILED)


class ReviewSeverity(str, Enum):
    """Severity levels for review issues."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ReviewIssue(BaseModel):
    """An issue found during code review."""

    file_path: str = Field(description="File path where issue was found")
    line_number: int | None = Field(default=None, description="Line number")
    severity: ReviewSeverity = Field(default=ReviewSeverity.MEDIUM, description="Issue severity")
    category: str = Field(default="general", description="Issue category")
    message: str = Field(description="Issue description")
    suggestion: str | None = Field(default=None, description="Suggested fix")


class CodeReviewInfo(BaseModel):
    """Information about a code review from CodeRabbit."""

    pr_number: int = Field(description="Pull request number")
    pr_url: str = Field(description="Pull request URL")
    repo: str = Field(description="Repository (owner/name)")
    review_id: str | None = Field(default=None, description="CodeRabbit review ID")
    status: CodeReviewStatus = Field(
        default=CodeReviewStatus.PENDING, description="Review status"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow, description="Review creation timestamp"
    )
    completed_at: datetime | None = Field(default=None, description="Review completion timestamp")
    summary: str | None = Field(default=None, description="Review summary")
    issues_found: int = Field(default=0, ge=0, description="Number of issues found")
    issues: list[ReviewIssue] = Field(default_factory=list, description="List of review issues")
    suggestions: list[str] = Field(default_factory=list, description="General suggestions")

    # Review metrics
    files_reviewed: int = Field(default=0, ge=0, description="Number of files reviewed")
    lines_reviewed: int = Field(default=0, ge=0, description="Lines of code reviewed")

    @property
    def is_complete(self) -> bool:
        """Check if review is complete."""
        return self.status.is_terminal

    @property
    def has_critical_issues(self) -> bool:
        """Check if there are critical issues."""
        return any(
            issue.severity in (ReviewSeverity.CRITICAL, ReviewSeverity.HIGH)
            for issue in self.issues
        )

    @property
    def issues_by_severity(self) -> dict[ReviewSeverity, list[ReviewIssue]]:
        """Group issues by severity."""
        result: dict[ReviewSeverity, list[ReviewIssue]] = {}
        for issue in self.issues:
            if issue.severity not in result:
                result[issue.severity] = []
            result[issue.severity].append(issue)
        return result

    def to_markdown_summary(self) -> str:
        """Generate markdown summary of review."""
        lines = [
            f"## Code Review Summary",
            f"",
            f"**Status:** {self.status.display_name}",
            f"**PR:** [#{self.pr_number}]({self.pr_url})",
            f"**Files Reviewed:** {self.files_reviewed}",
            f"**Issues Found:** {self.issues_found}",
            f"",
        ]

        if self.summary:
            lines.extend([f"### Summary", f"", self.summary, f""])

        if self.issues:
            lines.extend([f"### Issues", f""])
            for severity in ReviewSeverity:
                severity_issues = [i for i in self.issues if i.severity == severity]
                if severity_issues:
                    lines.append(f"#### {severity.value.upper()} ({len(severity_issues)})")
                    for issue in severity_issues:
                        location = f"`{issue.file_path}"
                        if issue.line_number:
                            location += f":{issue.line_number}"
                        location += "`"
                        lines.append(f"- {location}: {issue.message}")
                    lines.append("")

        if self.suggestions:
            lines.extend([f"### Suggestions", f""])
            for suggestion in self.suggestions:
                lines.append(f"- {suggestion}")

        return "\n".join(lines)


class CodeRabbitService:
    """
    Service for CodeRabbit integration.

    CodeRabbit automatically reviews PRs when they are opened.
    This service tracks and retrieves review information.
    """

    # CodeRabbit API base URL
    BASE_URL = "https://api.coderabbit.ai"

    def __init__(self, api_key: str | None = None):
        """
        Initialize CodeRabbit service.

        Args:
            api_key: CodeRabbit API key (optional for basic operations)
        """
        self.api_key = api_key
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            headers = {
                "Accept": "application/json",
                "Content-Type": "application/json",
            }
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"

            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers=headers,
                timeout=30.0,
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def trigger_review(self, repo: str, pr_number: int) -> CodeReviewInfo:
        """
        Trigger or track a CodeRabbit review for a PR.

        CodeRabbit automatically reviews PRs on creation, so this method
        primarily creates a tracking record for the review.

        Args:
            repo: Repository in owner/name format
            pr_number: Pull request number

        Returns:
            CodeReviewInfo tracking object
        """
        pr_url = f"https://github.com/{repo}/pull/{pr_number}"

        return CodeReviewInfo(
            pr_number=pr_number,
            pr_url=pr_url,
            repo=repo,
            status=CodeReviewStatus.PENDING,
            created_at=datetime.utcnow(),
        )

    async def get_review_status(self, repo: str, pr_number: int) -> CodeReviewInfo:
        """
        Get the status of a CodeRabbit review.

        Args:
            repo: Repository in owner/name format
            pr_number: Pull request number

        Returns:
            CodeReviewInfo with current status
        """
        pr_url = f"https://github.com/{repo}/pull/{pr_number}"

        try:
            client = await self._get_client()

            # Make API call to check review status
            response = await client.get(f"/repos/{repo}/pulls/{pr_number}/review")

            if response.status_code == 200:
                data = response.json()
                return self._parse_review_response(data, pr_number, pr_url, repo)

            # If API call fails, return pending status
            return CodeReviewInfo(
                pr_number=pr_number,
                pr_url=pr_url,
                repo=repo,
                status=CodeReviewStatus.PENDING,
            )

        except httpx.HTTPError:
            # Return pending on network errors
            return CodeReviewInfo(
                pr_number=pr_number,
                pr_url=pr_url,
                repo=repo,
                status=CodeReviewStatus.PENDING,
            )

    async def get_review_by_id(self, review_id: str) -> CodeReviewInfo | None:
        """
        Get a review by its CodeRabbit review ID.

        Args:
            review_id: CodeRabbit review ID

        Returns:
            CodeReviewInfo or None if not found
        """
        try:
            client = await self._get_client()
            response = await client.get(f"/reviews/{review_id}")

            if response.status_code == 200:
                data = response.json()
                return self._parse_review_response(
                    data,
                    data.get("pr_number", 0),
                    data.get("pr_url", ""),
                    data.get("repo", ""),
                )
            return None

        except httpx.HTTPError:
            return None

    def _parse_review_response(
        self,
        data: dict[str, Any],
        pr_number: int,
        pr_url: str,
        repo: str,
    ) -> CodeReviewInfo:
        """Parse API response into CodeReviewInfo."""
        status_str = data.get("status", "pending")
        try:
            status = CodeReviewStatus(status_str)
        except ValueError:
            status = CodeReviewStatus.PENDING

        # Parse issues
        issues = []
        for issue_data in data.get("issues", []):
            try:
                severity = ReviewSeverity(issue_data.get("severity", "medium"))
            except ValueError:
                severity = ReviewSeverity.MEDIUM

            issues.append(
                ReviewIssue(
                    file_path=issue_data.get("file", "unknown"),
                    line_number=issue_data.get("line"),
                    severity=severity,
                    category=issue_data.get("category", "general"),
                    message=issue_data.get("message", ""),
                    suggestion=issue_data.get("suggestion"),
                )
            )

        # Parse timestamps
        created_at = datetime.utcnow()
        completed_at = None
        if data.get("created_at"):
            try:
                created_at = datetime.fromisoformat(
                    data["created_at"].replace("Z", "+00:00")
                )
            except (ValueError, AttributeError):
                pass
        if data.get("completed_at"):
            try:
                completed_at = datetime.fromisoformat(
                    data["completed_at"].replace("Z", "+00:00")
                )
            except (ValueError, AttributeError):
                pass

        return CodeReviewInfo(
            pr_number=pr_number,
            pr_url=pr_url,
            repo=repo,
            review_id=data.get("id"),
            status=status,
            created_at=created_at,
            completed_at=completed_at,
            summary=data.get("summary"),
            issues_found=len(issues),
            issues=issues,
            suggestions=data.get("suggestions", []),
            files_reviewed=data.get("files_reviewed", 0),
            lines_reviewed=data.get("lines_reviewed", 0),
        )

    async def wait_for_completion(
        self,
        repo: str,
        pr_number: int,
        timeout_seconds: int = 300,
        poll_interval: int = 10,
    ) -> CodeReviewInfo:
        """
        Wait for a review to complete with polling.

        Args:
            repo: Repository in owner/name format
            pr_number: Pull request number
            timeout_seconds: Maximum wait time
            poll_interval: Seconds between status checks

        Returns:
            Final CodeReviewInfo

        Raises:
            TimeoutError: If review doesn't complete within timeout
        """
        import asyncio

        start_time = datetime.utcnow()

        while True:
            review = await self.get_review_status(repo, pr_number)

            if review.is_complete:
                return review

            elapsed = (datetime.utcnow() - start_time).total_seconds()
            if elapsed >= timeout_seconds:
                raise TimeoutError(
                    f"Review for {repo}#{pr_number} did not complete within {timeout_seconds}s"
                )

            await asyncio.sleep(poll_interval)


# Convenience function for creating service instance
def create_coderabbit_service(api_key: str | None = None) -> CodeRabbitService:
    """Create a CodeRabbit service instance."""
    return CodeRabbitService(api_key=api_key)
