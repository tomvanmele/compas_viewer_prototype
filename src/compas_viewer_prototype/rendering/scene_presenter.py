"""Maintain the CPU render data for a displayed document."""

from ..editor import DocumentChange, SceneDocument
from .scene_drawing import SceneDrawing
from .scene_renderer import SceneRenderer


class ScenePresenter:
    """Keep triangle data synchronized with changes to the working scene.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> document = SceneDocument(Scene(context="ViewerPrototype"))
    >>> presenter = ScenePresenter(document, SceneRenderer())
    >>> presenter.drawing.vertices.shape
    (0, 6)
    >>> presenter.refresh(DocumentChange.OBJECT_NAME)
    False

    """

    def __init__(self, document: SceneDocument, renderer: SceneRenderer) -> None:
        self._document = document
        self._renderer = renderer
        self._drawing = renderer.draw(document.scene)

    @property
    def drawing(self) -> SceneDrawing:
        """The most recently prepared triangles and object ranges."""
        return self._drawing

    def refresh(self, change: DocumentChange) -> bool:
        """Return whether the viewport needs new triangle data."""
        if change is DocumentChange.OBJECT_NAME:
            return False
        self._drawing = self._renderer.draw(self._document.scene)
        return True
