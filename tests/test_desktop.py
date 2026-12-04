"""Exercise the bare, bundled, and app-owned layouts through the desktop host."""

import numpy as np
import pytest
from compas.colors import Color
from compas.scene import Scene
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDockWidget, QLabel, QListWidget, QMenuBar, QToolBar

from compas_viewer_prototype import Viewer
from compas_viewer_prototype.desktop.viewport import surface_format
from compas_viewer_prototype.extensions import Action, Panel, WindowLayout
from examples.masonry_viewer import MasonryExtension, MasonryUI, wall


@pytest.fixture(scope="module", autouse=True)
def application():
    with pytest.MonkeyPatch.context() as environment:
        if not QApplication.instance():
            import os

            if "QT_QPA_PLATFORM" not in os.environ:
                environment.setenv("QT_QPA_PLATFORM", "offscreen")
            QSurfaceFormat.setDefaultFormat(surface_format())
        app = QApplication.instance() or QApplication([])
        yield app


def test_default_scene_panel_updates_after_refresh():
    scene = wall()
    viewer = Viewer(scene)
    window = viewer._window
    panel = window.findChild(QListWidget)
    assert panel.count() == len(scene.objects)
    assert panel.item(0).text() == scene.objects[0].name

    obj = scene.objects[0]
    obj.name = "Renamed block"
    viewer.refresh_scene()
    assert panel.item(0).text() == "Renamed block"

    toolbar = window.findChild(QToolBar)
    menu_bar = window.findChild(QMenuBar)
    assert toolbar.actions() == menu_bar.actions()[0].menu().actions()
    window.close()


def test_app_can_place_an_action_and_run_it_from_python():
    calls = []

    class App:
        def register(self, registry):
            registry.add_action(Action("app.inspect", "Inspect", calls.append))
            registry.add_panel(Panel("app.info", "Info", lambda viewer: QLabel(viewer.scene.name)))
            registry.set_layout(WindowLayout(toolbar=("app.inspect",), left_panel="app.info"))

    scene = Scene(name="Custom test", context="ViewerPrototype")
    viewer = Viewer(scene, extensions=[App()])
    window = viewer._window
    assert window.findChild(QMenuBar) is None
    dock = window.findChild(QDockWidget, "app.info")
    assert window.dockWidgetArea(dock) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert dock.widget().text() == "Custom test"

    window.findChild(QToolBar).actions()[0].trigger()
    viewer.run_action("app.inspect")
    assert calls == [viewer, viewer]
    with pytest.raises(KeyError, match="app.inspect"):
        Viewer(scene, extensions=[]).run_action("app.inspect")
    window.close()


def test_example_has_custom_controls_and_reuses_fit_scene():
    viewer = Viewer(wall(), extensions=[MasonryExtension(), MasonryUI()])
    window = viewer._window
    assert [action.text() for action in window.findChild(QToolBar).actions()] == ["Wall Elevation", "Fit Scene"]
    assert [dock.windowTitle() for dock in window.findChildren(QDockWidget)] == ["Wall Inventory"]
    assert window.findChild(QMenuBar) is None
    window.close()


def _pixels(image):
    assert not image.isNull()
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    return np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape(-1, 4).copy()


def _shows_clay(pixels):
    return np.count_nonzero(pixels[:, 0].astype(int) - pixels[:, 2].astype(int) > 20) > 500


@pytest.mark.parametrize("profile", ["bare", "standard", "masonry"])
def test_native_viewport_draws_and_changes_view(profile, application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = wall()
    scene.objects[0].color = Color.from_hex("#DD6622")
    extensions = {"bare": (), "standard": None, "masonry": (MasonryExtension(), MasonryUI())}[profile]
    viewer = Viewer(scene, extensions=extensions)
    window = viewer._window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        before = _pixels(viewport.grabFramebuffer())
        assert _shows_clay(before)
        for _ in range(5):
            QTest.qWait(100)
            image = window.screen().grabWindow(window.winId()).toImage()
            if not image.isNull() and _shows_clay(_pixels(image)):
                break
        else:
            pytest.fail("The composed window does not show the rendered wall.")

        if profile == "bare":
            assert window.findChild(QToolBar) is None
            assert not window.findChildren(QDockWidget)
            QTest.keyClick(viewport, Qt.Key.Key_2)
        else:
            actions = window.findChild(QToolBar).actions()
            title = "Top" if profile == "standard" else "Wall Elevation"
            next(action for action in actions if action.text() == title).trigger()
        after = _pixels(viewport.grabFramebuffer())
        assert _shows_clay(after)
        assert np.count_nonzero(before != after) > 1000
    finally:
        window.close()
