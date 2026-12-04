"""Build a Qt window from registered contributions and a layout."""

from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import QDockWidget, QMainWindow

from ..extensions import ExtensionRegistry, WindowLayout

if TYPE_CHECKING:
    from ..config import WindowConfig
    from ..viewer import Viewer
    from .viewport import Viewport


class ViewerWindow(QMainWindow):
    """Host the viewport and contributions belonging to one Viewer.

    Use `Viewer.window` to get the window created for the active document.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> from compas_viewer_prototype import SceneDocument, Viewer
    >>> viewer = Viewer(SceneDocument(Scene(context="ViewerPrototype")), extensions=[])
    >>> isinstance(viewer.window, ViewerWindow)
    True

    """

    scene_refreshed = Signal()

    def __init__(self, viewport: "Viewport", title: str, config: "WindowConfig") -> None:
        super().__init__()
        self._viewport = viewport
        self.setCentralWidget(viewport)
        self.setWindowTitle(title)
        self.resize(config.width, config.height)

    def build_layout(self, viewer: "Viewer", registry: ExtensionRegistry, layout: WindowLayout) -> None:
        """Mount registered contributions after the Viewer facade is ready."""
        used_ids = dict.fromkeys((*layout.toolbar, *(key for menu in layout.menus for key in menu.actions)))
        actions = {}
        for key in used_ids:
            definition = registry.actions[key]
            action = QAction(definition.title, self)
            action.triggered.connect(partial(viewer.run_action, key))
            actions[key] = action
        for definition in layout.menus:
            menu = self.menuBar().addMenu(definition.title)
            for key in definition.actions:
                menu.addAction(actions[key])
        if layout.toolbar:
            toolbar = self.addToolBar("Tools")
            for key in layout.toolbar:
                toolbar.addAction(actions[key])
        for panel_id, area in (
            (layout.left_panel, Qt.DockWidgetArea.LeftDockWidgetArea),
            (layout.right_panel, Qt.DockWidgetArea.RightDockWidgetArea),
        ):
            if panel_id is not None:
                panel = registry.panels[panel_id]
                dock = QDockWidget(panel.title, self)
                dock.setObjectName(panel_id)
                dock.setWidget(panel.create(viewer))
                self.addDockWidget(area, dock)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._viewport.release_renderer()
        super().closeEvent(event)
