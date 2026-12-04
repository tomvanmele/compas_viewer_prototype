"""Exercise the bare, bundled, and app-owned layouts through the desktop host."""

import numpy as np
import pytest
from compas.colors import Color
from compas.geometry import Box, Point
from compas.scene import MeshObject, Scene
from OpenGL import GL
from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPalette, QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenuBar,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QToolBar,
    QTreeWidget,
)

from compas_viewer_prototype import (
    GridSettings,
    SceneDocument,
    View,
    Viewer,
    ViewerConfig,
    ViewportConfig,
    WindowConfig,
)
from compas_viewer_prototype.desktop.viewport import surface_format
from compas_viewer_prototype.editor import RenameObject
from compas_viewer_prototype.extensions import Action, Menu, Panel, WindowLayout
from compas_viewer_prototype.persistence import SceneFileStore
from compas_viewer_prototype.rendering import MeshRenderer
from compas_viewer_prototype.standard import register_sidebar_actions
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
    _, edit, view, _ = menu_bar.actions()
    assert toolbar.actions() == view.menu().actions()[: len(toolbar.actions())]
    assert all(not action.icon().isNull() and action.isIconVisibleInMenu() for action in toolbar.actions())
    assert toolbar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
    undo, redo, *_ = edit.menu().actions()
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

        viewport = window.centralWidget()
        window_width = window.width()
        target = window.windowHandle()
        for delta in (-60, 60):
            divider_width = dock.geometry().left() - viewport.geometry().right() - 1
            assert divider_width >= 6
            center = QPoint(dock.geometry().left() - divider_width // 2, viewport.geometry().center().y())
            end = center + QPoint(delta, 0)
            previous_width = dock.width()
            QTest.mouseMove(target, center)
            QTest.mousePress(target, Qt.MouseButton.LeftButton, pos=center)
            QTest.mouseMove(target, end)
            QTest.mouseRelease(target, Qt.MouseButton.LeftButton, pos=end)
            assert abs(dock.width() - (previous_width - delta)) <= 2
            assert window.width() == window_width
    finally:
        window.close()


def _menu_action(viewer, menu_name, action_name):
    menu = next(action.menu() for action in viewer.window.menuBar().actions() if action.text() == menu_name)
    return next(action for action in menu.actions() if action.text() == action_name)


def test_theme_switch_updates_toolbar_and_native_menu_icons():
    viewer = Viewer(SceneDocument(wall()), config=ViewerConfig(appearance="light"))
    toolbar = viewer.window.findChild(QToolBar)
    toolbar_action = toolbar.actions()[0]
    menu_action = _menu_action(viewer, "File", "Open Document…")
    try:
        for appearance, theme in (("light", LIGHT_THEME), ("dark", DARK_THEME), ("light", LIGHT_THEME)):
            viewer.set_appearance(appearance)
            color = QColor(theme.text).getRgb()
            for action in (toolbar_action, menu_action):
                icon = action.icon()
                assert icon.isMask()
                pixels = _pixels(icon.pixmap(QSize(20, 20), 2.0).toImage())
                assert np.any(np.all(pixels == color, axis=1))
    finally:
        viewer.window.close()


def test_document_actions_save_and_confirm_replacement(tmp_path, monkeypatch):
    viewer = Viewer(SceneDocument(wall()))
    path = tmp_path / "wall.compasscene"
    try:
        monkeypatch.setattr(QFileDialog, "exec", lambda dialog: QDialog.DialogCode.Accepted)
        monkeypatch.setattr(QFileDialog, "selectedFiles", lambda dialog: [str(path)])
        _menu_action(viewer, "File", "Save Document").trigger()
        assert viewer.document_path == path
        assert not viewer.has_unsaved_changes

        first = viewer.scene.objects[0]
        viewer.editor.execute(RenameObject(first.guid, "Revised"))
        assert viewer.has_unsaved_changes
        decision = QMessageBox.StandardButton.Cancel
        monkeypatch.setattr(QMessageBox, "question", lambda *args: decision)
        _menu_action(viewer, "File", "New Document").trigger()
        assert viewer.scene.objects[0] is first

        decision = QMessageBox.StandardButton.Save
        _menu_action(viewer, "File", "New Document").trigger()
        assert viewer.scene.objects == []
        assert viewer.document_path is None
        assert not viewer.has_unsaved_changes
        assert SceneFileStore().load(path).scene.objects[0].name == "Revised"
        assert not viewer.editor.undo()

        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(path), ""))
        _menu_action(viewer, "File", "Open Document…").trigger()
        assert viewer.scene.objects[0].name == "Revised"
        assert viewer.document_path == path
        assert not viewer.has_unsaved_changes
    finally:
        viewer.window.close()


def test_sidebar_actions_follow_the_extension_layout():
    class TwoSidebars:
        def register(self, registry):
            actions = register_sidebar_actions(registry)
            registry.add_panel(Panel("app.left", "Left", lambda viewer: QLabel("Left panel")))
            registry.add_panel(Panel("app.right", "Right", lambda viewer: QLabel("Right panel")))
            registry.set_layout(
                WindowLayout(menus=(Menu("View", actions),), left_panel="app.left", right_panel="app.right")
            )

    doc = SceneDocument(Scene(context="ViewerPrototype"))
    default = Viewer(doc)
    custom = Viewer(doc, extensions=[TwoSidebars()])
    try:
        assert not _menu_action(default, "View", "Toggle Left Sidebar").isEnabled()
        assert _menu_action(default, "View", "Toggle Right Sidebar").isEnabled()
        for side in ("left", "right"):
            dock = custom.window.findChild(QDockWidget, f"app.{side}")
            action = _menu_action(custom, "View", f"Toggle {side.title()} Sidebar")
            assert action.isEnabled() and not dock.isHidden()
            action.trigger()
            assert dock.isHidden()
            action.trigger()
            assert not dock.isHidden()
    finally:
        default.window.close()
        custom.window.close()


