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
        object_actions = register_object_actions(registry)
        registry.add_action(Action("viewer.undo", "Undo", _undo, icon_resource("undo")))
        registry.add_action(Action("viewer.redo", "Redo", _redo, icon_resource("redo")))
        registry.add_action(
            Action("viewer.focus_selected", "Focus Selected", lambda v: v.focus_selected(), icon_resource("focus"))
        )
        registry.add_panel(scene_panel())
        registry.set_layout(
            WindowLayout(
                menus=(
                    Menu("File", file_actions),
                    Menu("Edit", ("viewer.undo", "viewer.redo", *object_actions)),
                    Menu("View", (*view_actions, "viewer.focus_selected", *settings_actions, *sidebar_actions)),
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
