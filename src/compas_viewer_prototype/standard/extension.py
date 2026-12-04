"""Assemble the standard UI through the public extension API."""

from ..extensions import Action, ExtensionRegistry, Menu, WindowLayout
from ..interaction import View
from .scene_panel import scene_panel


def register_view_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register camera presets and Fit Scene and return their action IDs."""
    actions = tuple(
        Action(f"viewer.{view.name.lower()}", view.value, lambda viewer, view=view: viewer.set_view(view))
        for view in View
    ) + (Action("viewer.fit", "Fit Scene", lambda viewer: viewer.fit_scene()),)
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


class DefaultViewerUI:
    """Contribute the standard View menu, toolbar, and scene list."""

    def register(self, registry: ExtensionRegistry) -> None:
        view_actions = register_view_actions(registry)
        registry.add_panel(scene_panel())
        registry.set_layout(
            WindowLayout(
                menus=(Menu("View", view_actions),),
                toolbar=view_actions,
                right_panel="viewer.scene",
            )
        )
