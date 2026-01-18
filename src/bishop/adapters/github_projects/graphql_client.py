"""
GitHub GraphQL Client

Provides async interface to GitHub's GraphQL API for Projects v2.
"""

from __future__ import annotations

import httpx
from typing import Any

from bishop.config import settings


class GitHubGraphQLError(Exception):
    """Raised when GitHub GraphQL query fails."""

    def __init__(self, message: str, errors: list[dict] | None = None):
        self.errors = errors or []
        super().__init__(message)


class GitHubGraphQLClient:
    """
    Async client for GitHub's GraphQL API.

    Provides methods for querying and mutating GitHub Projects v2
    and repository data.
    """

    GITHUB_GRAPHQL_URL = "https://api.github.com/graphql"

    def __init__(self, token: str | None = None):
        """
        Initialize GitHub GraphQL client.

        Args:
            token: GitHub personal access token or app token.
                   Defaults to settings.github_token.
        """
        self.token = token or (
            settings.github_token.get_secret_value()
            if settings.github_token
            else None
        )
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def execute(
        self,
        query: str,
        variables: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Execute a GraphQL query.

        Args:
            query: GraphQL query string
            variables: Query variables

        Returns:
            Query result data

        Raises:
            GitHubGraphQLError: If the query fails
        """
        client = await self._get_client()

        payload = {"query": query}
        if variables:
            payload["variables"] = variables

        response = await client.post(self.GITHUB_GRAPHQL_URL, json=payload)
        response.raise_for_status()

        result = response.json()

        if "errors" in result:
            raise GitHubGraphQLError(
                f"GraphQL errors: {result['errors']}",
                errors=result["errors"],
            )

        return result.get("data", {})

    # Common queries for GitHub Projects v2

    async def get_viewer(self) -> dict[str, Any]:
        """Get authenticated user info."""
        query = """
        query {
            viewer {
                login
                id
                name
            }
        }
        """
        return await self.execute(query)

    async def get_repository(
        self,
        owner: str,
        name: str,
    ) -> dict[str, Any]:
        """Get repository by owner and name."""
        query = """
        query($owner: String!, $name: String!) {
            repository(owner: $owner, name: $name) {
                id
                name
                owner { login }
                description
                defaultBranchRef { name }
            }
        }
        """
        return await self.execute(query, {"owner": owner, "name": name})

    async def get_project(
        self,
        owner: str,
        project_number: int,
    ) -> dict[str, Any]:
        """
        Get a GitHub Project v2 by owner and number.

        Args:
            owner: Organization or user login
            project_number: Project number

        Returns:
            Project data including fields and items
        """
        query = """
        query($owner: String!, $number: Int!) {
            organization(login: $owner) {
                projectV2(number: $number) {
                    id
                    title
                    number
                    shortDescription
                    closed
                    fields(first: 20) {
                        nodes {
                            ... on ProjectV2Field {
                                id
                                name
                            }
                            ... on ProjectV2SingleSelectField {
                                id
                                name
                                options { id name }
                            }
                        }
                    }
                    items(first: 100) {
                        nodes {
                            id
                            type
                            content {
                                ... on Issue {
                                    id
                                    number
                                    title
                                    body
                                    state
                                    labels(first: 10) {
                                        nodes { name }
                                    }
                                    assignees(first: 5) {
                                        nodes { login }
                                    }
                                }
                                ... on DraftIssue {
                                    title
                                    body
                                }
                            }
                            fieldValues(first: 10) {
                                nodes {
                                    ... on ProjectV2ItemFieldTextValue {
                                        text
                                        field { ... on ProjectV2Field { name } }
                                    }
                                    ... on ProjectV2ItemFieldSingleSelectValue {
                                        name
                                        field { ... on ProjectV2SingleSelectField { name } }
                                    }
                                    ... on ProjectV2ItemFieldNumberValue {
                                        number
                                        field { ... on ProjectV2Field { name } }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        """
        return await self.execute(query, {"owner": owner, "number": project_number})

    async def get_repository_issues(
        self,
        owner: str,
        repo: str,
        state: str = "OPEN",
        first: int = 50,
        after: str | None = None,
    ) -> dict[str, Any]:
        """
        Get issues from a repository.

        Args:
            owner: Repository owner
            repo: Repository name
            state: Issue state filter (OPEN, CLOSED)
            first: Number of issues to fetch
            after: Cursor for pagination

        Returns:
            Issues with pagination info
        """
        query = """
        query($owner: String!, $repo: String!, $states: [IssueState!], $first: Int!, $after: String) {
            repository(owner: $owner, name: $repo) {
                issues(states: $states, first: $first, after: $after, orderBy: {field: UPDATED_AT, direction: DESC}) {
                    pageInfo {
                        hasNextPage
                        endCursor
                    }
                    nodes {
                        id
                        number
                        title
                        body
                        state
                        createdAt
                        updatedAt
                        closedAt
                        labels(first: 10) {
                            nodes { name color }
                        }
                        assignees(first: 5) {
                            nodes { login }
                        }
                        milestone { title number }
                        author { login }
                    }
                }
            }
        }
        """
        states = [state] if state else ["OPEN"]
        return await self.execute(
            query,
            {
                "owner": owner,
                "repo": repo,
                "states": states,
                "first": first,
                "after": after,
            },
        )

    async def get_repository_commits(
        self,
        owner: str,
        repo: str,
        branch: str | None = None,
        first: int = 100,
        after: str | None = None,
    ) -> dict[str, Any]:
        """
        Get commits from a repository.

        Args:
            owner: Repository owner
            repo: Repository name
            branch: Branch name (defaults to default branch)
            first: Number of commits to fetch
            after: Cursor for pagination

        Returns:
            Commits with pagination info
        """
        query = """
        query($owner: String!, $repo: String!, $first: Int!, $after: String, $refName: String) {
            repository(owner: $owner, name: $repo) {
                ref(qualifiedName: $refName) {
                    target {
                        ... on Commit {
                            history(first: $first, after: $after) {
                                pageInfo {
                                    hasNextPage
                                    endCursor
                                }
                                nodes {
                                    oid
                                    message
                                    committedDate
                                    author {
                                        name
                                        email
                                        user { login }
                                    }
                                    additions
                                    deletions
                                    changedFilesIfAvailable
                                }
                            }
                        }
                    }
                }
                defaultBranchRef {
                    name
                }
            }
        }
        """
        ref_name = f"refs/heads/{branch}" if branch else None
        return await self.execute(
            query,
            {
                "owner": owner,
                "repo": repo,
                "first": first,
                "after": after,
                "refName": ref_name,
            },
        )

    async def create_issue(
        self,
        repo_id: str,
        title: str,
        body: str | None = None,
        label_ids: list[str] | None = None,
        assignee_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Create a new issue in a repository.

        Args:
            repo_id: Repository node ID
            title: Issue title
            body: Issue body (optional)
            label_ids: Label node IDs (optional)
            assignee_ids: Assignee node IDs (optional)

        Returns:
            Created issue data
        """
        mutation = """
        mutation($input: CreateIssueInput!) {
            createIssue(input: $input) {
                issue {
                    id
                    number
                    title
                    body
                    state
                    url
                }
            }
        }
        """
        input_data: dict[str, Any] = {
            "repositoryId": repo_id,
            "title": title,
        }
        if body:
            input_data["body"] = body
        if label_ids:
            input_data["labelIds"] = label_ids
        if assignee_ids:
            input_data["assigneeIds"] = assignee_ids

        return await self.execute(mutation, {"input": input_data})

    async def update_issue(
        self,
        issue_id: str,
        title: str | None = None,
        body: str | None = None,
        state: str | None = None,
    ) -> dict[str, Any]:
        """
        Update an existing issue.

        Args:
            issue_id: Issue node ID
            title: New title (optional)
            body: New body (optional)
            state: New state: OPEN or CLOSED (optional)

        Returns:
            Updated issue data
        """
        mutation = """
        mutation($input: UpdateIssueInput!) {
            updateIssue(input: $input) {
                issue {
                    id
                    number
                    title
                    body
                    state
                }
            }
        }
        """
        input_data: dict[str, Any] = {"id": issue_id}
        if title:
            input_data["title"] = title
        if body:
            input_data["body"] = body
        if state:
            input_data["state"] = state

        return await self.execute(mutation, {"input": input_data})

    async def add_issue_to_project(
        self,
        project_id: str,
        issue_id: str,
    ) -> dict[str, Any]:
        """
        Add an issue to a GitHub Project v2.

        Args:
            project_id: Project node ID
            issue_id: Issue node ID

        Returns:
            Project item data
        """
        mutation = """
        mutation($input: AddProjectV2ItemByIdInput!) {
            addProjectV2ItemById(input: $input) {
                item {
                    id
                    type
                }
            }
        }
        """
        return await self.execute(
            mutation,
            {"input": {"projectId": project_id, "contentId": issue_id}},
        )
