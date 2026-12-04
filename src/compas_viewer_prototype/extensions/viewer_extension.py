"""Protocol for a Viewer extension."""

from typing import Protocol

from .extension_registry import ExtensionRegistry


class ViewerExtension(Protocol):
    """Contribute to a Viewer at construction time."""

    def register(self, registry: ExtensionRegistry) -> None:
        """Register this extension's contributions."""
        ...
