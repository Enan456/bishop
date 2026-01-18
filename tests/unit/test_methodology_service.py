"""
Tests for Bishop Methodology Service.
"""

import pytest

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
from bishop.models.work_item import WorkItemType, WorkItemStatus


class TestStoryRole:
    """Tests for StoryRole enum."""

    def test_developer_role(self):
        """Test developer role."""
        assert StoryRole.DEVELOPER.value == "developer"

    def test_data_scientist_role(self):
        """Test data scientist role."""
        assert StoryRole.DATA_SCIENTIST.value == "data scientist"

    def test_user_role(self):
        """Test user role."""
        assert StoryRole.USER.value == "user"


class TestComplexityLevel:
    """Tests for ComplexityLevel enum."""

    def test_simple(self):
        """Test simple complexity."""
        assert ComplexityLevel.SIMPLE.value == "simple"

    def test_moderate(self):
        """Test moderate complexity."""
        assert ComplexityLevel.MODERATE.value == "moderate"

    def test_complex(self):
        """Test complex complexity."""
        assert ComplexityLevel.COMPLEX.value == "complex"


class TestDesignPattern:
    """Tests for DesignPattern enum."""

    def test_factory(self):
        """Test factory pattern."""
        assert DesignPattern.FACTORY.value == "Factory Method"

    def test_adapter(self):
        """Test adapter pattern."""
        assert DesignPattern.ADAPTER.value == "Adapter"

    def test_observer(self):
        """Test observer pattern."""
        assert DesignPattern.OBSERVER.value == "Observer"


class TestDefinitionOfDone:
    """Tests for DefinitionOfDone."""

    def test_standard_dod(self):
        """Test standard DoD creation."""
        dod = DefinitionOfDone.standard()

        assert len(dod.items) == 6
        assert "Code complete" in dod.items[0]
        assert "Unit tests" in dod.items[1]
        assert "Merged to main" in dod.items[-1]

    def test_dod_with_security(self):
        """Test DoD with security requirements."""
        dod = DefinitionOfDone.with_security()

        assert len(dod.items) == 8
        assert any("Security review" in item for item in dod.items)
        assert any("vulnerabilities" in item for item in dod.items)

    def test_dod_with_performance(self):
        """Test DoD with performance requirements."""
        dod = DefinitionOfDone.with_performance()

        assert len(dod.items) == 8
        assert any("Performance benchmarks" in item for item in dod.items)
        assert any("regression" in item for item in dod.items)

    def test_to_markdown(self):
        """Test markdown conversion."""
        dod = DefinitionOfDone(items=["Item 1", "Item 2"])

        markdown = dod.to_markdown()

        assert "- [ ] Item 1" in markdown
        assert "- [ ] Item 2" in markdown


class TestUserStory:
    """Tests for UserStory dataclass."""

    def test_create_story(self):
        """Test creating a user story."""
        story = UserStory(
            id="story-1",
            role=StoryRole.DEVELOPER,
            capability="write unit tests",
            value="I can ensure code quality",
        )

        assert story.id == "story-1"
        assert story.role == StoryRole.DEVELOPER
        assert story.capability == "write unit tests"
        assert story.value == "I can ensure code quality"

    def test_story_statement(self):
        """Test story statement generation."""
        story = UserStory(
            id="story-1",
            role=StoryRole.USER,
            capability="login with my email",
            value="I can access my account",
        )

        statement = story.story_statement

        assert "As a user" in statement
        assert "I want login with my email" in statement
        assert "So that I can access my account" in statement

    def test_display_title_with_explicit_title(self):
        """Test display title with explicit title."""
        story = UserStory(
            id="story-1",
            role=StoryRole.DEVELOPER,
            capability="test capability",
            value="test value",
            title="Custom Title",
        )

        assert story.display_title == "Custom Title"

    def test_display_title_from_capability(self):
        """Test display title from capability."""
        story = UserStory(
            id="story-1",
            role=StoryRole.DEVELOPER,
            capability="very long capability that should be truncated",
            value="test value",
        )

        assert len(story.display_title) <= 50

    def test_to_work_item(self):
        """Test conversion to WorkItem."""
        story = UserStory(
            id="story-1",
            role=StoryRole.DEVELOPER,
            capability="implement feature",
            value="users are happy",
            acceptance_criteria=["AC 1", "AC 2"],
            story_points=5,
        )

        work_item = story.to_work_item()

        assert work_item.id == "story-1"
        assert work_item.item_type == WorkItemType.STORY
        assert work_item.status == WorkItemStatus.BACKLOG
        assert work_item.story_points == 5
        assert "bishop-generated" in work_item.labels
        assert "As a developer" in work_item.description


class TestResearchPhase:
    """Tests for ResearchPhase dataclass."""

    def test_create_research_phase(self):
        """Test creating a research phase."""
        research = ResearchPhase(
            feature_description="Implement user auth",
            key_findings=["Use OAuth 2.0", "Consider JWT"],
            recommended_approach="Use existing auth library",
            risks=["Security vulnerability", "Token expiration"],
        )

        assert research.feature_description == "Implement user auth"
        assert len(research.key_findings) == 2
        assert "OAuth 2.0" in research.key_findings[0]


