"""Maintain the CPU render data for a displayed document."""

import numpy as np
from numpy.typing import NDArray

from ..editor import DocumentChange, SceneDocument
from .scene_renderer import SceneRenderer


class ScenePresenter:
    """Keep triangle data synchronized with changes to the working scene.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> document = SceneDocument(Scene(context="ViewerPrototype"))
    >>> presenter = ScenePresenter(document, SceneRenderer())
    >>> presenter.vertices.shape
    (0, 6)
    >>> presenter.refresh(DocumentChange.OBJECT_NAME)
    False

    """

    def __init__(self, document: SceneDocument, renderer: SceneRenderer) -> None:
        self._document = document
        self._renderer = renderer
        self._vertices = renderer.draw(document.scene)

    @property
    def vertices(self) -> NDArray[np.float32]:
        """The most recently prepared triangle rows."""
        return self._vertices

    def refresh(self, change: DocumentChange) -> bool:
        """Return whether the viewport needs new triangle data."""
        if change is DocumentChange.OBJECT_NAME:
            return False
        self._vertices = self._renderer.draw(self._document.scene)
        return True
