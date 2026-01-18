"""
Tests for categorical tag system.
"""

import pytest

from bishop.models.tags import (
    TagCategory,
    DomainTag,
    EffortTag,
    Tag,
    TagSet,
)


class TestTagCategory:
    """Tests for TagCategory enum."""

    def test_category_values(self):
        """Test all category values exist."""
        assert TagCategory.DOMAIN.value == "domain"
        assert TagCategory.EFFORT.value == "effort"
        assert TagCategory.PRIORITY.value == "priority"
        assert TagCategory.STATUS.value == "status"
        assert TagCategory.CUSTOM.value == "custom"


class TestDomainTag:
    """Tests for DomainTag enum."""

    def test_domain_values(self):
        """Test all domain tag values exist."""
        assert DomainTag.BACKEND.value == "backend"
        assert DomainTag.FRONTEND.value == "frontend"
        assert DomainTag.INFRA.value == "infra"
        assert DomainTag.API.value == "api"
        assert DomainTag.AUTH.value == "auth"
        assert DomainTag.SECURITY.value == "security"
        assert DomainTag.DATABASE.value == "database"
        assert DomainTag.UI.value == "ui"
        assert DomainTag.TESTING.value == "testing"
        assert DomainTag.DOCS.value == "docs"

    def test_display_name(self):
        """Test display names."""
        assert DomainTag.BACKEND.display_name == "Backend"
        assert DomainTag.FRONTEND.display_name == "Frontend"
        assert DomainTag.INFRA.display_name == "Infrastructure"
        assert DomainTag.API.display_name == "API"
        assert DomainTag.UI.display_name == "UI/UX"


class TestEffortTag:
    """Tests for EffortTag enum."""

    def test_effort_values(self):
        """Test all effort tag values exist."""
        assert EffortTag.XS.value == "xs"
        assert EffortTag.S.value == "s"
        assert EffortTag.M.value == "m"
        assert EffortTag.L.value == "l"
        assert EffortTag.XL.value == "xl"

    def test_display_name(self):
        """Test display names are uppercase."""
        assert EffortTag.XS.display_name == "XS"
        assert EffortTag.S.display_name == "S"
        assert EffortTag.M.display_name == "M"
        assert EffortTag.L.display_name == "L"
        assert EffortTag.XL.display_name == "XL"

    def test_estimated_hours(self):
        """Test estimated hour ranges."""
        assert EffortTag.XS.estimated_hours == (0, 1)
        assert EffortTag.S.estimated_hours == (1, 4)
        assert EffortTag.M.estimated_hours == (4, 8)
        assert EffortTag.L.estimated_hours == (8, 24)
        assert EffortTag.XL.estimated_hours == (24, float("inf"))

    def test_story_points(self):
        """Test story point mapping."""
        assert EffortTag.XS.story_points == 1
        assert EffortTag.S.story_points == 2
        assert EffortTag.M.story_points == 3
        assert EffortTag.L.story_points == 5
        assert EffortTag.XL.story_points == 8


class TestTag:
    """Tests for Tag model."""

    def test_tag_creation(self):
        """Test basic tag creation."""
        tag = Tag(category=TagCategory.DOMAIN, value="backend")

        assert tag.category == TagCategory.DOMAIN
        assert tag.value == "backend"

    def test_domain_factory(self):
        """Test domain tag factory method."""
        tag = Tag.domain(DomainTag.FRONTEND)

        assert tag.category == TagCategory.DOMAIN
        assert tag.value == "frontend"

    def test_domain_factory_with_string(self):
        """Test domain tag factory with string."""
        tag = Tag.domain("backend")

        assert tag.category == TagCategory.DOMAIN
        assert tag.value == "backend"

    def test_effort_factory(self):
        """Test effort tag factory method."""
        tag = Tag.effort(EffortTag.M)

        assert tag.category == TagCategory.EFFORT
        assert tag.value == "m"

    def test_effort_factory_with_string(self):
        """Test effort tag factory with string."""
        tag = Tag.effort("xl")

        assert tag.category == TagCategory.EFFORT
        assert tag.value == "xl"

    def test_custom_factory(self):
        """Test custom tag factory method."""
        tag = Tag.custom("my-custom-tag")

        assert tag.category == TagCategory.CUSTOM
        assert tag.value == "my-custom-tag"

    def test_display_name_domain(self):
        """Test display name for domain tags."""
        tag = Tag.domain(DomainTag.INFRA)
        assert tag.display_name == "Infrastructure"

    def test_display_name_effort(self):
        """Test display name for effort tags."""
        tag = Tag.effort(EffortTag.L)
        assert tag.display_name == "L"

    def test_display_name_custom(self):
        """Test display name for custom tags."""
        tag = Tag.custom("custom-tag")
        assert tag.display_name == "Custom-tag"

    def test_full_tag(self):
        """Test full tag string."""
        tag = Tag.domain("backend")
        assert tag.full_tag == "domain:backend"

        tag2 = Tag.effort("m")
        assert tag2.full_tag == "effort:m"

    def test_to_dict(self):
        """Test to_dict method."""
        tag = Tag.domain("frontend")
        result = tag.to_dict()

        assert result == {"category": "domain", "value": "frontend"}

    def test_from_string_with_category(self):
        """Test parsing tag from string with category."""
        tag = Tag.from_string("domain:backend")

        assert tag.category == TagCategory.DOMAIN
        assert tag.value == "backend"

    def test_from_string_domain_detection(self):
        """Test auto-detection of domain tags."""
        tag = Tag.from_string("frontend")

        assert tag.category == TagCategory.DOMAIN
        assert tag.value == "frontend"

    def test_from_string_effort_detection(self):
        """Test auto-detection of effort tags."""
        tag = Tag.from_string("xl")

        assert tag.category == TagCategory.EFFORT
        assert tag.value == "xl"

    def test_from_string_custom_fallback(self):
        """Test fallback to custom for unknown strings."""
        tag = Tag.from_string("my-random-tag")

        assert tag.category == TagCategory.CUSTOM
        assert tag.value == "my-random-tag"

    def test_value_validation(self):
        """Test value validation."""
        # Valid
        tag = Tag(category=TagCategory.CUSTOM, value="a")
        assert tag.value == "a"

        # Empty should raise
        with pytest.raises(ValueError):
            Tag(category=TagCategory.CUSTOM, value="")


