"""GitHub Projects adapter - Priority #1 integration."""

from bishop.adapters.github_projects.adapter import GitHubProjectsAdapter
from bishop.adapters.github_projects.graphql_client import (
    GitHubGraphQLClient,
    GitHubGraphQLError,
)

__all__ = [
    "GitHubProjectsAdapter",
    "GitHubGraphQLClient",
    "GitHubGraphQLError",
]
