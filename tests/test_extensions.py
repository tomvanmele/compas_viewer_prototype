"""Exercise extension contracts without creating a window."""

import pytest

from compas_viewer_prototype.extensions import Action, ExtensionRegistry, WindowLayout
from compas_viewer_prototype.standard import DefaultViewerUI


def test_bare_and_standard_layouts_use_the_same_registry():
    bare = ExtensionRegistry()
    assert bare.resolve_layout() == WindowLayout()

    standard = ExtensionRegistry()
    DefaultViewerUI().register(standard)
    layout = standard.resolve_layout()
    assert layout.right_panel == "viewer.scene"
    file_menu, edit_menu, view_menu, select_menu = layout.menus
    assert layout.toolbar == view_menu.actions[: len(layout.toolbar)]
    assert file_menu.actions == ("viewer.new", "viewer.open", "viewer.save", "viewer.save_as")
    assert edit_menu.actions == (
        "viewer.undo",
        "viewer.redo",
        "viewer.delete_selected",
        "viewer.hide_selected",
        "viewer.show_all",
    )
    assert "viewer.camera_settings" in view_menu.actions
    assert "viewer.colors" in view_menu.actions
    assert "viewer.invert_selection" in select_menu.actions
    assert set(standard.actions) == {action for menu in layout.menus for action in menu.actions}


def test_layout_may_precede_its_contributions():
    registry = ExtensionRegistry()
    layout = WindowLayout(toolbar=("example.fit",))
    registry.set_layout(layout)
    with pytest.raises(ValueError, match="unknown action: example.fit"):
        registry.resolve_layout()

    action = Action("example.fit", "Fit", lambda viewer: viewer.fit_scene())
    registry.add_action(action)
    assert registry.resolve_layout() == layout

    with pytest.raises(ValueError, match="already registered"):
        registry.add_action(action)
    with pytest.raises(ValueError, match="More than one extension"):
        registry.set_layout(WindowLayout())
