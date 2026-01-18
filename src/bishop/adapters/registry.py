"""
Adapter Registry

Plugin registry for PM tool adapters.
Implements the Registry pattern for dynamic adapter discovery and management.
"""

from typing import Any, Type

from bishop.adapters.base import AdapterError, PMToolAdapter


class AdapterNotFoundError(AdapterError):
    """Raised when requested adapter is not registered."""

    def __init__(self, adapter_name: str):
        super().__init__(
            message=f"No adapter registered for: {adapter_name}",
            adapter_name=adapter_name,
            details={"available": AdapterRegistry.list_adapters()},
        )


class AdapterRegistry:
    """
    Registry for PM tool adapters.

    Implements the Registry pattern for plugin management.
    Adapters register themselves using the @register decorator.

    Example:
        @AdapterRegistry.register("beads")
        class BeadsAdapter(BaseAdapter):
            ...

        # Later, get the adapter
        adapter_class = AdapterRegistry.get_adapter_class("beads")
        adapter = AdapterRegistry.create_adapter("beads", credentials)
    """

    _adapters: dict[str, Type[PMToolAdapter]] = {}
    _instances: dict[str, PMToolAdapter] = {}

    @classmethod
    def register(cls, name: str):
        """
        Decorator to register an adapter class.

        Args:
            name: Unique identifier for the adapter

        Returns:
            Decorator function

        Example:
            @AdapterRegistry.register("github")
            class GitHubAdapter(BaseAdapter):
                ...
        """

        def decorator(adapter_class: Type[PMToolAdapter]) -> Type[PMToolAdapter]:
            cls._adapters[name.lower()] = adapter_class
            return adapter_class

        return decorator

    @classmethod
    def get_adapter_class(cls, name: str) -> Type[PMToolAdapter]:
        """
        Get an adapter class by name.

        Args:
            name: Adapter identifier

        Returns:
            Adapter class

        Raises:
            AdapterNotFoundError: If adapter not registered
        """
        name_lower = name.lower()
        if name_lower not in cls._adapters:
            raise AdapterNotFoundError(name)
        return cls._adapters[name_lower]

    @classmethod
    def create_adapter(
        cls,
        name: str,
        credentials: dict[str, Any] | None = None,
        *,
        cache: bool = True,
    ) -> PMToolAdapter:
        """
        Create an adapter instance with credentials.

        Args:
            name: Adapter identifier
            credentials: Authentication credentials
            cache: Whether to cache the instance (default: True)

        Returns:
            Adapter instance
        """
        name_lower = name.lower()

        # Return cached instance if available and caching enabled
        if cache and name_lower in cls._instances:
            return cls._instances[name_lower]

        adapter_class = cls.get_adapter_class(name)
        instance = adapter_class(credentials)

        if cache:
            cls._instances[name_lower] = instance

        return instance

    @classmethod
    def get_instance(cls, name: str) -> PMToolAdapter | None:
        """
        Get a cached adapter instance.

        Args:
            name: Adapter identifier

        Returns:
            Cached adapter instance or None
        """
        return cls._instances.get(name.lower())

    @classmethod
    def list_adapters(cls) -> list[str]:
        """
        List all registered adapter names.

        Returns:
            List of adapter identifiers
        """
        return list(cls._adapters.keys())

    @classmethod
    def is_registered(cls, name: str) -> bool:
        """
        Check if an adapter is registered.

        Args:
            name: Adapter identifier

        Returns:
            True if registered
        """
        return name.lower() in cls._adapters

    @classmethod
    def clear_instances(cls) -> None:
        """Clear all cached adapter instances."""
        cls._instances.clear()

    @classmethod
    def clear_all(cls) -> None:
        """Clear all registered adapters and instances."""
        cls._adapters.clear()
        cls._instances.clear()
