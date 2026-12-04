"""Exercise the bare, bundled, and app-owned layouts through the desktop host."""

import numpy as np
import pytest
from compas.colors import Color
from compas.geometry import Box, Point
from compas.scene import MeshObject, Scene
from OpenGL import GL
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage, QPalette, QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDockWidget,
    QFileDialog,
    QLabel,
    QLineEdit,
    QMenuBar,
    QScrollArea,
    QSplitter,
    QToolBar,
    QTreeWidget,
)

from compas_viewer_prototype import SceneDocument, View, Viewer, ViewerConfig, ViewportConfig, WindowConfig
from compas_viewer_prototype.desktop.viewport import surface_format
from compas_viewer_prototype.editor import RenameObject
from compas_viewer_prototype.extensions import Action, Panel, WindowLayout
from compas_viewer_prototype.persistence import SceneFileStore
from compas_viewer_prototype.rendering import MeshRenderer
from compas_viewer_prototype.theme import DARK_THEME, LIGHT_THEME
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
    panel = window.findChild(QTreeWidget)
    assert panel.topLevelItemCount() == len(scene.objects)
    assert panel.topLevelItem(0).text(0) == scene.objects[0].name

    obj = scene.objects[0]
    original = obj.name
    panel.topLevelItem(0).setText(0, "Renamed block")
    assert obj.name == "Renamed block"
    assert panel.topLevelItem(0).text(0) == "Renamed block"

    toolbar = window.findChild(QToolBar)
    menu_bar = window.findChild(QMenuBar)
    _, edit, view = menu_bar.actions()
    assert toolbar.actions() == view.menu().actions()
    assert all(not action.icon().isNull() and action.isIconVisibleInMenu() for action in toolbar.actions())
    assert toolbar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
    undo, redo = edit.menu().actions()
    undo.trigger()
    assert obj.name == original
    assert panel.topLevelItem(0).text(0) == original
    redo.trigger()
    assert obj.name == "Renamed block"
    assert panel.topLevelItem(0).text(0) == "Renamed block"
    window.close()


def test_scene_tree_keeps_hierarchy_selection_and_expansion():
    scene = Scene(context="ViewerPrototype")
    meshes = Box(1, 1, 1).to_tessellation().to_mesh()
    group = scene.add_group("Building")
    branch = scene.add_group("Floor", parent=group)
    child = branch.add(meshes, name="Inside")
    scene.add(meshes, name="Outside")
    viewer = Viewer(SceneDocument(scene))
    try:
        tree = viewer.window.findChild(QTreeWidget)
        assert tree.topLevelItemCount() == 2
        root_item = tree.topLevelItem(0)
        branch_item = root_item.child(0)
        child_item = branch_item.child(0)
        assert (root_item.text(0), branch_item.text(0), child_item.text(0)) == ("Building", "Floor", "Inside")
        assert tree.topLevelItem(1).text(0) == "Outside"
        assert tuple(scene.item_store) == (meshes.guid,)

        branch_item.setExpanded(False)
        viewer.editor.execute(RenameObject(child.guid, "Renamed"))
        assert child_item.text(0) == "Renamed"
        assert not branch_item.isExpanded()

        viewer.select_object(child.guid)
        assert tree.currentItem() is child_item
        assert branch_item.isExpanded()
        branch_item.setExpanded(False)
        group.add(meshes, name="New sibling")
        viewer.refresh_scene()
        new_branch = tree.topLevelItem(0).child(0)
        assert not new_branch.isExpanded()
        assert tree.currentItem() is new_branch.child(0)
        assert viewer.selected_object_guid == child.guid
        assert tree.topLevelItem(0).child(1).text(0) == "New sibling"
    finally:
        viewer.window.close()


def test_object_settings_edit_multiple_selected_objects_once_per_change():
    scene = wall()
    first, second = scene.objects[:2]
    previous_colors = (first.color.hex, second.color.hex)
    second.show = False
    viewer = Viewer(SceneDocument(scene))
    try:
        viewer.select_objects((first.guid, second.guid))
        panel = viewer.window.findChild(QTreeWidget)
        assert [item.text(0) for item in panel.selectedItems()] == [first.name, second.name]
        color = viewer.window.findChild(QLineEdit, "object.color")
        visible = viewer.window.findChild(QCheckBox, "object.show")
        name = viewer.window.findChild(QLineEdit, "object.name")
        assert color.placeholderText() == name.placeholderText() == "Mixed"
        assert visible.checkState() == Qt.CheckState.PartiallyChecked

        visible.click()
        assert first.show is True and second.show is True
        viewer.run_action("viewer.undo")
        assert first.show is True and second.show is False
        assert visible.checkState() == Qt.CheckState.PartiallyChecked

        QTest.keyClicks(color, "#00ff00")
        QTest.keyClick(color, Qt.Key.Key_Return)
        assert first.color.hex == second.color.hex == "#00ff00"
        viewer.run_action("viewer.undo")
        assert (first.color.hex, second.color.hex) == previous_colors
        assert color.placeholderText() == "Mixed"
        viewer.run_action("viewer.redo")
        assert first.color.hex == second.color.hex == "#00ff00"
        assert viewer.selected_object_guids == (first.guid, second.guid)
    finally:
        viewer.window.close()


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
    assert viewer.window.findChild(QTreeWidget).topLevelItemCount() == 12
    assert len(viewer.scene.objects) == 12

    previous = viewer.editor
    unsupported = Scene(context="ViewerPrototype")
    unsupported.add(Point(0, 0, 0))
    SceneFileStore().save(SceneDocument(unsupported), path)
    with pytest.raises(TypeError, match="No renderer"):
        viewer.open_document(path)
    assert viewer.editor is previous
    assert viewer.window.findChild(QTreeWidget).topLevelItemCount() == 12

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
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        for _ in range(10):
            QTest.qWait(100)
            image = window.screen().grabWindow(window.winId()).toImage()
            if not image.isNull() and _shows_clay(_pixels(image)):
                break
        else:
            pytest.fail("The composed window does not show the rendered wall.")
        before = _pixels(viewport.grabFramebuffer())
        assert _shows_clay(before)
        assert np.any(np.all(np.abs(before[:, :3] - np.array(background) * 255) <= 1, axis=1))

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


