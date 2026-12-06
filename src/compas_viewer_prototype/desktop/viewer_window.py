"""Build a Qt window from registered contributions and a layout."""

from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt, Signal, Slot
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import QApplication, QDockWidget, QMainWindow, QMenu, QToolBar

from ..extensions import ExtensionRegistry, Menu, Sidebar, WindowLayout
from ..theme import Appearance
from .icons import action_icon
from .theme import dock_separator_style, resolve_theme, toolbar_style, window_palette

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable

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
    selection_changed = Signal()
    isolation_changed = Signal()

    def __init__(self, viewport: "Viewport", title: str, config: "WindowConfig", appearance: Appearance) -> None:
        super().__init__()
        self._viewport = viewport
        self._appearance: Appearance = appearance
        self._sidebars: dict[Sidebar, QDockWidget] = {}
        self._toolbar: QToolBar | None = None
        self._action_icons: list[tuple[QAction, Traversable]] = []
        self.setCentralWidget(viewport)
        self.setWindowTitle(title)
        self.resize(config.width, config.height)
        style_hints = QApplication.styleHints()
        self._apply_theme(style_hints.colorScheme())
        style_hints.colorSchemeChanged.connect(self._system_theme_changed)

    @property
    def appearance(self) -> Appearance:
        """The selected system, light, or dark appearance."""
        return self._appearance

    def set_appearance(self, appearance: Appearance) -> None:
        """Apply the appearance to the window and viewport."""
        self._appearance = appearance
        self._apply_theme(QApplication.styleHints().colorScheme())

    def has_sidebar(self, side: Sidebar) -> bool:
        """Whether the layout provides a panel on this side."""
        return side in self._sidebars

    def toggle_sidebar(self, side: Sidebar) -> None:
        """Toggle the panel assigned to this side by the layout."""
        if dock := self._sidebars.get(side):
            dock.setVisible(dock.isHidden())

    def build_layout(self, viewer: "Viewer", registry: ExtensionRegistry, layout: WindowLayout) -> None:
        """Mount registered contributions after the Viewer facade is ready."""
        actions: dict[str, QAction] = {}
        for key in layout.action_ids():
            definition = registry.actions[key]
            action = QAction(definition.title, self)
            action.triggered.connect(partial(viewer.run_action, key))
            actions[key] = action
            if definition.icon is not None:
                self._action_icons.append((action, definition.icon))
                action.setIconVisibleInMenu(True)
        for definition in layout.menus:
            self._populate_menu(self.menuBar().addMenu(definition.title), definition, actions)
        if layout.toolbar:
            toolbar = self.addToolBar("Tools")
            toolbar.setObjectName("viewerTools")
            toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            toolbar.setIconSize(QSize(20, 20))
            for key in layout.toolbar:
                toolbar.addAction(actions[key])
            self._toolbar = toolbar
        sidebars: tuple[tuple[Sidebar, str | None, Qt.DockWidgetArea], ...] = (
            ("left", layout.left_panel, Qt.DockWidgetArea.LeftDockWidgetArea),
            ("right", layout.right_panel, Qt.DockWidgetArea.RightDockWidgetArea),
        )
        for side, panel_id, area in sidebars:
            if panel_id is not None:
                panel = registry.panels[panel_id]
                dock = QDockWidget(panel.title, self)
                dock.setObjectName(panel_id)
                dock.setWidget(panel.create(viewer))
                dock.setAllowedAreas(area)
                self.addDockWidget(area, dock)
                self._sidebars[side] = dock

        def update_enabled() -> None:
            for key, action in actions.items():
                if enabled := registry.actions[key].enabled:
                    action.setEnabled(enabled(viewer))

        self.scene_refreshed.connect(update_enabled)
        self.selection_changed.connect(update_enabled)
        self.isolation_changed.connect(update_enabled)
        update_enabled()

        self._apply_theme(QApplication.styleHints().colorScheme())

    def _populate_menu(self, menu: QMenu, definition: Menu, actions: dict[str, QAction]) -> None:
        for item in definition.actions:
            if isinstance(item, Menu):
                self._populate_menu(menu.addMenu(item.title), item, actions)
            else:
                menu.addAction(actions[item])

    @Slot(Qt.ColorScheme)
    def _system_theme_changed(self, scheme: Qt.ColorScheme) -> None:
        if self._appearance == "system":
            self._apply_theme(scheme)

    def _apply_theme(self, scheme: Qt.ColorScheme) -> None:
        theme = resolve_theme(self._appearance, scheme)
        if self._sidebars:
            self.setStyleSheet(dock_separator_style(theme))
        if self._toolbar is not None:
            self._toolbar.setStyleSheet(toolbar_style(theme))
        self.setPalette(window_palette(theme))
        self._viewport.set_theme(theme)
        for action, source in self._action_icons:
            action.setIcon(action_icon(source, theme.text))

    def closeEvent(self, event: QCloseEvent) -> None:
        self._viewport.release_renderer()
        super().closeEvent(event)
