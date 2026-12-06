"""Apply commands and publish committed edits independently of the desktop."""

from collections.abc import Callable
from functools import partial

from .commands import EditCommand
from .scene_document import DocumentChange
from .scene_document import SceneDocument


class DocumentEditor:
    """Run edits and keep the undo and redo history for a working document.

    Parameters
    ----------
    document
        The working scene document.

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
        """Start an editor and an empty history for a working document.

        Parameters
        ----------
        document
            The working scene document.

        Examples
        --------
        ```python
        editor = DocumentEditor(SceneDocument(scene))
        ```

        """
        self.document = document
        self._undo: list[EditCommand] = []
        self._redo: list[EditCommand] = []
        self._saved_depth: int | None = 0
        self._listeners: list[Callable[[DocumentChange], None]] = []

    @property
    def is_modified(self) -> bool:
        """Whether the working document differs from the last saved state.

        Returns
        -------
        bool
            Whether the working document differs from the last saved state.

        Examples
        --------
        ```python
        editor.is_modified
        ```

        """
        return len(self._undo) != self._saved_depth

    def mark_saved(self) -> None:
        """Record the current history position after a successful save.

        Examples
        --------
        ```python
        editor.mark_saved()  # Call after persisting the current document.
        ```

        """
        self._saved_depth = len(self._undo)

    def subscribe(self, callback: Callable[[DocumentChange], None]) -> Callable[[], None]:
        """Observe changes and return a function to remove the subscription.

        Parameters
        ----------
        callback
            The callable invoked with each document change.

        Returns
        -------
        Callable[[], None]
            A callable that removes the subscription.

        Examples
        --------
        ```python
        unsubscribe = editor.subscribe(changes.append)
        ```

        """
        self._listeners.append(callback)
        return partial(self._listeners.remove, callback)

    def execute(self, command: EditCommand) -> bool:
        """Apply an edit and record its inverse if it changed the document.

        Parameters
        ----------
        command
            The edit command to run.

        Returns
        -------
        bool
            Whether the command changed the working document.

        Examples
        --------
        ```python
        changed = editor.execute(RenameObject(occurrence.guid, "Pier"))
        ```

        """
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
        """Reverse the most recent edit, if one is available.

        Returns
        -------
        bool
            Whether an edit was undone.

        Examples
        --------
        ```python
        editor.undo()
        ```

        """
        return self._replay(self._undo, self._redo)

    def redo(self) -> bool:
        """Apply the most recently undone edit, if one is available.

        Returns
        -------
        bool
            Whether an edit was reapplied.

        Examples
        --------
        ```python
        editor.redo()
        ```

        """
        return self._replay(self._redo, self._undo)

    def refresh_scene(self) -> None:
        """Publish changes made directly through Core and reset edit history.

        Examples
        --------
        ```python
        editor.refresh_scene()  # Publish changes made directly through Core.
        ```

        """
        self._saved_depth = None
        self._undo.clear()
        self._redo.clear()
        self._notify(DocumentChange.SCENE)

    def _replay(self, source: list[EditCommand], destination: list[EditCommand]) -> bool:
        """Apply a history command and move its inverse to the opposite stack.

        Parameters
        ----------
        source
            The history stack to pop and apply an edit from.
        destination
            The history stack that receives the inverse of a replayed edit.

        Returns
        -------
        bool
            Whether a history command was replayed.

        Examples
        --------
        ```python
        editor._replay(editor._undo, editor._redo)
        ```

        """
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
        """Notify the currently subscribed document observers.

        Parameters
        ----------
        change
            The part of the working document that changed.

        Examples
        --------
        ```python
        editor._notify(DocumentChange.SCENE)
        ```

        """
        for callback in tuple(self._listeners):
            callback(change)