def test_settings_actions_commit_dialog_values_and_cancel(monkeypatch):
    viewer = Viewer(SceneDocument(wall()), config=ViewerConfig(appearance="light"))

    def configure(dialog):
        match dialog.windowTitle():
            case "Camera Settings":
                dialog.findChild(QComboBox).setCurrentText("Front")
                dialog.findChild(QDoubleSpinBox).setValue(55)
            case "Grid Settings":
                dialog.findChild(QDoubleSpinBox).setValue(0.25)
                dialog.findChild(QSpinBox).setValue(20)
                dialog.findChild(QCheckBox).setChecked(False)
            case "Viewport Colors":
                next(
                    button
                    for button in dialog.findChildren(QPushButton)
                    if button.accessibleName() == "Choose background color"
                ).click()
        return result

    try:
        result = QDialog.DialogCode.Rejected
        monkeypatch.setattr(QDialog, "exec", configure)
        _menu_action(viewer, "View", "Camera Settings…").trigger()
        assert viewer.view is View.PERSPECTIVE and viewer.field_of_view == 40
        result = QDialog.DialogCode.Accepted
        _menu_action(viewer, "View", "Camera Settings…").trigger()
        _menu_action(viewer, "View", "Grid Settings…").trigger()
        assert viewer.view is View.FRONT and viewer.field_of_view == 55
        assert viewer.grid_settings == GridSettings(visible=False, spacing=0.25, steps=20)

        monkeypatch.setattr(QInputDialog, "getItem", lambda *args: ("Dark", True))
        _menu_action(viewer, "View", "Theme…").trigger()
        assert viewer.appearance == "dark"
        assert viewer.window.palette().color(QPalette.ColorRole.Window).name() == DARK_THEME.window.lower()

        monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("magenta"))
        _menu_action(viewer, "View", "Viewport Colors…").trigger()
        assert viewer.viewport_colors.background == (1, 0, 1)
        assert viewer.viewport_base_theme.background == DARK_THEME.background
    finally:
        viewer.window.close()


def test_selection_actions_and_undo_restore_order_bindings_and_visibility(monkeypatch):
    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    a = scene.add(mesh, name="First pier", color=Color.red())
    parent = scene.add_group("Hall")
    b = parent.add(mesh, name="Inner PIER", color=Color.blue())
    c = parent.add(mesh, name="Inner beam", color=Color.red())
    d = scene.add(mesh, name="Outside beam", color=Color.blue())
    prior_order = tuple(obj.guid for obj in scene.objects)
    viewer = Viewer(SceneDocument(scene))
    try:
        monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("  piER ", True))
        _menu_action(viewer, "Select", "Select by Name…").trigger()
        assert viewer.selected_object_guids == (a.guid, b.guid)

        def choose_blue(dialog):
            combo = dialog.findChild(QComboBox)
            combo.setCurrentText(Color.blue().hex)
            assert not combo.itemIcon(combo.currentIndex()).isNull()
            return QDialog.DialogCode.Accepted

        monkeypatch.setattr(QDialog, "exec", choose_blue)
        _menu_action(viewer, "Select", "Select by Color…").trigger()
        assert viewer.selected_object_guids == (b.guid, d.guid)

        monkeypatch.setattr(QInputDialog, "getItem", lambda *args: ("Group", True))
        _menu_action(viewer, "Select", "Select by Type…").trigger()
        assert viewer.selected_object_guids == (parent.guid,)
        _menu_action(viewer, "Select", "Invert Selection").trigger()
        assert viewer.selected_object_guids == (a.guid, b.guid, c.guid, d.guid)

        viewer.select_objects((parent.guid, b.guid))
        _menu_action(viewer, "Edit", "Hide Selected").trigger()
        assert not parent.show and not b.show
        _menu_action(viewer, "Edit", "Show All").trigger()
        assert parent.show and b.show
        viewer.editor.undo()
        assert not parent.show and not b.show
        viewer.editor.undo()
        assert parent.show and b.show

        viewer.select_objects((a.guid, parent.guid, b.guid))
        _menu_action(viewer, "Edit", "Delete Selected").trigger()
        assert viewer.selected_object_guids == ()
        assert scene.objects == [d]
        viewer.editor.undo()
        assert tuple(obj.guid for obj in scene.objects) == prior_order
        assert parent.children == (b, c)
        assert scene.item_store[mesh.guid] is mesh
        assert scene.object(b.guid) is b
        viewer.editor.redo()
        assert scene.objects == [d]
    finally:
        viewer.window.close()


def test_native_focus_selected_frames_visible_group(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene(context="ViewerPrototype")
    scene.add(Box(1, 1, 1).to_tessellation().to_mesh())
    group = scene.add_group("Survey")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    mesh.translate([50, 0, 0])
    target = group.add(mesh, color=Color.red())
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP)))
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        viewer.select_object(group.guid)
        _menu_action(viewer, "View", "Focus Selected").trigger()
        image = viewport.grabFramebuffer()
        center = image.pixelColor(image.width() // 2, image.height() // 2)
        assert center.blue() > center.red()
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guid == target.guid
    finally:
        window.close()
