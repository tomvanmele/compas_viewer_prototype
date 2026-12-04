"""Assemble the standard UI through the public extension API."""

from typing import TYPE_CHECKING

from ..assets import icon_resource
from ..extensions import Action, ExtensionRegistry, Menu, WindowLayout
from ..interaction import View
from .file_actions import register_file_actions
from .scene_panel import scene_panel

if TYPE_CHECKING:
    from ..viewer import Viewer


def register_view_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register camera presets and Fit Scene and return their action IDs."""
    actions = tuple(
        Action(
            f"viewer.{view.name.lower()}",
            view.value,
            lambda viewer, view=view: viewer.set_view(view),
            icon_resource(view.name.lower()),
        )
        for view in View
    ) + (
        Action("viewer.fit", "Fit Scene", lambda viewer: viewer.fit_scene(), icon_resource("fit")),
        Action("viewer.grid", "Toggle Grid", lambda viewer: viewer.toggle_grid(), icon_resource("grid")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


class DefaultViewerUI:
    """Contribute the standard menus, navigation toolbar, and Scene tree.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> DefaultViewerUI().register(registry)
    >>> [menu.title for menu in registry.resolve_layout().menus]
    ['File', 'Edit', 'View']

    """

    def register(self, registry: ExtensionRegistry) -> None:
        file_actions = register_file_actions(registry)
        view_actions = register_view_actions(registry)
        registry.add_action(Action("viewer.undo", "Undo", _undo, icon_resource("undo")))
        registry.add_action(Action("viewer.redo", "Redo", _redo, icon_resource("redo")))
        registry.add_panel(scene_panel())
        registry.set_layout(
            WindowLayout(
                menus=(
                    Menu("File", file_actions),
                    Menu("Edit", ("viewer.undo", "viewer.redo")),
                    Menu("View", view_actions),
                ),
                toolbar=view_actions,
                right_panel="viewer.scene",
            )
        )


def _undo(viewer: "Viewer") -> None:
    viewer.editor.undo()


def _redo(viewer: "Viewer") -> None:
    viewer.editor.redo()