class TestFeaturePlan:
    """Tests for FeaturePlan dataclass."""

    def test_create_feature_plan(self):
        """Test creating a feature plan."""
        plan = FeaturePlan(
            id="plan-1",
            title="User Authentication",
            description="Implement user auth system",
        )

        assert plan.id == "plan-1"
        assert plan.title == "User Authentication"
        assert plan.stories == []

    def test_total_story_points(self):
        """Test total story points calculation."""
        stories = [
            UserStory(id="1", role=StoryRole.DEVELOPER, capability="c1", value="v1", story_points=3),
            UserStory(id="2", role=StoryRole.DEVELOPER, capability="c2", value="v2", story_points=5),
            UserStory(id="3", role=StoryRole.DEVELOPER, capability="c3", value="v3", story_points=2),
        ]
        plan = FeaturePlan(
            id="plan-1",
            title="Test",
            description="Test plan",
            stories=stories,
        )

        assert plan.total_story_points == 10

    def test_task_count(self):
        """Test task count calculation."""
        stories = [
            UserStory(id="1", role=StoryRole.DEVELOPER, capability="c1", value="v1", tasks=["t1", "t2"]),
            UserStory(id="2", role=StoryRole.DEVELOPER, capability="c2", value="v2", tasks=["t3"]),
        ]
        plan = FeaturePlan(
            id="plan-1",
            title="Test",
            description="Test plan",
            stories=stories,
        )

        assert plan.task_count == 3


