"""Maintain the CPU render data for a displayed document."""

from collections.abc import Iterable
from uuid import UUID

from compas.scene import Group

from ..editor import DocumentChange, SceneDocument
from .scene_drawing import SceneDrawing
from .scene_renderer import SceneRenderer


class ScenePresenter:
    """Keep draw data synchronized with the working scene and viewport isolation.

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
        self._isolated_selection: tuple[UUID, ...] = ()
        self._drawing = renderer.draw(document.scene)

    @property
    def drawing(self) -> SceneDrawing:
        """The most recently prepared scene geometry."""
        return self._drawing

    @property
    def is_isolated(self) -> bool:
        """Whether the drawing is limited to an isolated selection."""
        return bool(self._isolated_selection)

    def isolate(self, selection: tuple[UUID, ...]) -> bool:
        """Isolate the drawable selection, or restore the full drawing for an empty selection."""
        drawing = self._draw(selection)
        if selection and not drawing.object_guids:
            return False
        self._isolated_selection = selection
        self._drawing = drawing
        return True

    def refresh(self, change: DocumentChange) -> bool:
        """Return whether the viewport needs new drawing data."""
        if change is DocumentChange.OBJECT_NAME:
            return False
        objects = self._document.scene.object_store
        self._isolated_selection = tuple(guid for guid in self._isolated_selection if guid in objects)
        self._drawing = self._draw(self._isolated_selection)
        return True

    def highlighted_objects(self, selection: Iterable[UUID]) -> tuple[UUID, ...]:
        """Resolve selected objects and selected groups to drawable occurrence GUIDs."""
        drawn = self._drawing.object_guids
        return tuple(guid for guid in self._expanded_selection(selection) if guid in drawn)

    def _draw(self, selection: tuple[UUID, ...]) -> SceneDrawing:
        include = frozenset(self._expanded_selection(selection)) if selection else None
        return self._renderer.draw(self._document.scene, include=include)

    def _expanded_selection(self, selection: Iterable[UUID]) -> tuple[UUID, ...]:
        scene = self._document.scene
        result = {}
        for guid in selection:
            obj = scene.object(guid)
            if isinstance(obj, Group):
                for child in obj.descendants:
                    result[child.guid] = None
            else:
                result[guid] = None
        return tuple(result)
