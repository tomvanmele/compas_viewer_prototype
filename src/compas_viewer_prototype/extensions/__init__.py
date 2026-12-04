"""Collect UI and rendering contributions before Qt builds the window."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from ..rendering import SceneRenderer

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from ..viewer import Viewer


@dataclass(frozen=True)
class Action:
    """A named operation that menus and toolbars can share."""

    id: str
    title: str
    run: Callable[["Viewer"], None]


@dataclass(frozen=True)
class Panel:
    """A named factory for one window panel."""

    id: str
    title: str
    create: Callable[["Viewer"], "QWidget"]


@dataclass(frozen=True)
class Menu:
    """A menu populated from registered action IDs."""

    title: str
    actions: tuple[str, ...]


@dataclass(frozen=True)
class WindowLayout:
    """Place contributions around the central viewport."""

    title: str = "COMPAS Viewer Prototype"
    menus: tuple[Menu, ...] = ()
    toolbar: tuple[str, ...] = ()
    left_panel: str | None = None
    right_panel: str | None = None


class ExtensionRegistry:
    """Collect the contributions for one Viewer before constructing its UI."""

    def __init__(self) -> None:
        self.scene_renderer = SceneRenderer()
        self.actions: dict[str, Action] = {}
        self.panels: dict[str, Panel] = {}
        self._layout: WindowLayout | None = None

    def add_action(self, action: Action) -> None:
        """Register an action with a unique ID."""
        if action.id in self.actions:
            raise ValueError(f"Action already registered: {action.id}")
        self.actions[action.id] = action

    def add_panel(self, panel: Panel) -> None:
        """Register a panel with a unique ID."""
        if panel.id in self.panels:
            raise ValueError(f"Panel already registered: {panel.id}")
        self.panels[panel.id] = panel

    def set_layout(self, layout: WindowLayout) -> None:
        """Set the window layout supplied by the app."""
        if self._layout is not None:
            raise ValueError("More than one extension supplied a window layout.")
        self._layout = layout

    def resolve_layout(self) -> WindowLayout:
        """Resolve the layout after all extensions have registered."""
        layout = self._layout or WindowLayout()
        action_ids = (*layout.toolbar, *(action for menu in layout.menus for action in menu.actions))
        for action_id in action_ids:
            if action_id not in self.actions:
                raise ValueError(f"Layout references an unknown action: {action_id}")
        panel_ids = tuple(panel for panel in (layout.left_panel, layout.right_panel) if panel is not None)
        for panel_id in panel_ids:
            if panel_id not in self.panels:
                raise ValueError(f"Layout references an unknown panel: {panel_id}")
        if len(panel_ids) != len(set(panel_ids)):
            raise ValueError("The layout places the same panel twice.")
        return layout


class ViewerExtension(Protocol):
    """Contribute to a Viewer at construction time."""

    def register(self, registry: ExtensionRegistry) -> None:
        """Register this extension's contributions."""
        ...


__all__ = ["Action", "ExtensionRegistry", "Menu", "Panel", "ViewerExtension", "WindowLayout"]
