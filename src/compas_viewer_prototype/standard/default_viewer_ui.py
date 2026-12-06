"""Assemble the standard UI through the public extension API."""

from typing import TYPE_CHECKING

from ..assets import icon_resource
from ..extensions import Action, ExtensionRegistry, Menu, WindowLayout
from .file_actions import register_file_actions
from .scene_panel import scene_panel
from .selection_actions import register_object_actions, register_selection_actions
from .viewport_actions import register_sidebar_actions, register_view_actions, register_viewport_settings_actions

if TYPE_CHECKING:
    from ..viewer import Viewer


class DefaultViewerUI:
    """Contribute the standard menus, navigation toolbar, and Scene tree.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> DefaultViewerUI().register(registry)
    >>> [menu.title for menu in registry.resolve_layout().menus]
    ['File', 'Edit', 'View', 'Select']

    """

    def register(self, registry: ExtensionRegistry) -> None:
        file_actions = register_file_actions(registry)
        view_actions = register_view_actions(registry)
        settings_actions = register_viewport_settings_actions(registry)
        sidebar_actions = register_sidebar_actions(registry)
        selection_actions = register_selection_actions(registry)
        delete_selected, *visibility_actions = register_object_actions(registry)
        *camera_presets, fit_scene, toggle_grid = view_actions
        camera_settings, grid_settings, *appearance_actions = settings_actions
        registry.add_action(Action("viewer.undo", "Undo", _undo, icon_resource("undo")))
        registry.add_action(Action("viewer.redo", "Redo", _redo, icon_resource("redo")))
        registry.add_action(
            Action("viewer.focus_selected", "Focus Selected", lambda v: v.focus_selected(), icon_resource("focus"))
        )
        registry.add_action(
            Action(
                "viewer.isolate_selected",
                "Isolate Selected",
                lambda viewer: viewer.isolate_selected(),
                icon_resource("hide"),
                enabled=lambda viewer: bool(viewer.selected_object_guids),
            )
        )
        registry.add_action(
            Action(
                "viewer.end_isolation",
                "End Isolation",
                lambda viewer: viewer.end_isolation(),
                icon_resource("show"),
                enabled=lambda viewer: viewer.is_isolated,
            )
        )
        registry.add_panel(scene_panel())
        registry.set_layout(
            WindowLayout(
                menus=(
                    Menu("File", file_actions),
                    Menu(
                        "Edit",
                        ("viewer.undo", "viewer.redo", delete_selected, Menu("Visibility", tuple(visibility_actions))),
                    ),
                    Menu(
                        "View",
                        (
                            Menu("Camera", (*camera_presets, camera_settings)),
                            Menu(
                                "Framing",
                                (fit_scene, "viewer.focus_selected", "viewer.isolate_selected", "viewer.end_isolation"),
                            ),
                            Menu("Grid and Axes", (toggle_grid, grid_settings)),
                            Menu("Appearance", tuple(appearance_actions)),
                            Menu("Sidebars", sidebar_actions),
                        ),
                    ),
                    Menu("Select", selection_actions),
                ),
                toolbar=view_actions,
                right_panel="viewer.scene",
            )
        )


def _undo(viewer: "Viewer") -> None:
    viewer.editor.undo()


def _redo(viewer: "Viewer") -> None:
    viewer.editor.redo()
