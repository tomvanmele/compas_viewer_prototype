"""File storage boundary for working documents."""

from pathlib import Path
from typing import Protocol

from .scene_document import SceneDocument


class DocumentStore(Protocol):
    """Read and write documents independently of the desktop.

    Examples
    --------
    >>> from compas_viewer_prototype.persistence import SceneFileStore
    >>> store: DocumentStore = SceneFileStore()
    >>> store.suffix
    '.compasscene'

    """

    @property
    def suffix(self) -> str:
        """The file suffix, including the leading dot."""
        ...

    def load(self, path: Path) -> SceneDocument:
        """Load one working document."""
        ...

    def save(self, document: SceneDocument, path: Path) -> None:
        """Write one working document."""
        ...
