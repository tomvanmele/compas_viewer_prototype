"""Public Viewer facade and assembly point."""

from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

from compas.scene import Scene

from .config import ViewerConfig
from .editor import DocumentChange, DocumentEditor, DocumentStore, SceneDocument
from .extensions import ExtensionRegistry, ViewerExtension
from .interaction import View
from .persistence import SceneFileStore
from .rendering import ScenePresenter

if TYPE_CHECKING:
    from PySide6.QtCore import SignalInstance
    from PySide6.QtWidgets import QMainWindow


class Viewer:
    """Display a scene document using the standard UI or a set of supplied extensions.

    Omit extensions for the standard UI. Pass an empty iterable for the bare
    viewport. An explicit list supplies the contributions for this instance.

    Call `show()` from a desktop Python session.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> scene = Scene(context="ViewerPrototype")
    >>> _ = scene.add(Box(1, 1, 1).to_tessellation().to_mesh())
    >>> viewer = Viewer(SceneDocument(scene))
    >>> viewer.set_view(View.TOP)
    >>> viewer.show()  # doctest: +SKIP

    """

    def __init__(
        self,
        document: SceneDocument,
        *,
        config: ViewerConfig | None = None,
        store: DocumentStore | None = None,
        extensions: Iterable[ViewerExtension] | None = None,
    ) -> None:
        self.config = config if config is not None else ViewerConfig()
        self.store = store if store is not None else SceneFileStore()
        if extensions is None:
            from .standard import DefaultViewerUI

            extensions = (DefaultViewerUI(),)
        registry = ExtensionRegistry()
        for extension in extensions:
            extension.register(registry)
        layout = registry.resolve_layout()
        self.editor = DocumentEditor(document)
        self._selected_object_guid: UUID | None = None
        self._scene_renderer = registry.scene_renderer
        self._presenter = ScenePresenter(document, self._scene_renderer)

        from PySide6.QtGui import QSurfaceFormat
        from PySide6.QtWidgets import QApplication

        from .desktop.viewer_window import ViewerWindow
        from .desktop.viewport import Viewport, surface_format

        app = QApplication.instance()
        if app is None:
            QSurfaceFormat.setDefaultFormat(surface_format(self.config.viewport.samples))
            app = QApplication([])
        if not isinstance(app, QApplication):
            raise TypeError("Viewer needs a Qt GUI application.")
        self._app = app
        self._viewport = Viewport(self._presenter.drawing, self.config.viewport)
        self._viewport.object_picked.connect(self.select_object)
        self._actions = dict(registry.actions)
        self._window = ViewerWindow(self._viewport, layout.title, self.config.window, self.config.appearance)
        self._unsubscribe_editor = self.editor.subscribe(self._document_changed)
        self._window.build_layout(self, registry, layout)

    @property
    def window(self) -> "QMainWindow":
        """The main window, suitable as the parent for extension dialogs."""
        return self._window

    @property
    def scene(self) -> Scene:
        """The Core scene in the active document."""
        return self.editor.document.scene

    @property
    def scene_refreshed(self) -> "SignalInstance":
        """Signal emitted after Viewer has applied a document change."""
        return self._window.scene_refreshed

    @property
    def selection_changed(self) -> "SignalInstance":
        """Signal emitted when the selected scene-object GUID changes."""
        return self._window.selection_changed

    @property
    def selected_object_guid(self) -> UUID | None:
        """The selected scene-object GUID, if any."""
        return self._selected_object_guid

    def select_object(self, guid: UUID | None) -> None:
        """Select an object in this scene or clear the selection."""
        if guid == self._selected_object_guid:
            return
        if guid is not None:
            self.scene.object(guid)
        self._selected_object_guid = guid
        self._viewport.set_selected(guid)
        self.selection_changed.emit()

    def toggle_grid(self) -> None:
        """Show or hide the viewport grid and axes."""
        self._viewport.toggle_grid()

    def open_document(self, path: Path) -> None:
        """Open a file and present it as a new working document."""
        document = self.store.load(path)
        presenter = ScenePresenter(document, self._scene_renderer)
        self._unsubscribe_editor()
        self.editor = DocumentEditor(document)
        self._unsubscribe_editor = self.editor.subscribe(self._document_changed)
        self._presenter = presenter
        self._viewport.set_drawing(presenter.drawing)
        self.select_object(None)
        self.fit_scene()
        self.scene_refreshed.emit()

    def save_document(self, path: Path) -> None:
        """Save the current working document without changing its edit history."""
        self.store.save(self.editor.document, path)

    def run_action(self, action_id: str) -> None:
        """Run a registered action, including actions without a UI control."""
        self._actions[action_id].run(self)

    def fit_scene(self) -> None:
        """Frame the displayed meshes."""
        self._viewport.fit_scene()

    def set_view(self, view: View) -> None:
        """Choose a camera preset."""
        self._viewport.set_view(view)

    def refresh_scene(self) -> None:
        """Display edits made directly to the Core scene."""
        self.editor.refresh_scene()

    def show(self) -> None:
        """Show the window and run Qt when the caller has no active event loop."""
        self._window.show()
        self._viewport.setFocus()
        if self._app.thread().loopLevel() == 0:
            self._app.exec()

    def _document_changed(self, change: DocumentChange) -> None:
        if self._presenter.refresh(change):
            self._viewport.set_drawing(self._presenter.drawing)
            if self._selected_object_guid is not None and self._selected_object_guid not in self.scene.object_store:
                self.select_object(None)
        self.scene_refreshed.emit()
