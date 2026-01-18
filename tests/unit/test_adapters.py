"""
Tests for Bishop adapter system.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path

from bishop.adapters.base import (
    BaseAdapter,
    PMToolAdapter,
    AdapterError,
    ConnectionError,
    ItemNotFoundError,
)
from bishop.adapters.registry import AdapterRegistry, AdapterNotFoundError
from bishop.models.work_item import WorkItem, WorkItemCreate, WorkItemType


class TestAdapterRegistry:
    """Tests for AdapterRegistry."""

    def setup_method(self):
        """Clear registry before each test."""
        AdapterRegistry.clear_all()

    def test_register_adapter(self):
        """Test registering an adapter."""

        @AdapterRegistry.register("test")
        class TestAdapter:
            pass

        assert AdapterRegistry.is_registered("test")
        assert "test" in AdapterRegistry.list_adapters()

    def test_get_adapter_class(self):
        """Test getting a registered adapter class."""

        @AdapterRegistry.register("mytest")
        class MyTestAdapter:
            pass

        adapter_class = AdapterRegistry.get_adapter_class("mytest")
        assert adapter_class is MyTestAdapter

    def test_get_adapter_class_not_found(self):
        """Test getting an unregistered adapter raises error."""
        with pytest.raises(AdapterNotFoundError) as exc_info:
            AdapterRegistry.get_adapter_class("nonexistent")

        assert "nonexistent" in str(exc_info.value)

    def test_create_adapter(self):
        """Test creating an adapter instance."""

        @AdapterRegistry.register("creator")
        class CreatorAdapter:
            def __init__(self, credentials=None):
                self.credentials = credentials

        adapter = AdapterRegistry.create_adapter("creator", {"key": "value"})
        assert adapter.credentials == {"key": "value"}

    def test_create_adapter_caching(self):
        """Test that adapters are cached by default."""

        @AdapterRegistry.register("cached")
        class CachedAdapter:
            def __init__(self, credentials=None):
                pass

        adapter1 = AdapterRegistry.create_adapter("cached")
        adapter2 = AdapterRegistry.create_adapter("cached")
        assert adapter1 is adapter2

    def test_create_adapter_no_cache(self):
        """Test creating adapters without caching."""

        @AdapterRegistry.register("nocache")
        class NoCacheAdapter:
            def __init__(self, credentials=None):
                pass

        adapter1 = AdapterRegistry.create_adapter("nocache", cache=False)
        adapter2 = AdapterRegistry.create_adapter("nocache", cache=False)
        assert adapter1 is not adapter2

    def test_list_adapters(self):
        """Test listing registered adapters."""
        AdapterRegistry.clear_all()

        @AdapterRegistry.register("first")
        class First:
            pass

        @AdapterRegistry.register("second")
        class Second:
            pass

        adapters = AdapterRegistry.list_adapters()
        assert "first" in adapters
        assert "second" in adapters
        assert len(adapters) == 2

    def test_case_insensitive_registration(self):
        """Test that adapter names are case-insensitive."""

        @AdapterRegistry.register("CamelCase")
        class CamelAdapter:
            pass

        assert AdapterRegistry.is_registered("camelcase")
        assert AdapterRegistry.is_registered("CAMELCASE")
        assert AdapterRegistry.is_registered("CamelCase")


class TestBaseAdapter:
    """Tests for BaseAdapter abstract class."""

    def test_base_adapter_requires_implementation(self):
        """Test that BaseAdapter requires subclass implementation."""

        class IncompleteAdapter(BaseAdapter):
            pass

        # Should raise TypeError for missing abstract methods
        with pytest.raises(TypeError):
            IncompleteAdapter()

    def test_is_connected_default(self):
        """Test is_connected property default value."""

        class TestAdapter(BaseAdapter):
            @property
            def source_name(self):
                return "test"

            async def _initialize_client(self):
                pass

            async def _to_canonical(self, native_item):
                return WorkItem(id="test", title="test")

            async def _from_canonical(self, work_item):
                return {}

        adapter = TestAdapter()
        assert not adapter.is_connected


class TestAdapterErrors:
    """Tests for adapter error classes."""

    def test_adapter_error(self):
        """Test AdapterError creation."""
        error = AdapterError("Something went wrong", "test_adapter", {"key": "value"})
        assert "test_adapter" in str(error)
        assert "Something went wrong" in str(error)
        assert error.adapter_name == "test_adapter"
        assert error.details == {"key": "value"}

    def test_connection_error(self):
        """Test ConnectionError."""
        error = ConnectionError("Failed to connect", "jira")
        assert isinstance(error, AdapterError)
        assert "jira" in str(error)

    def test_item_not_found_error(self):
        """Test ItemNotFoundError."""
        error = ItemNotFoundError("Item not found", "beads", {"item_id": "bd-123"})
        assert isinstance(error, AdapterError)
        assert error.details["item_id"] == "bd-123"
