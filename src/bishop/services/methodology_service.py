"""
Bishop Methodology Service

Implements the Bishop methodology for user story generation:
- Research-first workflow
- Standard story format: "As a [role], I want [capability], So that [value]"
- Definition of Done checklists
- Design pattern suggestions from refactoring.guru
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from bishop.models.work_item import (
    WorkItem,
    WorkItemType,
    WorkItemStatus,
    Task,
    TaskPhase,
    EpicLevel,
)


class StoryRole(str, Enum):
    """Standard roles for user stories."""

    DEVELOPER = "developer"
    DATA_SCIENTIST = "data scientist"
    USER = "user"
    ADMIN = "admin"
    PRODUCT_OWNER = "product owner"
    QA_ENGINEER = "QA engineer"
    DEVOPS_ENGINEER = "DevOps engineer"


class ComplexityLevel(str, Enum):
    """Feature complexity levels."""

    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"


class DesignPattern(str, Enum):
    """Common design patterns from refactoring.guru."""

    # Creational
    FACTORY = "Factory Method"
    ABSTRACT_FACTORY = "Abstract Factory"
    BUILDER = "Builder"
    PROTOTYPE = "Prototype"
    SINGLETON = "Singleton"

    # Structural
    ADAPTER = "Adapter"
    BRIDGE = "Bridge"
    COMPOSITE = "Composite"
    DECORATOR = "Decorator"
    FACADE = "Facade"
    FLYWEIGHT = "Flyweight"
    PROXY = "Proxy"

    # Behavioral
    CHAIN_OF_RESPONSIBILITY = "Chain of Responsibility"
    COMMAND = "Command"
    ITERATOR = "Iterator"
    MEDIATOR = "Mediator"
    MEMENTO = "Memento"
    OBSERVER = "Observer"
    STATE = "State"
    STRATEGY = "Strategy"
    TEMPLATE_METHOD = "Template Method"
    VISITOR = "Visitor"


@dataclass
class DefinitionOfDone:
    """Definition of Done checklist for a story."""

    items: list[str] = field(default_factory=list)

    @classmethod
    def standard(cls) -> "DefinitionOfDone":
        """Create standard Definition of Done."""
        return cls(
            items=[
                "Code complete and follows project conventions",
                "Unit tests written and passing (>80% coverage)",
                "Functional/integration tests passing",
                "Documentation updated",
                "Code reviewed",
                "Merged to main branch",
            ]
        )

    @classmethod
    def with_security(cls) -> "DefinitionOfDone":
        """Create DoD with security requirements."""
        dod = cls.standard()
        dod.items.insert(3, "Security review completed")
        dod.items.insert(4, "No critical vulnerabilities")
        return dod

    @classmethod
    def with_performance(cls) -> "DefinitionOfDone":
        """Create DoD with performance requirements."""
        dod = cls.standard()
        dod.items.insert(3, "Performance benchmarks passing")
        dod.items.insert(4, "No performance regression")
        return dod

    def to_markdown(self) -> str:
        """Convert to markdown checklist."""
        return "\n".join(f"- [ ] {item}" for item in self.items)


@dataclass
class UserStory:
    """User story following Bishop methodology."""

    id: str
    role: StoryRole
    capability: str
    value: str
    title: str | None = None
    acceptance_criteria: list[str] = field(default_factory=list)
    definition_of_done: DefinitionOfDone = field(default_factory=DefinitionOfDone.standard)
    story_points: int | None = None
    complexity: ComplexityLevel = ComplexityLevel.SIMPLE
    suggested_patterns: list[DesignPattern] = field(default_factory=list)
    tasks: list[Task] = field(default_factory=list)  # Phase-aware tasks
    parent_epic_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def story_statement(self) -> str:
        """Get the canonical story statement."""
        return f"As a {self.role.value}, I want {self.capability}, So that {self.value}."

    @property
    def display_title(self) -> str:
        """Get display title."""
        return self.title or self.capability[:50]

    def to_work_item(self) -> WorkItem:
        """Convert to WorkItem model."""
        description = f"{self.story_statement}\n\n"

        if self.acceptance_criteria:
            description += "## Acceptance Criteria\n"
            description += "\n".join(f"- {ac}" for ac in self.acceptance_criteria)
            description += "\n\n"

        description += "## Definition of Done\n"
        description += self.definition_of_done.to_markdown()

        if self.suggested_patterns:
            description += "\n\n## Suggested Design Patterns\n"
            description += "\n".join(f"- {p.value}" for p in self.suggested_patterns)

        if self.tasks:
            description += "\n\n## Tasks\n"
            for phase in TaskPhase.ordered_phases():
                phase_tasks = [t for t in self.tasks if t.phase == phase]
                if phase_tasks:
                    description += f"\n### {phase.display_name}\n"
                    for task in phase_tasks:
                        status_mark = "x" if task.is_complete else " "
                        description += f"- [{status_mark}] {task.name}\n"

        return WorkItem(
            id=self.id,
            title=self.display_title,
            description=description,
            item_type=WorkItemType.STORY,
            status=WorkItemStatus.BACKLOG,
            parent_id=self.parent_epic_id,
            story_points=self.story_points,
            labels=["bishop-generated"],
            raw_data={
                "role": self.role.value,
                "complexity": self.complexity.value,
                "patterns": [p.value for p in self.suggested_patterns],
                "tasks": [t.to_dict() for t in self.tasks],
                **self.metadata,
            },
        )

    @property
    def tasks_by_phase(self) -> dict[TaskPhase, list[Task]]:
        """Get tasks grouped by phase."""
        result: dict[TaskPhase, list[Task]] = {}
        for task in self.tasks:
            if task.phase not in result:
                result[task.phase] = []
            result[task.phase].append(task)
        return result

    @property
    def completed_tasks(self) -> list[Task]:
        """Get completed tasks."""
        return [t for t in self.tasks if t.is_complete]

    @property
    def pending_tasks(self) -> list[Task]:
        """Get pending tasks."""
        return [t for t in self.tasks if not t.is_complete]


@dataclass
class ResearchPhase:
    """Research phase findings for a feature."""

    feature_description: str
    key_findings: list[str] = field(default_factory=list)
    recommended_approach: str = ""
    risks: list[str] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)
    estimated_complexity: ComplexityLevel = ComplexityLevel.SIMPLE
    suggested_patterns: list[DesignPattern] = field(default_factory=list)
    reference_links: list[str] = field(default_factory=list)


@dataclass
class FeaturePlan:
    """Complete feature plan following Bishop methodology."""

    id: str
    title: str
    description: str
    research: ResearchPhase | None = None
    epic: WorkItem | None = None
    stories: list[UserStory] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)

    @property
    def total_story_points(self) -> int:
        """Calculate total story points."""
        return sum(s.story_points or 0 for s in self.stories)

    @property
    def task_count(self) -> int:
        """Count total tasks across all stories."""
        return sum(len(s.tasks) for s in self.stories)


class MethodologyService:
    """
    Service implementing the Bishop methodology.

    The Bishop methodology follows this process:
    1. Research - Identify best approach using Claude Code
    2. Plan - Design using refactoring.guru patterns
    3. Test - Write unit + functional tests
    4. Implement - Minimal implementation with tasks
    """

    # Fibonacci story point scale
    FIBONACCI_POINTS = [1, 2, 3, 5, 8, 13, 21]

    # T-shirt size mapping
    TSHIRT_TO_POINTS = {
        "XS": 1,
        "S": 2,
        "M": 3,
        "L": 5,
        "XL": 8,
        "XXL": 13,
    }

    # Pattern suggestions by domain
    DOMAIN_PATTERNS = {
        "api": [DesignPattern.FACADE, DesignPattern.ADAPTER, DesignPattern.STRATEGY],
        "data": [DesignPattern.REPOSITORY, DesignPattern.FACTORY, DesignPattern.BUILDER] if hasattr(DesignPattern, 'REPOSITORY') else [DesignPattern.FACTORY, DesignPattern.BUILDER],
        "ui": [DesignPattern.OBSERVER, DesignPattern.COMPOSITE, DesignPattern.DECORATOR],
        "auth": [DesignPattern.STRATEGY, DesignPattern.CHAIN_OF_RESPONSIBILITY, DesignPattern.PROXY],
        "integration": [DesignPattern.ADAPTER, DesignPattern.FACADE, DesignPattern.MEDIATOR],
    }

    def __init__(self):
        """Initialize methodology service."""
        self._feature_plans: dict[str, FeaturePlan] = {}

    def create_story(
        self,
        role: StoryRole | str,
        capability: str,
        value: str,
        title: str | None = None,
        acceptance_criteria: list[str] | None = None,
        story_points: int | None = None,
        complexity: ComplexityLevel = ComplexityLevel.SIMPLE,
        parent_epic_id: str | None = None,
    ) -> UserStory:
        """
        Create a user story following Bishop format.

        Args:
            role: User role
            capability: What the user wants
            value: Business value
            title: Optional title
            acceptance_criteria: List of acceptance criteria
            story_points: Estimated story points
            complexity: Feature complexity
            parent_epic_id: Parent epic ID

        Returns:
            Created UserStory
        """
        if isinstance(role, str):
            try:
                role = StoryRole(role.lower())
            except ValueError:
                role = StoryRole.DEVELOPER

        story = UserStory(
            id=str(uuid4())[:8],
            role=role,
            capability=capability,
            value=value,
            title=title,
            acceptance_criteria=acceptance_criteria or [],
            story_points=story_points,
            complexity=complexity,
            parent_epic_id=parent_epic_id,
        )

        # Set DoD based on complexity
        if complexity == ComplexityLevel.COMPLEX:
            story.definition_of_done = DefinitionOfDone.with_security()

        return story

    def create_epic(
        self,
        title: str,
        description: str,
        stories: list[UserStory] | None = None,
        level: EpicLevel = EpicLevel.FEATURE,
    ) -> WorkItem:
        """
        Create an epic with associated stories.

        Args:
            title: Epic title
            description: Epic description
            stories: Associated user stories
            level: Epic hierarchy level (SYSTEM > FEATURE > COMPONENT)

        Returns:
            Created WorkItem (epic)
        """
        epic = WorkItem(
            id=str(uuid4())[:8],
            title=title,
            description=description,
            item_type=WorkItemType.EPIC,
            status=WorkItemStatus.BACKLOG,
            labels=["bishop-generated"],
            epic_level=level,
        )

        # Link stories to epic
        if stories:
            for story in stories:
                story.parent_epic_id = epic.id

        return epic

    def create_system_epic(
        self,
        title: str,
        description: str,
        stories: list[UserStory] | None = None,
    ) -> WorkItem:
        """Create a system-level epic for massive system pushes."""
        return self.create_epic(title, description, stories, level=EpicLevel.SYSTEM)

    def create_feature_epic(
        self,
        title: str,
        description: str,
        stories: list[UserStory] | None = None,
    ) -> WorkItem:
        """Create a feature-level epic."""
        return self.create_epic(title, description, stories, level=EpicLevel.FEATURE)

    def create_component_epic(
        self,
        title: str,
        description: str,
        stories: list[UserStory] | None = None,
    ) -> WorkItem:
        """Create a component-level epic."""
        return self.create_epic(title, description, stories, level=EpicLevel.COMPONENT)

    def suggest_patterns(
        self,
        domain: str,
        feature_description: str,
    ) -> list[DesignPattern]:
        """
        Suggest design patterns for a feature.

        Args:
            domain: Feature domain (api, data, ui, auth, integration)
            feature_description: Description of the feature

        Returns:
            List of suggested patterns
        """
        patterns: list[DesignPattern] = []

        # Get domain-specific patterns
        domain_key = domain.lower()
        if domain_key in self.DOMAIN_PATTERNS:
            patterns.extend(self.DOMAIN_PATTERNS[domain_key])

        # Add patterns based on keywords
        desc_lower = feature_description.lower()

        if "create" in desc_lower or "generate" in desc_lower:
            patterns.append(DesignPattern.FACTORY)
        if "convert" in desc_lower or "transform" in desc_lower:
            patterns.append(DesignPattern.ADAPTER)
        if "notify" in desc_lower or "subscribe" in desc_lower:
            patterns.append(DesignPattern.OBSERVER)
        if "workflow" in desc_lower or "steps" in desc_lower:
            patterns.append(DesignPattern.CHAIN_OF_RESPONSIBILITY)
        if "cache" in desc_lower or "proxy" in desc_lower:
            patterns.append(DesignPattern.PROXY)
        if "complex" in desc_lower and "build" in desc_lower:
            patterns.append(DesignPattern.BUILDER)

        # Remove duplicates while preserving order
        seen = set()
        unique_patterns = []
        for p in patterns:
            if p not in seen:
                seen.add(p)
                unique_patterns.append(p)

        return unique_patterns[:5]  # Return top 5

    def assess_complexity(
        self,
        feature_description: str,
        estimated_files: int = 1,
        has_external_dependencies: bool = False,
        requires_migration: bool = False,
    ) -> ComplexityLevel:
        """
        Assess feature complexity.

        Args:
            feature_description: Description of the feature
            estimated_files: Estimated files to modify
            has_external_dependencies: Whether external APIs are involved
            requires_migration: Whether data migration is needed

        Returns:
            Assessed complexity level
        """
        score = 0

        # File count
        if estimated_files > 10:
            score += 3
        elif estimated_files > 5:
            score += 2
        elif estimated_files > 2:
            score += 1

        # External dependencies
        if has_external_dependencies:
            score += 2

        # Migration
        if requires_migration:
            score += 2

        # Keyword analysis
        desc_lower = feature_description.lower()
        complex_keywords = ["security", "authentication", "migration", "refactor", "architecture"]
        for keyword in complex_keywords:
            if keyword in desc_lower:
                score += 1

        # Determine level
        if score >= 5:
            return ComplexityLevel.COMPLEX
        elif score >= 2:
            return ComplexityLevel.MODERATE
        return ComplexityLevel.SIMPLE

    def estimate_story_points(
        self,
        complexity: ComplexityLevel,
        has_tests: bool = True,
        has_documentation: bool = True,
    ) -> int:
        """
        Estimate story points using Fibonacci scale.

        Args:
            complexity: Feature complexity
            has_tests: Whether tests are included
            has_documentation: Whether documentation is included

        Returns:
            Estimated story points
        """
        base_points = {
            ComplexityLevel.SIMPLE: 2,
            ComplexityLevel.MODERATE: 5,
            ComplexityLevel.COMPLEX: 8,
        }

        points = base_points.get(complexity, 3)

        if has_tests:
            points += 1
        if has_documentation:
            points += 1

        # Round to nearest Fibonacci
        return min(self.FIBONACCI_POINTS, key=lambda x: abs(x - points))

    def create_feature_plan(
        self,
        title: str,
        description: str,
        research_findings: dict[str, Any] | None = None,
    ) -> FeaturePlan:
        """
        Create a complete feature plan.

        Args:
            title: Feature title
            description: Feature description
            research_findings: Optional research phase results

        Returns:
            Complete FeaturePlan
        """
        plan_id = str(uuid4())[:8]

        # Create research phase if findings provided
        research = None
        if research_findings:
            research = ResearchPhase(
                feature_description=description,
                key_findings=research_findings.get("findings", []),
                recommended_approach=research_findings.get("approach", ""),
                risks=research_findings.get("risks", []),
                dependencies=research_findings.get("dependencies", []),
            )

        plan = FeaturePlan(
            id=plan_id,
            title=title,
            description=description,
            research=research,
        )

        self._feature_plans[plan_id] = plan
        return plan

    def generate_tasks_for_story(
        self,
        story: UserStory,
    ) -> list[Task]:
        """
        Generate phase-aware implementation tasks for a story.

        Following the Bishop methodology phases:
        Research → Scaffold → Build → Test → Integrate

        Args:
            story: User story

        Returns:
            List of Task objects with phases
        """
        tasks: list[Task] = []
        capability_short = story.capability[:40] + ("..." if len(story.capability) > 40 else "")

        # RESEARCH phase
        tasks.append(Task(
            name=f"Research: {capability_short}",
            description="Identify best methodology and patterns for implementation",
            phase=TaskPhase.RESEARCH,
            estimated_hours=2.0,
        ))

        if story.complexity != ComplexityLevel.SIMPLE:
            tasks.append(Task(
                name="Create technical design document",
                description="Document architecture decisions and implementation approach",
                phase=TaskPhase.RESEARCH,
                estimated_hours=4.0,
            ))

        # SCAFFOLD phase
        tasks.append(Task(
            name="Set up project structure",
            description="Create necessary files, directories, and dependencies",
            phase=TaskPhase.SCAFFOLD,
            estimated_hours=1.0,
        ))

        if story.complexity == ComplexityLevel.COMPLEX:
            tasks.append(Task(
                name="Configure dependencies and tooling",
                description="Install and configure required packages and tools",
                phase=TaskPhase.SCAFFOLD,
                estimated_hours=2.0,
            ))

        # BUILD phase
        tasks.append(Task(
            name=f"Implement: {capability_short}",
            description="Core feature implementation",
            phase=TaskPhase.BUILD,
            estimated_hours=8.0 if story.complexity == ComplexityLevel.COMPLEX else 4.0,
        ))

        # TEST phase
        tasks.append(Task(
            name="Write unit tests",
            description="Create unit tests with >80% coverage",
            phase=TaskPhase.TEST,
            estimated_hours=4.0,
        ))

        if story.complexity != ComplexityLevel.SIMPLE:
            tasks.append(Task(
                name="Write integration tests",
                description="Create integration tests for feature interactions",
                phase=TaskPhase.TEST,
                estimated_hours=4.0,
            ))

        if story.complexity == ComplexityLevel.COMPLEX:
            tasks.append(Task(
                name="Security review",
                description="Review code for security vulnerabilities",
                phase=TaskPhase.TEST,
                estimated_hours=2.0,
            ))

        # INTEGRATE phase
        tasks.append(Task(
            name="Update documentation",
            description="Update README, API docs, and code comments",
            phase=TaskPhase.INTEGRATE,
            estimated_hours=2.0,
        ))

        tasks.append(Task(
            name="Code review",
            description="Submit for peer review and address feedback",
            phase=TaskPhase.INTEGRATE,
            estimated_hours=2.0,
        ))

        tasks.append(Task(
            name="Merge and deploy",
            description="Merge to main branch and verify deployment",
            phase=TaskPhase.INTEGRATE,
            estimated_hours=1.0,
        ))

        story.tasks = tasks
        return tasks

    def generate_phased_tasks(
        self,
        story: UserStory,
    ) -> list[Task]:
        """
        Alias for generate_tasks_for_story.

        Generates phase-aware tasks following the Bishop methodology:
        Research → Scaffold → Build → Test → Integrate
        """
        return self.generate_tasks_for_story(story)

    def get_feature_plan(self, plan_id: str) -> FeaturePlan | None:
        """Get a feature plan by ID."""
        return self._feature_plans.get(plan_id)

    def list_feature_plans(self) -> list[FeaturePlan]:
        """List all feature plans."""
        return list(self._feature_plans.values())


# Convenience functions
def create_user_story(
    role: str,
    capability: str,
    value: str,
    **kwargs: Any,
) -> UserStory:
    """Create a user story using the methodology service."""
    service = MethodologyService()
    return service.create_story(
        role=role,
        capability=capability,
        value=value,
        **kwargs,
    )


def suggest_design_patterns(domain: str, description: str) -> list[DesignPattern]:
    """Suggest design patterns for a feature."""
    service = MethodologyService()
    return service.suggest_patterns(domain, description)
