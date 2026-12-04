"""Exercise the bare, bundled, and app-owned layouts through the desktop host."""

import numpy as np
import pytest
from compas.colors import Color
from compas.geometry import Point
from compas.scene import MeshObject, Scene
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDockWidget, QFileDialog, QLabel, QListWidget, QMenuBar, QToolBar

from compas_viewer_prototype import SceneDocument, Viewer, ViewerConfig, ViewportConfig, WindowConfig
from compas_viewer_prototype.desktop.viewport import surface_format
from compas_viewer_prototype.editor import RenameObject
from compas_viewer_prototype.extensions import Action, Panel, WindowLayout
from compas_viewer_prototype.persistence import SceneFileStore
from compas_viewer_prototype.rendering import MeshRenderer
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


def test_default_scene_panel_tracks_editor_and_edit_menu():
    scene = wall()
    viewer = Viewer(SceneDocument(scene))
    window = viewer._window
    panel = window.findChild(QListWidget)
    assert panel.count() == len(scene.objects)
    assert panel.item(0).text() == scene.objects[0].name

    obj = scene.objects[0]
    original = obj.name
    panel.item(0).setText("Renamed block")
    assert obj.name == "Renamed block"
    assert panel.item(0).text() == "Renamed block"

    toolbar = window.findChild(QToolBar)
    menu_bar = window.findChild(QMenuBar)
    _, edit, view = menu_bar.actions()
    assert toolbar.actions() == view.menu().actions()
    undo, redo = edit.menu().actions()
    undo.trigger()
    assert obj.name == original
    assert panel.item(0).text() == original
    redo.trigger()
    assert obj.name == "Renamed block"
    assert panel.item(0).text() == "Renamed block"
    window.close()


def test_app_can_place_an_action_and_run_it_from_python():
    calls = []

    class App:
        def register(self, registry):
            registry.add_action(Action("app.inspect", "Inspect", calls.append))
            registry.add_panel(Panel("app.info", "Info", lambda viewer: QLabel(viewer.scene.name)))
            registry.set_layout(WindowLayout(toolbar=("app.inspect",), left_panel="app.info"))

    scene = Scene(name="Custom test", context="ViewerPrototype")
    viewer = Viewer(SceneDocument(scene), extensions=[App()])
    window = viewer._window
    assert window.findChild(QMenuBar) is None
    dock = window.findChild(QDockWidget, "app.info")
    assert window.dockWidgetArea(dock) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert dock.widget().text() == "Custom test"

    window.findChild(QToolBar).actions()[0].trigger()
    viewer.run_action("app.inspect")
    assert calls == [viewer, viewer]
    with pytest.raises(KeyError, match="app.inspect"):
        Viewer(SceneDocument(scene), extensions=[]).run_action("app.inspect")
    window.close()


def test_viewer_uses_extension_renderer_at_startup_and_refresh():
    class WallObject(MeshObject):
        pass

    calls = []

    def draw_wall(target: WallObject):
        calls.append(target.name)
        return MeshRenderer.draw(target)

    class App:
        def register(self, registry):
            registry.scene_renderer.register(WallObject, draw_wall)

    source = wall().objects[0]
    scene = Scene(context="ViewerPrototype")
    obj = WallObject(item=source.item, name="Wall")
    scene.add_object(obj)
    viewer = Viewer(SceneDocument(scene), extensions=[App()])
    assert calls == ["Wall"]

    viewer.editor.execute(RenameObject(obj.guid, "Renamed wall"))
    assert calls == ["Wall"]

    obj.name = "Changed through Core"
    viewer.refresh_scene()
    assert calls == ["Wall", "Changed through Core"]
    viewer._window.close()


def test_example_has_custom_controls_and_reuses_fit_scene():
    viewer = Viewer(SceneDocument(wall()), extensions=[MasonryExtension(), MasonryUI()])
    window = viewer._window
    assert [action.text() for action in window.findChild(QToolBar).actions()] == ["Wall Elevation", "Fit Scene"]
    assert [dock.windowTitle() for dock in window.findChildren(QDockWidget)] == ["Wall Inventory"]
    assert window.findChild(QMenuBar) is None
    window.close()


def test_open_action_replaces_document_and_updates_scene_panel(tmp_path, monkeypatch):
    initial = Scene(name="Initial", context="ViewerPrototype")
    path = tmp_path / "wall.compasscene"
    SceneFileStore().save(SceneDocument(wall()), path)
    config = ViewerConfig(window=WindowConfig(width=900, height=540))
    viewer = Viewer(SceneDocument(initial), config=config)
    assert viewer.window.width() == 900
    assert viewer.window.height() == 540

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(path), ""))
    viewer.run_action("viewer.open")
    assert viewer.window.findChild(QListWidget).count() == 12
    assert len(viewer.scene.objects) == 12

    previous = viewer.editor
    unsupported = Scene(context="ViewerPrototype")
    unsupported.add(Point(0, 0, 0))
    SceneFileStore().save(SceneDocument(unsupported), path)
    with pytest.raises(TypeError, match="No renderer"):
        viewer.open_document(path)
    assert viewer.editor is previous
    assert viewer.window.findChild(QListWidget).count() == 12

    saved = tmp_path / "copy.compasscene"

    def choose_save(dialog):
        assert dialog.defaultSuffix() == "compasscene"
        return QFileDialog.DialogCode.Accepted

    monkeypatch.setattr(QFileDialog, "exec", choose_save)
    monkeypatch.setattr(QFileDialog, "selectedFiles", lambda dialog: [str(saved)])
    viewer.run_action("viewer.save_as")
    assert len(SceneFileStore().load(saved).scene.objects) == 12
    viewer.window.close()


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
    background = (0.12, 0.18, 0.32)
    config = ViewerConfig(viewport=ViewportConfig(background=background))
    viewer = Viewer(SceneDocument(scene), config=config, extensions=extensions)
    window = viewer._window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        before = _pixels(viewport.grabFramebuffer())
        assert _shows_clay(before)
        np.testing.assert_allclose(before[0, :3], np.array(background) * 255, atol=1)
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
