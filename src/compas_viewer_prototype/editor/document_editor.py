"""Apply commands and publish committed edits independently of the desktop."""

from collections.abc import Callable
from functools import partial

from .commands import EditCommand
from .scene_document import DocumentChange, SceneDocument


class DocumentEditor:
    """Run edits and keep the undo and redo history for a working document.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> from compas_viewer_prototype.editor import RenameObject
    >>> scene = Scene(context="ViewerPrototype")
    >>> marker = scene.add(Point(0, 0, 0), name="Marker")
    >>> editor = DocumentEditor(SceneDocument(scene))
    >>> editor.execute(RenameObject(marker.guid, "Control point"))
    True
    >>> editor.undo()
    True
    >>> marker.name
    'Marker'

    """

    def __init__(self, document: SceneDocument) -> None:
        self.document = document
        self._undo: list[EditCommand] = []
        self._redo: list[EditCommand] = []
        self._saved_depth: int | None = 0
        self._listeners: list[Callable[[DocumentChange], None]] = []

    @property
    def is_modified(self) -> bool:
        """Whether the working document differs from the last saved state."""
        return len(self._undo) != self._saved_depth

    def mark_saved(self) -> None:
        """Record the current history position after a successful save."""
        self._saved_depth = len(self._undo)

    def subscribe(self, callback: Callable[[DocumentChange], None]) -> Callable[[], None]:
        """Observe changes and return a function to remove the subscription."""
        self._listeners.append(callback)
        return partial(self._listeners.remove, callback)

    def execute(self, command: EditCommand) -> bool:
        """Apply an edit and record its inverse if it changed the document."""
        inverse = command.apply(self.document)
        if inverse is None:
            return False
        if self._saved_depth is not None and self._saved_depth > len(self._undo):
            self._saved_depth = None
        self._undo.append(inverse)
        self._redo.clear()
        self._notify(command.change)
        return True

    def undo(self) -> bool:
        """Reverse the most recent edit, if one is available."""
        return self._replay(self._undo, self._redo)

    def redo(self) -> bool:
        """Apply the most recently undone edit, if one is available."""
        return self._replay(self._redo, self._undo)

    def refresh_scene(self) -> None:
        """Publish changes made directly through Core and reset edit history."""
        self._saved_depth = None
        self._undo.clear()
        self._redo.clear()
        self._notify(DocumentChange.SCENE)

    def _replay(self, source: list[EditCommand], destination: list[EditCommand]) -> bool:
        if not source:
            return False
        command = source[-1]
        inverse = command.apply(self.document)
        source.pop()
        if inverse is None:
            return False
        destination.append(inverse)
        self._notify(command.change)
        return True

    def _notify(self, change: DocumentChange) -> None:
        for callback in tuple(self._listeners):
            callback(change)