@pytest.mark.parametrize(("appearance", "theme"), [("light", LIGHT_THEME), ("dark", DARK_THEME)], ids=["light", "dark"])
def test_native_selection_grid_theme_and_multisampling(application, appearance, theme):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Assembly")
    block = group.add(Box(1, 1, 1).to_tessellation().to_mesh(), color="ff0000")
    viewer = Viewer(
        SceneDocument(scene),
        config=ViewerConfig(appearance=appearance, viewport=ViewportConfig(initial_view=View.TOP)),
    )
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    panel = window.findChild(QTreeWidget)
    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert window.palette().color(QPalette.ColorRole.Window).name() == theme.window.lower()
        image = viewport.grabFramebuffer()
        assert np.any(np.all(np.abs(_pixels(image)[:, :3] - np.array(theme.background) * 255) <= 1, axis=1))
        center_x, center_y = image.width() // 2, image.height() // 2
        red = image.pixelColor(center_x, center_y)
        assert red.red() > red.blue()

        viewport.makeCurrent()
        try:
            assert int(GL.glGetIntegerv(GL.GL_SAMPLES)) > 1
            assert GL.glIsEnabled(GL.GL_MULTISAMPLE)
        finally:
            viewport.doneCurrent()

        group_item = panel.topLevelItem(0)
        block_item = group_item.child(0)
        row_center = panel.visualItemRect(block_item).center()
        QTest.mouseClick(panel.viewport(), Qt.MouseButton.LeftButton, pos=row_center)
        assert viewer.selected_object_guid == block.guid
        blue = viewport.grabFramebuffer().pixelColor(center_x, center_y)
        assert blue.blue() > blue.red()
        assert block.color.rgb == (1.0, 0.0, 0.0)
        viewer.select_object(group.guid)
        assert panel.currentItem() is group_item
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == blue
        viewer.select_object(block.guid)

        color = window.findChild(QLineEdit, "object.color")
        color.selectAll()
        QTest.keyClicks(color, "#00ff00")
        QTest.keyClick(color, Qt.Key.Key_Return)
        green = viewport.grabFramebuffer().pixelColor(center_x, center_y)
        assert block.color.hex == "#00ff00"
        assert green.green() > blue.green()
        viewer.run_action("viewer.undo")
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == blue
        viewer.run_action("viewer.redo")
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == green

        visible = window.findChild(QCheckBox, "object.show")
        visible.click()
        assert block.show is False
        assert viewer.selected_object_guid == block.guid
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) != green
        viewer.run_action("viewer.undo")
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == green

        viewer.select_object(None)
        group_item.setExpanded(False)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guid == block.guid
        assert panel.currentItem() is block_item
        assert group_item.isExpanded()

        grid = _pixels(viewport.grabFramebuffer())
        viewer.run_action("viewer.grid")
        assert np.count_nonzero(grid != _pixels(viewport.grabFramebuffer())) > 500

        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().topLeft() + QPoint(2, 2))
        assert viewer.selected_object_guid is None
        assert panel.currentItem() is None
    finally:
        window.close()


def test_native_scene_sidebar_width_split_and_scroll(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop.")

    viewer = Viewer(SceneDocument(wall()), config=ViewerConfig(window=WindowConfig(height=480)))
    window = viewer.window
    dock = window.findChild(QDockWidget, "viewer.scene")
    tree = dock.findChild(QTreeWidget)
    splitter = dock.findChild(QSplitter)
    settings = splitter.widget(1)
    assert isinstance(settings, QScrollArea)
    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        QTest.qWait(50)
        width = dock.width()
        initial = splitter.sizes()
        assert abs(3 * initial[1] - sum(initial)) <= 3

        tree.setCurrentItem(tree.topLevelItem(0))
        QTest.qWait(50)
        assert dock.width() == width
        assert splitter.sizes() == initial
        scroll = settings.verticalScrollBar()
        assert scroll.maximum() > 0
        scroll.setValue(scroll.maximum())
        assert scroll.value() > 0

        handle = splitter.handle(1)
        center = handle.rect().center()
        end = center + QPoint(0, 50)
        QTest.mousePress(handle, Qt.MouseButton.LeftButton, pos=center)
        QTest.mouseMove(handle, end)
        QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=end)
        adjusted = splitter.sizes()
        assert adjusted[1] < initial[1] - 10

        tree.setCurrentItem(tree.topLevelItem(1))
        QTest.qWait(50)
        assert dock.width() == width
        assert splitter.sizes() == adjusted
    finally:
        window.close()
