"""Public Viewer facade and assembly point."""

from collections.abc import Iterable
from typing import TYPE_CHECKING

from compas.scene import Scene

from .editor import DocumentChange, DocumentEditor, SceneDocument
from .extensions import ExtensionRegistry, ViewerExtension
from .interaction import View
from .rendering import ScenePresenter

if TYPE_CHECKING:
    from PySide6.QtCore import SignalInstance


class Viewer:
    """Display a scene document using the standard UI or a set of supplied extensions.

    Omit extensions for the standard UI. Pass an empty iterable for the bare
    viewport. An explicit list supplies the contributions for this instance.

    """

    def __init__(self, document: SceneDocument, *, extensions: Iterable[ViewerExtension] | None = None) -> None:
        if extensions is None:
            from .standard import DefaultViewerUI

            extensions = (DefaultViewerUI(),)
        registry = ExtensionRegistry()
        for extension in extensions:
            extension.register(registry)
        layout = registry.resolve_layout()
        self.editor = DocumentEditor(document)
        self._presenter = ScenePresenter(document, registry.scene_renderer)

        from PySide6.QtGui import QSurfaceFormat
        from PySide6.QtWidgets import QApplication

        from .desktop.viewport import Viewport, surface_format
        from .desktop.window import ViewerWindow

        app = QApplication.instance()
        if app is None:
            QSurfaceFormat.setDefaultFormat(surface_format())
            app = QApplication([])
        if not isinstance(app, QApplication):
            raise TypeError("Viewer needs a Qt GUI application.")
        self._app = app
        self._viewport = Viewport(self._presenter.vertices)
        self._actions = dict(registry.actions)
        self._window = ViewerWindow(self._viewport, layout.title)
        self.editor.subscribe(self._document_changed)
        self._window.build_layout(self, registry, layout)

    @property
    def scene(self) -> Scene:
        """The Core scene in the active document."""
        return self.editor.document.scene

    @property
    def scene_refreshed(self) -> "SignalInstance":
        """Signal emitted after Viewer has applied a document change."""
        return self._window.scene_refreshed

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
            self._viewport.set_vertices(self._presenter.vertices)
        self.scene_refreshed.emit()
