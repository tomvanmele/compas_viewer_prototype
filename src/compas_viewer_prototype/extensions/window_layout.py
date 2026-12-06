"""Describe the placement of contributed widgets and actions."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

type Sidebar = Literal["left", "right"]


@dataclass(frozen=True)
class Menu:
    """A menu populated from registered action IDs and submenus.

    Examples
    --------
    >>> file_menu = Menu("File", ("viewer.open", "viewer.save_as"))
    >>> layout = WindowLayout(menus=(file_menu,))
    >>> layout.menus[0].actions
    ('viewer.open', 'viewer.save_as')

    """

    title: str
    actions: "tuple[str | Menu, ...]"

    def action_ids(self) -> Iterator[str]:
        """Yield the registered action IDs in this menu and its submenus."""
        for action in self.actions:
            if isinstance(action, Menu):
                yield from action.action_ids()
            else:
                yield action


@dataclass(frozen=True)
class WindowLayout:
    """Place contributions around the central viewport.

    Examples
    --------
    >>> layout = WindowLayout(title="Survey Viewer", toolbar=("app.fit",), left_panel="app.summary")
    >>> layout.title, layout.left_panel
    ('Survey Viewer', 'app.summary')

    """

    title: str = "COMPAS Viewer Prototype"
    menus: tuple[Menu, ...] = ()
    toolbar: tuple[str, ...] = ()
    left_panel: str | None = None
    right_panel: str | None = None

    def action_ids(self) -> tuple[str, ...]:
        """Return each mounted action ID once, including nested menu actions."""
        return tuple(dict.fromkeys((*self.toolbar, *(key for menu in self.menus for key in menu.action_ids()))))
