"""Describe the placement of contributed widgets and actions."""

from dataclasses import dataclass
from typing import Literal

type Sidebar = Literal["left", "right"]


@dataclass(frozen=True)
class Menu:
    """A menu populated from registered action IDs.

    Examples
    --------
    >>> file_menu = Menu("File", ("viewer.open", "viewer.save_as"))
    >>> layout = WindowLayout(menus=(file_menu,))
    >>> layout.menus[0].actions
    ('viewer.open', 'viewer.save_as')

    """

    title: str
    actions: tuple[str, ...]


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