class TestMethodologyService:
    """Tests for MethodologyService."""

    def test_init(self):
        """Test service initialization."""
        service = MethodologyService()
        assert service._feature_plans == {}

    def test_create_story_basic(self):
        """Test creating a basic story."""
        service = MethodologyService()

        story = service.create_story(
            role=StoryRole.DEVELOPER,
            capability="write code",
            value="software works",
        )

        assert story.role == StoryRole.DEVELOPER
        assert story.capability == "write code"
        assert story.value == "software works"
        assert story.id is not None

    def test_create_story_with_string_role(self):
        """Test creating story with string role."""
        service = MethodologyService()

        story = service.create_story(
            role="user",
            capability="login",
            value="access account",
        )

        assert story.role == StoryRole.USER

    def test_create_story_with_invalid_role(self):
        """Test creating story with invalid role defaults to developer."""
        service = MethodologyService()

        story = service.create_story(
            role="invalid_role",
            capability="test",
            value="test",
        )

        assert story.role == StoryRole.DEVELOPER

    def test_create_story_complex_sets_security_dod(self):
        """Test complex story gets security DoD."""
        service = MethodologyService()

        story = service.create_story(
            role=StoryRole.DEVELOPER,
            capability="auth system",
            value="secure access",
            complexity=ComplexityLevel.COMPLEX,
        )

        assert len(story.definition_of_done.items) > 6

    def test_create_epic(self):
        """Test creating an epic."""
        service = MethodologyService()

        epic = service.create_epic(
            title="User Authentication",
            description="Implement complete auth system",
        )

        assert epic.title == "User Authentication"
        assert epic.item_type == WorkItemType.EPIC
        assert "bishop-generated" in epic.labels

    def test_create_epic_with_stories(self):
        """Test creating epic with stories."""
        service = MethodologyService()

        stories = [
            service.create_story(StoryRole.USER, "login", "access"),
            service.create_story(StoryRole.USER, "logout", "security"),
        ]

        epic = service.create_epic(
            title="Auth",
            description="Auth system",
            stories=stories,
        )

        assert stories[0].parent_epic_id == epic.id
        assert stories[1].parent_epic_id == epic.id

    def test_suggest_patterns_for_api(self):
        """Test pattern suggestions for API domain."""
        service = MethodologyService()

        patterns = service.suggest_patterns("api", "Create REST API")

        assert DesignPattern.FACADE in patterns or DesignPattern.ADAPTER in patterns

    def test_suggest_patterns_for_ui(self):
        """Test pattern suggestions for UI domain."""
        service = MethodologyService()

        patterns = service.suggest_patterns("ui", "Build dashboard")

        assert DesignPattern.OBSERVER in patterns or DesignPattern.COMPOSITE in patterns

    def test_suggest_patterns_with_keywords(self):
        """Test pattern suggestions based on keywords."""
        service = MethodologyService()

        # Factory for create
        patterns = service.suggest_patterns("general", "Create user objects")
        assert DesignPattern.FACTORY in patterns

        # Adapter for convert
        patterns = service.suggest_patterns("general", "Convert data formats")
        assert DesignPattern.ADAPTER in patterns

    def test_assess_complexity_simple(self):
        """Test simple complexity assessment."""
        service = MethodologyService()

        complexity = service.assess_complexity(
            feature_description="Add a button",
            estimated_files=1,
        )

        assert complexity == ComplexityLevel.SIMPLE

    def test_assess_complexity_moderate(self):
        """Test moderate complexity assessment."""
        service = MethodologyService()

        complexity = service.assess_complexity(
            feature_description="Implement feature",
            estimated_files=5,
            has_external_dependencies=True,
        )

        assert complexity in (ComplexityLevel.MODERATE, ComplexityLevel.COMPLEX)

    def test_assess_complexity_complex(self):
        """Test complex complexity assessment."""
        service = MethodologyService()

        complexity = service.assess_complexity(
            feature_description="Security authentication refactor",
            estimated_files=15,
            has_external_dependencies=True,
            requires_migration=True,
        )

        assert complexity == ComplexityLevel.COMPLEX

    def test_estimate_story_points_simple(self):
        """Test story points for simple feature."""
        service = MethodologyService()

        points = service.estimate_story_points(ComplexityLevel.SIMPLE)

        assert points in service.FIBONACCI_POINTS
        assert points <= 5

    def test_estimate_story_points_complex(self):
        """Test story points for complex feature."""
        service = MethodologyService()

        points = service.estimate_story_points(ComplexityLevel.COMPLEX)

        assert points in service.FIBONACCI_POINTS
        assert points >= 5

    def test_estimate_story_points_with_extras(self):
        """Test story points with tests and docs."""
        service = MethodologyService()

        points_without = service.estimate_story_points(
            ComplexityLevel.SIMPLE,
            has_tests=False,
            has_documentation=False,
        )
        points_with = service.estimate_story_points(
            ComplexityLevel.SIMPLE,
            has_tests=True,
            has_documentation=True,
        )

        assert points_with >= points_without

    def test_create_feature_plan(self):
        """Test creating a feature plan."""
        service = MethodologyService()

        plan = service.create_feature_plan(
            title="Auth Feature",
            description="Implement authentication",
        )

        assert plan.title == "Auth Feature"
        assert plan.id is not None
        assert plan.id in service._feature_plans

    def test_create_feature_plan_with_research(self):
        """Test creating feature plan with research."""
        service = MethodologyService()

        research = {
            "findings": ["Use OAuth", "Consider JWT"],
            "approach": "Standard auth flow",
            "risks": ["Token leakage"],
        }

        plan = service.create_feature_plan(
            title="Auth",
            description="Auth system",
            research_findings=research,
        )

        assert plan.research is not None
        assert plan.research.recommended_approach == "Standard auth flow"
        assert len(plan.research.key_findings) == 2

    def test_generate_tasks_for_story_simple(self):
        """Test task generation for simple story."""
        service = MethodologyService()

        story = UserStory(
            id="1",
            role=StoryRole.DEVELOPER,
            capability="add button",
            value="better UX",
            complexity=ComplexityLevel.SIMPLE,
        )

        tasks = service.generate_tasks_for_story(story)

        assert len(tasks) >= 4
        assert any("Research" in t.name for t in tasks)
        assert any("Implement" in t.name for t in tasks)
        assert any("unit tests" in t.name.lower() for t in tasks)

    def test_generate_tasks_for_story_complex(self):
        """Test task generation for complex story."""
        service = MethodologyService()

        story = UserStory(
            id="1",
            role=StoryRole.DEVELOPER,
            capability="auth system",
            value="security",
            complexity=ComplexityLevel.COMPLEX,
        )

        tasks = service.generate_tasks_for_story(story)

        assert len(tasks) >= 6
        assert any("integration tests" in t.name.lower() for t in tasks)
        assert any("Security review" in t.name for t in tasks)

    def test_get_feature_plan(self):
        """Test getting a feature plan."""
        service = MethodologyService()

        plan = service.create_feature_plan("Test", "Test plan")
        retrieved = service.get_feature_plan(plan.id)

        assert retrieved == plan

    def test_get_feature_plan_not_found(self):
        """Test getting non-existent plan."""
        service = MethodologyService()

        result = service.get_feature_plan("nonexistent")

        assert result is None

    def test_list_feature_plans(self):
        """Test listing feature plans."""
        service = MethodologyService()

        service.create_feature_plan("Plan 1", "Desc 1")
        service.create_feature_plan("Plan 2", "Desc 2")

        plans = service.list_feature_plans()

        assert len(plans) == 2


class TestConvenienceFunctions:
    """Tests for convenience functions."""

    def test_create_user_story(self):
        """Test create_user_story function."""
        story = create_user_story(
            role="developer",
            capability="test code",
            value="quality",
        )

        assert story.role == StoryRole.DEVELOPER
        assert story.capability == "test code"

    def test_suggest_design_patterns(self):
        """Test suggest_design_patterns function."""
        patterns = suggest_design_patterns("api", "Create REST endpoints")

        assert len(patterns) > 0
        assert all(isinstance(p, DesignPattern) for p in patterns)