class TestTagSet:
    """Tests for TagSet collection."""

    def test_empty_tagset(self):
        """Test empty tag set."""
        tag_set = TagSet()
        assert len(tag_set) == 0
        assert tag_set.tags == []

    def test_add_tag(self):
        """Test adding a tag."""
        tag_set = TagSet()
        tag = Tag.domain("backend")
        tag_set.add(tag)

        assert len(tag_set) == 1
        assert tag in tag_set

    def test_add_prevents_duplicates(self):
        """Test that duplicates are prevented."""
        tag_set = TagSet()
        tag1 = Tag.domain("backend")
        tag2 = Tag.domain("backend")

        tag_set.add(tag1)
        tag_set.add(tag2)

        assert len(tag_set) == 1

    def test_add_domain_helper(self):
        """Test add_domain helper."""
        tag_set = TagSet()
        tag_set.add_domain(DomainTag.FRONTEND)

        assert len(tag_set) == 1
        assert tag_set.has_domain(DomainTag.FRONTEND)

    def test_add_effort_helper(self):
        """Test add_effort helper."""
        tag_set = TagSet()
        tag_set.add_effort(EffortTag.M)

        assert len(tag_set) == 1
        assert tag_set.has_effort(EffortTag.M)

    def test_add_custom_helper(self):
        """Test add_custom helper."""
        tag_set = TagSet()
        tag_set.add_custom("priority-high")

        assert len(tag_set) == 1

    def test_chained_adds(self):
        """Test chained add operations."""
        tag_set = TagSet()
        result = (
            tag_set
            .add_domain(DomainTag.BACKEND)
            .add_effort(EffortTag.L)
            .add_custom("urgent")
        )

        assert result is tag_set
        assert len(tag_set) == 3

    def test_remove_tag(self):
        """Test removing a tag."""
        tag_set = TagSet()
        tag = Tag.domain("backend")
        tag_set.add(tag)
        tag_set.remove(tag)

        assert len(tag_set) == 0

    def test_by_category(self):
        """Test filtering by category."""
        tag_set = TagSet()
        tag_set.add_domain(DomainTag.BACKEND)
        tag_set.add_domain(DomainTag.API)
        tag_set.add_effort(EffortTag.M)

        domain_tags = tag_set.by_category(TagCategory.DOMAIN)
        effort_tags = tag_set.by_category(TagCategory.EFFORT)

        assert len(domain_tags) == 2
        assert len(effort_tags) == 1

    def test_domain_tags_property(self):
        """Test domain_tags property."""
        tag_set = TagSet()
        tag_set.add_domain(DomainTag.BACKEND)
        tag_set.add_domain(DomainTag.FRONTEND)

        assert len(tag_set.domain_tags) == 2

    def test_effort_tags_property(self):
        """Test effort_tags property."""
        tag_set = TagSet()
        tag_set.add_effort(EffortTag.M)

        assert len(tag_set.effort_tags) == 1

    def test_custom_tags_property(self):
        """Test custom_tags property."""
        tag_set = TagSet()
        tag_set.add_custom("custom1")
        tag_set.add_custom("custom2")

        assert len(tag_set.custom_tags) == 2

    def test_to_labels(self):
        """Test conversion to labels."""
        tag_set = TagSet()
        tag_set.add_domain(DomainTag.BACKEND)
        tag_set.add_effort(EffortTag.M)

        labels = tag_set.to_labels()

        assert "domain:backend" in labels
        assert "effort:m" in labels

    def test_from_labels(self):
        """Test creation from labels."""
        labels = ["domain:backend", "effort:m", "custom:urgent"]
        tag_set = TagSet.from_labels(labels)

        assert len(tag_set) == 3
        assert tag_set.has_domain("backend")
        assert tag_set.has_effort("m")

    def test_has_domain(self):
        """Test has_domain check."""
        tag_set = TagSet()
        tag_set.add_domain(DomainTag.BACKEND)

        assert tag_set.has_domain(DomainTag.BACKEND) is True
        assert tag_set.has_domain("backend") is True
        assert tag_set.has_domain(DomainTag.FRONTEND) is False

    def test_has_effort(self):
        """Test has_effort check."""
        tag_set = TagSet()
        tag_set.add_effort(EffortTag.M)

        assert tag_set.has_effort(EffortTag.M) is True
        assert tag_set.has_effort("m") is True
        assert tag_set.has_effort(EffortTag.XL) is False

    def test_iteration(self):
        """Test iterating over tags."""
        tag_set = TagSet()
        tag_set.add_domain(DomainTag.BACKEND)
        tag_set.add_domain(DomainTag.FRONTEND)

        tags = list(tag_set)
        assert len(tags) == 2

    def test_contains(self):
        """Test containment check."""
        tag_set = TagSet()
        tag = Tag.domain("backend")
        tag_set.add(tag)

        assert tag in tag_set
        assert Tag.domain("frontend") not in tag_set
