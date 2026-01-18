"""
Bishop Tag System

Categorical tagging for work items with domain and effort classifications.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class TagCategory(str, Enum):
    """Categories for work item tags."""

    DOMAIN = "domain"      # Technical domain
    EFFORT = "effort"      # Size/effort estimation
    PRIORITY = "priority"  # Priority markers
    STATUS = "status"      # Status markers
    CUSTOM = "custom"      # User-defined tags


class DomainTag(str, Enum):
    """Domain-specific tags for categorizing work."""

    BACKEND = "backend"
    FRONTEND = "frontend"
    INFRA = "infra"
    API = "api"
    AUTH = "auth"
    SECURITY = "security"
    DATABASE = "database"
    UI = "ui"
    TESTING = "testing"
    DOCS = "docs"
    DEVOPS = "devops"
    MOBILE = "mobile"
    PERFORMANCE = "performance"
    ANALYTICS = "analytics"

    @property
    def display_name(self) -> str:
        """Get human-readable display name."""
        display_names = {
            "backend": "Backend",
            "frontend": "Frontend",
            "infra": "Infrastructure",
            "api": "API",
            "auth": "Authentication",
            "security": "Security",
            "database": "Database",
            "ui": "UI/UX",
            "testing": "Testing",
            "docs": "Documentation",
            "devops": "DevOps",
            "mobile": "Mobile",
            "performance": "Performance",
            "analytics": "Analytics",
        }
        return display_names.get(self.value, self.value.capitalize())


class EffortTag(str, Enum):
    """Effort/size estimation tags (T-shirt sizing)."""

    XS = "xs"    # < 1 hour
    S = "s"      # 1-4 hours
    M = "m"      # 4-8 hours (1 day)
    L = "l"      # 1-3 days
    XL = "xl"    # 3+ days

    @property
    def display_name(self) -> str:
        """Get human-readable display name."""
        return self.value.upper()

    @property
    def estimated_hours(self) -> tuple[float, float]:
        """Get estimated hour range (min, max)."""
        ranges = {
            "xs": (0, 1),
            "s": (1, 4),
            "m": (4, 8),
            "l": (8, 24),
            "xl": (24, float("inf")),
        }
        return ranges.get(self.value, (0, 0))

    @property
    def story_points(self) -> int:
        """Map to story points (Fibonacci-ish)."""
        mapping = {
            "xs": 1,
            "s": 2,
            "m": 3,
            "l": 5,
            "xl": 8,
        }
        return mapping.get(self.value, 3)


class Tag(BaseModel):
    """A categorized tag for work items."""

    category: TagCategory = Field(description="Tag category")
    value: str = Field(min_length=1, max_length=100, description="Tag value")

    @classmethod
    def domain(cls, tag: DomainTag | str) -> "Tag":
        """Create a domain tag."""
        value = tag.value if isinstance(tag, DomainTag) else tag
        return cls(category=TagCategory.DOMAIN, value=value)

    @classmethod
    def effort(cls, tag: EffortTag | str) -> "Tag":
        """Create an effort tag."""
        value = tag.value if isinstance(tag, EffortTag) else tag
        return cls(category=TagCategory.EFFORT, value=value)

    @classmethod
    def custom(cls, value: str) -> "Tag":
        """Create a custom tag."""
        return cls(category=TagCategory.CUSTOM, value=value)

    @property
    def display_name(self) -> str:
        """Get human-readable display name."""
        if self.category == TagCategory.DOMAIN:
            try:
                domain_tag = DomainTag(self.value)
                return domain_tag.display_name
            except ValueError:
                pass
        elif self.category == TagCategory.EFFORT:
            try:
                effort_tag = EffortTag(self.value)
                return effort_tag.display_name
            except ValueError:
                pass
        return self.value.capitalize()

    @property
    def full_tag(self) -> str:
        """Get full tag string (category:value)."""
        return f"{self.category.value}:{self.value}"

    def to_dict(self) -> dict[str, str]:
        """Convert to dictionary."""
        return {
            "category": self.category.value,
            "value": self.value,
        }

    @classmethod
    def from_string(cls, tag_string: str) -> "Tag":
        """
        Parse a tag from string format.

        Supports:
        - "category:value" format
        - Plain "value" (defaults to custom)
        """
        if ":" in tag_string:
            category_str, value = tag_string.split(":", 1)
            try:
                category = TagCategory(category_str.lower())
            except ValueError:
                category = TagCategory.CUSTOM
                value = tag_string  # Use full string if category invalid
        else:
            # Try to auto-detect category
            value = tag_string.lower()
            try:
                DomainTag(value)
                category = TagCategory.DOMAIN
            except ValueError:
                try:
                    EffortTag(value)
                    category = TagCategory.EFFORT
                except ValueError:
                    category = TagCategory.CUSTOM
                    value = tag_string

        return cls(category=category, value=value)


class TagSet(BaseModel):
    """A collection of tags with helper methods."""

    tags: list[Tag] = Field(default_factory=list, description="List of tags")

    def add(self, tag: Tag) -> "TagSet":
        """Add a tag (prevents duplicates)."""
        if tag not in self.tags:
            self.tags.append(tag)
        return self

    def add_domain(self, domain: DomainTag | str) -> "TagSet":
        """Add a domain tag."""
        return self.add(Tag.domain(domain))

    def add_effort(self, effort: EffortTag | str) -> "TagSet":
        """Add an effort tag."""
        return self.add(Tag.effort(effort))

    def add_custom(self, value: str) -> "TagSet":
        """Add a custom tag."""
        return self.add(Tag.custom(value))

    def remove(self, tag: Tag) -> "TagSet":
        """Remove a tag."""
        self.tags = [t for t in self.tags if t != tag]
        return self

    def by_category(self, category: TagCategory) -> list[Tag]:
        """Get tags by category."""
        return [t for t in self.tags if t.category == category]

    @property
    def domain_tags(self) -> list[Tag]:
        """Get all domain tags."""
        return self.by_category(TagCategory.DOMAIN)

    @property
    def effort_tags(self) -> list[Tag]:
        """Get all effort tags."""
        return self.by_category(TagCategory.EFFORT)

    @property
    def custom_tags(self) -> list[Tag]:
        """Get all custom tags."""
        return self.by_category(TagCategory.CUSTOM)

    def to_labels(self) -> list[str]:
        """Convert to simple label strings for backward compatibility."""
        return [tag.full_tag for tag in self.tags]

    @classmethod
    def from_labels(cls, labels: list[str]) -> "TagSet":
        """Create TagSet from simple label strings."""
        tag_set = cls()
        for label in labels:
            tag_set.add(Tag.from_string(label))
        return tag_set

    def has_domain(self, domain: DomainTag | str) -> bool:
        """Check if a specific domain tag exists."""
        value = domain.value if isinstance(domain, DomainTag) else domain
        return any(
            t.category == TagCategory.DOMAIN and t.value == value
            for t in self.tags
        )

    def has_effort(self, effort: EffortTag | str) -> bool:
        """Check if a specific effort tag exists."""
        value = effort.value if isinstance(effort, EffortTag) else effort
        return any(
            t.category == TagCategory.EFFORT and t.value == value
            for t in self.tags
        )

    def __len__(self) -> int:
        """Get number of tags."""
        return len(self.tags)

    def __iter__(self):
        """Iterate over tags."""
        return iter(self.tags)

    def __contains__(self, item: Tag) -> bool:
        """Check if tag exists."""
        return item in self.tags
