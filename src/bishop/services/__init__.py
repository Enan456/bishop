"""Bishop business logic services."""

from bishop.services.git_service import (
    CommitGroup,
    CommitInfo,
    GitService,
    GitServiceError,
)
from bishop.services.methodology_service import (
    ComplexityLevel,
    DefinitionOfDone,
    DesignPattern,
    FeaturePlan,
    MethodologyService,
    ResearchPhase,
    StoryRole,
    UserStory,
    create_user_story,
    suggest_design_patterns,
)
from bishop.services.code_review_service import (
    CodeReviewStatus,
    ReviewSeverity,
    ReviewIssue,
    CodeReviewInfo,
    CodeRabbitService,
    create_coderabbit_service,
)
from bishop.services.workspace_service import (
    WorkspaceService,
    create_workspace_service,
)

__all__ = [
    # Git Service
    "CommitGroup",
    "CommitInfo",
    "GitService",
    "GitServiceError",
    # Methodology Service
    "ComplexityLevel",
    "DefinitionOfDone",
    "DesignPattern",
    "FeaturePlan",
    "MethodologyService",
    "ResearchPhase",
    "StoryRole",
    "UserStory",
    "create_user_story",
    "suggest_design_patterns",
    # Code Review Service (CodeRabbit)
    "CodeReviewStatus",
    "ReviewSeverity",
    "ReviewIssue",
    "CodeReviewInfo",
    "CodeRabbitService",
    "create_coderabbit_service",
    # Workspace Service
    "WorkspaceService",
    "create_workspace_service",
]
